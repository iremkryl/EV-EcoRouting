import networkx as nx
import pytest

from evroute.enerji_grafi import enerji_grafi_ozeti, enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC, indirgenmis_maliyet_j, kenar_enerjisi


def _g(yukseklikler=(0.0, 30.0, 10.0, 10.0)):
    G = nx.DiGraph()
    for i, h in enumerate(yukseklikler):
        G.add_node(i, yukseklik_m=h)
    kenarlar = [(0, 1, 200.0, "residential", None), (1, 2, 150.0, "primary", "70"),
                (2, 3, 100.0, "bilinmeyen", None), (3, 0, 500.0, "motorway", None)]
    for u, v, L, hw, ms in kenarlar:
        for a, b in ((u, v), (v, u)):
            G.add_edge(a, b, uzunluk_m=L, highway=hw, maxspeed=ms,
                       dh_m=G.nodes[b]["yukseklik_m"] - G.nodes[a]["yukseklik_m"])
    return G


def test_ozellikler_kenar_enerjisiyle_ayni():
    G = enerji_ozniteliklerini_ekle(_g())
    d = G[0][1]
    e = kenar_enerjisi(200.0, 30.0, 30.0 / 3.6, REFERANS_ARAC)
    assert d["hiz_kmh"] == 30.0 and d["hiz_kaynagi"] == "tablo"
    assert d["batarya_j"] == pytest.approx(e.batarya_j) and d["sure_s"] == pytest.approx(e.sure_s)
    assert G[1][2]["hiz_kmh"] == 70.0 and G[1][2]["hiz_kaynagi"] == "osm"


def test_hiz_carpani():
    a = enerji_ozniteliklerini_ekle(_g())
    b = enerji_ozniteliklerini_ekle(_g(), hiz_carpani=1.2)
    assert b[0][1]["hiz_kmh"] == pytest.approx(36.0)
    assert b[0][1]["sure_s"] < a[0][1]["sure_s"]
    with pytest.raises(ValueError):
        enerji_ozniteliklerini_ekle(_g(), hiz_carpani=0.0)


def test_indirgenmis_maliyet_negatif_degil_dik_egimde():
    G = enerji_ozniteliklerini_ekle(_g((0.0, 90.0, 10.0, 60.0)))
    for _, _, d in G.edges(data=True):
        e = kenar_enerjisi(d["uzunluk_m"], d["dh_m"], d["hiz_kmh"] / 3.6, REFERANS_ARAC)
        assert indirgenmis_maliyet_j(e, d["dh_m"], REFERANS_ARAC) >= -1e-6


def test_hiz_kaynagi_sayaci():
    G = enerji_ozniteliklerini_ekle(_g())
    assert G.graph["hiz_kaynagi_sayilari"] == {"tablo": 4, "osm": 2, "varsayilan": 2}


def test_ozet_anahtarlari():
    oz = enerji_grafi_ozeti(enerji_ozniteliklerini_ekle(_g()))
    assert oz["n_kenar"] == 8 and oz["toplam_km"] == pytest.approx(2.0 * 950.0 / 1000.0)
    assert sum(oz["hiz_kaynagi_payi"].values()) == pytest.approx(1.0)
    assert 0.0 <= oz["pay_negatif_enerjili"] <= 1.0
