import networkx as nx
import pytest

from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi
from evroute.oyuncak_graf import oyuncak_graf_olustur
from evroute.rastgele_graflar import rastgele_enerji_grafi
from evroute.soc_kisitli_yol import kaba_kuvvet_soc_yolu, soc_kisitli_en_iyi_yol
from evroute.soc_simulasyonu import yol_soc_simulasyonu
from evroute.yol_algoritmalari import NegatifKenarHatasi

ARAC = REFERANS_ARAC
V = 50.0 / 3.6


def _yol_enerjileri(G, yol):
    return [G[u][v]["batarya_j"] for u, v in zip(yol[:-1], yol[1:])]


def _sira_grafi():
    """İki yolun toplam enerjisi eşit; biri önce iniş (doyumda kayıp), diğeri önce çıkış."""
    G = nx.DiGraph()
    for ad, h in (("S", 0.0), ("A", -60.0), ("B", 60.0), ("T", 0.0)):
        G.add_node(ad, yukseklik_m=h)
    for u, v in (("S", "A"), ("A", "T"), ("S", "B"), ("B", "T")):
        dh = G.nodes[v]["yukseklik_m"] - G.nodes[u]["yukseklik_m"]
        G.add_edge(u, v, batarya_j=kenar_enerjisi(1000.0, dh, V, ARAC).batarya_j)
    return G


def test_doyma_sira_bagimliligi_secimi():
    G = _sira_grafi()
    s_a = yol_soc_simulasyonu(_yol_enerjileri(G, ("S", "A", "T")), 1.0, 50.0)
    s_b = yol_soc_simulasyonu(_yol_enerjileri(G, ("S", "B", "T")), 1.0, 50.0)
    assert s_a.doyma_kaybi_j > 0 and s_b.doyma_kaybi_j == 0.0
    assert s_b.son_soc > s_a.son_soc
    r = soc_kisitli_en_iyi_yol(G, "S", "T", kutle_kg=ARAC.kutle_kg, kapasite_kwh=50.0,
                               soc_baslangic=1.0)
    assert r.yol == ("S", "B", "T")
    assert r.varis_soc == pytest.approx(s_b.son_soc, rel=1e-9)
    # Doyma yokken (SoC %60) iki yol eşit varış SoC'si vermeli
    a60 = yol_soc_simulasyonu(_yol_enerjileri(G, ("S", "A", "T")), 0.6, 50.0)
    b60 = yol_soc_simulasyonu(_yol_enerjileri(G, ("S", "B", "T")), 0.6, 50.0)
    assert a60.son_soc == pytest.approx(b60.son_soc, rel=1e-9)
    r60 = soc_kisitli_en_iyi_yol(G, "S", "T", kutle_kg=ARAC.kutle_kg, kapasite_kwh=50.0,
                                 soc_baslangic=0.6)
    assert r60.varis_soc == pytest.approx(b60.son_soc, rel=1e-9)


def test_baslangic_soc_rezervin_altindaysa_none():
    G = _sira_grafi()
    assert soc_kisitli_en_iyi_yol(G, "S", "T", kutle_kg=ARAC.kutle_kg, kapasite_kwh=50.0,
                                  soc_baslangic=0.1, soc_rezerv=0.2) is None


def test_enerji_yetmiyorsa_none():
    G = _sira_grafi()
    assert soc_kisitli_en_iyi_yol(G, "S", "T", kutle_kg=ARAC.kutle_kg, kapasite_kwh=0.1,
                                  soc_baslangic=0.5) is None


def test_kaynak_hedef_ayni():
    G = _sira_grafi()
    r = soc_kisitli_en_iyi_yol(G, "S", "S", kutle_kg=ARAC.kutle_kg, kapasite_kwh=50.0,
                               soc_baslangic=0.8)
    assert r.yol == ("S",)
    assert r.varis_soc == pytest.approx(0.8, rel=1e-9)


def test_on_kosul_ihlali_hata_verir():
    G = nx.DiGraph()
    G.add_node(0, yukseklik_m=0.0)
    G.add_node(1, yukseklik_m=0.0)
    G.add_edge(0, 1, batarya_j=-1.0e6)       # c' = c < 0: L1 modeliyle tutarsız
    with pytest.raises(NegatifKenarHatasi):
        soc_kisitli_en_iyi_yol(G, 0, 1, kutle_kg=1800.0, kapasite_kwh=50.0,
                               soc_baslangic=0.5)


def test_rastgele_graflarda_kaba_kuvvetle_ayni():
    n = 8
    uygulanabilir = 0
    for tohum in range(40):
        G = rastgele_enerji_grafi(n, tohum)
        for soc0 in (1.0, 0.7, 0.4):
            for rezerv in (0.0, 0.15):
                ben = soc_kisitli_en_iyi_yol(G, 0, n - 1, kutle_kg=ARAC.kutle_kg,
                                             kapasite_kwh=0.8, soc_baslangic=soc0,
                                             soc_rezerv=rezerv)
                ref = kaba_kuvvet_soc_yolu(G, 0, n - 1, kapasite_kwh=0.8,
                                           soc_baslangic=soc0, soc_rezerv=rezerv)
                assert (ben is None) == (ref is None)
                if ben is not None:
                    uygulanabilir += 1
                    assert ben.varis_soc == pytest.approx(ref.varis_soc, rel=1e-9, abs=1e-9)
    assert uygulanabilir > 0


def test_donen_yolun_soc_simulasyonuyla_tutarliligi():
    bulunan = 0
    for tohum in range(20):
        G = rastgele_enerji_grafi(20, tohum)
        r = soc_kisitli_en_iyi_yol(G, 0, 19, kutle_kg=ARAC.kutle_kg, kapasite_kwh=3.0,
                                   soc_baslangic=1.0, soc_rezerv=0.1)
        if r is None:
            continue
        bulunan += 1
        sim = yol_soc_simulasyonu(_yol_enerjileri(G, r.yol), 1.0, 3.0, 0.1)
        assert sim.uygulanabilir
        assert sim.son_soc == pytest.approx(r.varis_soc, rel=1e-9, abs=1e-9)
    assert bulunan > 0


def test_oyuncak_grafta_kaba_kuvvetle_ayni():
    G = oyuncak_graf_olustur(90.0)
    for soc0, rezerv in ((1.0, 0.0), (0.5, 0.2), (0.3, 0.1)):
        ben = soc_kisitli_en_iyi_yol(G, "S", "T", kutle_kg=ARAC.kutle_kg, kapasite_kwh=1.0,
                                     soc_baslangic=soc0, soc_rezerv=rezerv)
        ref = kaba_kuvvet_soc_yolu(G, "S", "T", kapasite_kwh=1.0,
                                   soc_baslangic=soc0, soc_rezerv=rezerv)
        assert (ben is None) == (ref is None)
        if ben is not None:
            assert ben.varis_soc == pytest.approx(ref.varis_soc, rel=1e-9, abs=1e-9)
