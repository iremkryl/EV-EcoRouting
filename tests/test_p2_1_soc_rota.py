"""P2.1 varış SoC maksimize eden şarjsız yol testleri."""
import math
import networkx as nx
import pytest

from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.soc_simulasyon import yol_soc_kontrolu
from evroute.soc_kisitli_yol import kaba_kuvvet_soc_yolu
from evroute.rastgele_graflar import rastgele_enerji_grafi


def g_yol(**kenarlar):
    G = nx.DiGraph()
    for n, h in (('s', 0), ('a', 200), ('b', 0), ('t', 0)):
        G.add_node(n, yukseklik_m=float(h))
    for key, j in kenarlar.items():
        u, v = key.split('_')
        G.add_edge(u, v, batarya_j=float(j))
    return G


def test_nominal_en_iyi_yol_arada_rezerv_ihlali_yapiyorsa_yeni_yol_secilir():
    # s-a-t toplam 450 kJ, fakat ilk kenar 3800 kJ; s-b-t toplam 700 kJ.
    # %20.5 -> %20 rezerv, 50 kWh kapasitede yalnızca 250 Wh bütçe vardır.
    G = g_yol(s_a=3_800_000, a_t=-3_350_000, s_b=350_000, b_t=350_000)
    a = yol_soc_kontrolu(G, ('s', 'a', 't'), kullanilabilir_kapasite_kwh=50,
                        baslangic_soc_yuzde=20.5, rezerv_soc_yuzde=20)
    assert a.durum == 'REZERV_ALTINA_INDI'
    r = soc_en_iyi_rota(G, 's', 't', baslangic_soc_yuzde=20.5,
                        rezerv_soc_yuzde=20)
    assert r['durum'] == 'UYGUN'
    assert r['yol'] == ('s', 'b', 't')
    assert r['varis_soc_yuzde'] == pytest.approx(20.5 - 700_000 / 3_600_000 / 50 * 100)


def test_daha_yuksek_soc_ilk_yolu_uygulanabilir_kilar():
    G = g_yol(s_a=3_800_000, a_t=-3_350_000, s_b=350_000, b_t=350_000)
    r = soc_en_iyi_rota(G, 's', 't', baslangic_soc_yuzde=80,
                        rezerv_soc_yuzde=20)
    assert r['durum'] == 'UYGUN'
    assert r['yol'] == ('s', 'a', 't')


def test_tam_bataryada_rejen_doyumu_daha_iyi_rotayi_degisir():
    G = nx.DiGraph()
    for n, h in (('s', 0.), ('a', -100.), ('b', 100.), ('t', 0.)):
        G.add_node(n, yukseklik_m=h)
    wh = lambda x: x * 3600
    G.add_edge('s', 'a', batarya_j=wh(-400))
    G.add_edge('a', 't', batarya_j=wh(500))
    G.add_edge('s', 'b', batarya_j=wh(600))
    G.add_edge('b', 't', batarya_j=wh(-450))
    r = soc_en_iyi_rota(G, 's', 't', baslangic_soc_yuzde=100, rezerv_soc_yuzde=20)
    assert r['yol'] == ('s', 'b', 't')
    assert r['varis_soc_yuzde'] == pytest.approx(99.7)
    assert r['depolanamayan_rejen_wh'] == pytest.approx(0)
    a = yol_soc_kontrolu(G, ('s', 'a', 't'), kullanilabilir_kapasite_kwh=50,
                        baslangic_soc_yuzde=100, rezerv_soc_yuzde=20)
    assert a.toplam_depolanan_rejen_kaybi_wh == pytest.approx(400)
    assert a.varis_soc_yuzde == pytest.approx(99)


def test_her_yol_rezerv_altina_iniyorsa_rota_yok():
    G = g_yol(s_b=900_000, b_t=900_000)
    r = soc_en_iyi_rota(G, 's', 't', baslangic_soc_yuzde=20.1, rezerv_soc_yuzde=20)
    assert r['durum'] == 'ROTA_YOK'
    assert r['yol'] is None


def test_kaynak_hedef_ayni_ise_batarya_degismez():
    G = g_yol(s_b=900_000, b_t=900_000)
    r = soc_en_iyi_rota(G, 's', 's', baslangic_soc_yuzde=38, rezerv_soc_yuzde=20)
    assert r['durum'] == 'UYGUN' and r['yol'] == ('s',)
    assert r['varis_soc_yuzde'] == pytest.approx(38)


@pytest.mark.parametrize('soc,rezerv,kap,kutle', [
    (101, 20, 50, 1800), (10, 20, 50, 1800), (20, -1, 50, 1800),
    (30, 20, 0, 1800), (30, 20, math.inf, 1800), (math.nan, 20, 50, 1800),
    (30, 20, 50, -1),
])
def test_parametre_dogrulama(soc, rezerv, kap, kutle):
    with pytest.raises(ValueError):
        soc_en_iyi_rota(g_yol(s_b=1), 's', 'b', baslangic_soc_yuzde=soc,
                        rezerv_soc_yuzde=rezerv, kapasite_kwh=kap, kutle_kg=kutle)


def test_dugum_veya_kenar_verisi_eksikse_durur():
    G = g_yol(s_b=1)
    with pytest.raises(ValueError, match='Kaynak'):
        soc_en_iyi_rota(G, 'boş', 'b', baslangic_soc_yuzde=50)
    del G.nodes['b']['yukseklik_m']
    with pytest.raises(ValueError, match='yükseklik'):
        soc_en_iyi_rota(G, 's', 'b', baslangic_soc_yuzde=50)


def test_negatif_indirgenmis_kenar_kapisi():
    G = g_yol(s_a=1000)
    with pytest.raises(ValueError, match='negatif indirgenmiş'):
        soc_en_iyi_rota(G, 's', 'a', baslangic_soc_yuzde=50)


def test_sonlu_olmayan_kenar_durdurulur():
    G = g_yol(s_b=1)
    G['s']['b']['batarya_j'] = math.nan
    with pytest.raises(ValueError, match='sonlu'):
        soc_en_iyi_rota(G, 's', 'b', baslangic_soc_yuzde=50)


def test_rastgele_kucuk_graflarda_kaba_kuvvetle_optimum_karsilastirma():
    # Var olan eski algoritmanın entegrasyonla bozulmadığını ve P2.0 uyumunu doğrular.
    for seed in range(25):
        G = rastgele_enerji_grafi(7, seed)
        for soc, rezerv in ((35, 20), (70, 20), (100, 0)):
            r = soc_en_iyi_rota(G, 0, 6, kapasite_kwh=0.8,
                                baslangic_soc_yuzde=soc, rezerv_soc_yuzde=rezerv)
            b = kaba_kuvvet_soc_yolu(G, 0, 6, kapasite_kwh=0.8,
                                     soc_baslangic=soc/100, soc_rezerv=rezerv/100)
            assert (r['durum'] == 'ROTA_YOK') == (b is None)
            if b is not None:
                assert r['varis_soc_yuzde'] == pytest.approx(b.varis_soc*100, abs=1e-7)
