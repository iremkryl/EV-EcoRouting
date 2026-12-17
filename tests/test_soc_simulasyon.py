import math
import networkx as nx
import pytest

from evroute.soc_simulasyon import yol_soc_kontrolu


def graf(*wh):
    G = nx.DiGraph()
    for i, e in enumerate(wh):
        G.add_edge(i, i+1, batarya_j=e*3600)
    return G


def test_uygun_rota_varis_soc():
    result = yol_soc_kontrolu(graf(1000, 500), (0, 1, 2),
                            kullanilabilir_kapasite_kwh=10, baslangic_soc_yuzde=50, rezerv_soc_yuzde=20)
    assert result.durum == 'UYGUN'
    assert result.varis_soc_yuzde == pytest.approx(35)
    assert result.en_dusuk_soc_yuzde == pytest.approx(35)


def test_rezerv_sinir_ihlali():
    result = yol_soc_kontrolu(graf(1100), (0, 1),
                            kullanilabilir_kapasite_kwh=10, baslangic_soc_yuzde=30, rezerv_soc_yuzde=20)
    assert result.durum == 'REZERV_ALTINA_INDI'
    assert result.varis_soc_yuzde is None
    assert result.ihlal_kenari == (0, 1)


def test_tam_rezerv_siniri_gecerli():
    result = yol_soc_kontrolu(graf(1000), (0, 1),
                            kullanilabilir_kapasite_kwh=10, baslangic_soc_yuzde=30, rezerv_soc_yuzde=20)
    assert result.tamamlandi
    assert result.varis_soc_yuzde == pytest.approx(20)


def test_ortada_rezerv_altina_inip_sonda_rejen_ile_kurtaramaz():
    result = yol_soc_kontrolu(graf(1200, -900), (0, 1, 2),
                            kullanilabilir_kapasite_kwh=10, baslangic_soc_yuzde=30, rezerv_soc_yuzde=20)
    assert not result.tamamlandi
    assert result.ihlal_kenari == (0, 1)
    assert len(result.adimlar) == 0
    assert result.toplam_model_net_enerji_wh == 0.0


def test_full_batarya_rejen_doyum_kaybi():
    result = yol_soc_kontrolu(graf(-1500, 1000), (0, 1, 2),
                            kullanilabilir_kapasite_kwh=10, baslangic_soc_yuzde=100, rezerv_soc_yuzde=20)
    assert result.tamamlandi
    assert result.toplam_depolanan_rejen_kaybi_wh == pytest.approx(1500)
    assert result.varis_soc_yuzde == pytest.approx(90)


def test_ara_kismi_doluluk_doyumu():
    result = yol_soc_kontrolu(graf(500, -1000, 800), (0, 1, 2, 3),
                            kullanilabilir_kapasite_kwh=10, baslangic_soc_yuzde=98,
                            rezerv_soc_yuzde=20)
    assert result.tamamlandi
    assert result.toplam_depolanan_rejen_kaybi_wh == pytest.approx(300)
    assert result.varis_soc_yuzde == pytest.approx(92)


def test_batarya_sifirin_altina_dusmez():
    result = yol_soc_kontrolu(graf(4000), (0, 1),
                            kullanilabilir_kapasite_kwh=10, baslangic_soc_yuzde=30, rezerv_soc_yuzde=0)
    assert result.durum == 'BATARYA_YETMEDI'
    assert result.varis_soc_yuzde is None


def test_sifir_uzunluk_yol():
    G = nx.DiGraph(); G.add_node(0)
    result = yol_soc_kontrolu(G, (0,), kullanilabilir_kapasite_kwh=10,
                            baslangic_soc_yuzde=27.0, rezerv_soc_yuzde=20)
    assert result.tamamlandi and result.varis_soc_yuzde == 27


@pytest.mark.parametrize('soc,rezerv,kap', [(120,20,10), (10,20,10), (20,-1,10),
                                           (30,20,-1), (float('nan'),20,10), (20,10,math.inf)])
def test_gecersiz_parametreler(soc, rezerv, kap):
    with pytest.raises(ValueError):
        yol_soc_kontrolu(graf(10), (0,1), kullanilabilir_kapasite_kwh=kap,
                        baslangic_soc_yuzde=soc, rezerv_soc_yuzde=rezerv)


def test_kopuk_yol_hata():
    with pytest.raises(ValueError, match='batarya_j'):
        yol_soc_kontrolu(graf(10), (0,2), kullanilabilir_kapasite_kwh=10,
                        baslangic_soc_yuzde=40, rezerv_soc_yuzde=20)


def test_enerji_nan_hata():
    G = graf(10)
    G[0][1]['batarya_j'] = float('nan')
    with pytest.raises(ValueError, match='sonlu'):
        yol_soc_kontrolu(G, (0,1), kullanilabilir_kapasite_kwh=10,
                        baslangic_soc_yuzde=40, rezerv_soc_yuzde=20)


def test_mevcut_l1_enerji_modeli_ile_joule_wh_uyumu():
    from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi
    e = kenar_enerjisi(1000.0, 10.0, 50.0 / 3.6, REFERANS_ARAC)
    G = nx.DiGraph()
    G.add_edge('x', 'y', batarya_j=e.batarya_j)
    r = yol_soc_kontrolu(G, ('x', 'y'), kullanilabilir_kapasite_kwh=50.0,
                        baslangic_soc_yuzde=40.0, rezerv_soc_yuzde=20.0)
    assert r.tamamlandi
    assert r.toplam_model_net_enerji_wh == pytest.approx(e.batarya_j / 3600.0)
