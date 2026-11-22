import math

import networkx as nx
import numpy as np
import pytest

from evroute.dem_ornekleme import DemDizisi
from evroute.graf_hazirlama import (cokluyu_tekle, egim_ekle, egim_raporu, teorem_kontrolu,
                                    utm_ekle, yukseklik_ekle)


def _plane_dem(a_lon=500.0, b_lat=800.0):
    H = W = 200
    x0, y0, dx, dy = 28.9, 41.1, 0.001, -0.001
    i, j = np.mgrid[0:H, 0:W]
    lon = x0 + (j + 0.5) * dx
    lat = y0 + (i + 0.5) * dy
    z = 20.0 + a_lon * (lon - 28.9) + b_lat * (lat - 41.0)
    return DemDizisi(z=z, x0=x0, y0=y0, dx=dx, dy=dy), (a_lon, b_lat)


def _kucuk_multi():
    M = nx.MultiDiGraph()
    koord = {1: (29.000, 41.000), 2: (29.001, 41.000), 3: (29.001, 41.001), 4: (29.000, 41.001)}
    for n, (lo, la) in koord.items():
        M.add_node(n, x=lo, y=la)
    for u, v in ((1, 2), (2, 3), (3, 4), (4, 1)):
        M.add_edge(u, v, length=100.0, highway="residential")
        M.add_edge(v, u, length=100.0, highway="residential")
    return M


def test_cokluyu_tekle_paralel_ve_donguyu_temizler():
    M = nx.MultiDiGraph()
    M.add_node(1, x=29.0, y=41.0)
    M.add_node(2, x=29.001, y=41.0)
    M.add_node(3, x=29.002, y=41.0)
    M.add_edge(1, 2, length=100.0, highway=["primary", "secondary"], tunnel="yes")
    M.add_edge(1, 2, length=80.0, highway="residential")
    M.add_edge(2, 2, length=10.0, highway="service")
    M.add_edge(2, 3, length=90.0, highway="residential", bridge="viaduct")
    G = cokluyu_tekle(M)
    assert G.number_of_edges() == 2
    assert G[1][2]["uzunluk_m"] == 80.0 and G[1][2]["highway"] == "residential"
    assert G[1][2]["tunnel"] is False
    assert G[2][3]["bridge"] is True
    assert G.graph["atilan_paralel_kenar"] == 1 and G.graph["atilan_dongu"] == 1
    assert G.nodes[1]["boylam"] == 29.0


def test_utm_oklid_haversine_ile_uyumlu():
    G = nx.DiGraph()
    G.add_node(1, boylam=29.0, enlem=41.0)
    G.add_node(2, boylam=29.01, enlem=41.0)
    G.add_edge(1, 2, uzunluk_m=1000.0)
    utm_ekle(G)
    R = 6371008.8
    la = math.radians(41.0)
    dl = math.radians(0.01)
    a = math.cos(la) ** 2 * math.sin(dl / 2) ** 2
    hav = 2 * R * math.asin(math.sqrt(a))
    assert G[1][2]["oklid_m"] == pytest.approx(hav, rel=5e-3)


def test_yukseklik_duzlemle_uyumlu():
    dem, (a, b) = _plane_dem()
    G = cokluyu_tekle(_kucuk_multi())
    yukseklik_ekle(G, dem)
    for n, d in G.nodes(data=True):
        beklenen = 20.0 + a * (d["boylam"] - 28.9) + b * (d["enlem"] - 41.0)
        assert d["yukseklik_m"] == pytest.approx(beklenen, abs=1e-6)


def test_yukseklik_sinir_disinda_hata():
    dem, _ = _plane_dem()
    G = nx.DiGraph()
    G.add_node(1, boylam=10.0, enlem=10.0)
    with pytest.raises(ValueError):
        yukseklik_ekle(G, dem)


def test_egim_ve_dh_tutarli():
    dem, _ = _plane_dem()
    G = cokluyu_tekle(_kucuk_multi())
    yukseklik_ekle(G, dem)
    egim_ekle(G)
    for u, v, d in G.edges(data=True):
        assert d["dh_m"] == pytest.approx(G.nodes[v]["yukseklik_m"] - G.nodes[u]["yukseklik_m"])
        assert d["egim"] == pytest.approx(d["dh_m"] / d["uzunluk_m"])
        assert G[v][u]["dh_m"] == pytest.approx(-d["dh_m"])


def test_egim_raporu_anahtarlar_ve_paylar():
    dem, _ = _plane_dem()
    G = cokluyu_tekle(_kucuk_multi())
    utm_ekle(G)
    yukseklik_ekle(G, dem)
    egim_ekle(G)
    r = egim_raporu(G)
    assert r["n_dugum"] == 4 and r["n_kenar"] == 8
    assert r["pay_kenar_lt_30m"] == 0.0
    assert r["n_tunel_kenar"] == 0 and r["pay_tunel_kopru_egim_gt_10"] is None
    for k in ("pay_egim_gt_6", "pay_egim_gt_10", "pay_egim_gt_15", "pay_egim_gt_25"):
        assert 0.0 <= r[k] <= 1.0
    assert r["pay_egim_gt_6"] >= r["pay_egim_gt_10"] >= r["pay_egim_gt_15"] >= r["pay_egim_gt_25"]


def test_teorem_kontrolu_dik_egimde_negatif_degil():
    dem, _ = _plane_dem(a_lon=50000.0, b_lat=80000.0)   # çok dik düzlem: ~%50-80 eğimler
    G = cokluyu_tekle(_kucuk_multi())
    yukseklik_ekle(G, dem)
    egim_ekle(G)
    r = teorem_kontrolu(G)
    assert r["min_indirgenmis_j"] >= -1e-6
    assert r["n_negatif_enerjili_kenar"] > 0
