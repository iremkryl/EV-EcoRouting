import math

import networkx as nx
import numpy as np
import pytest

from evroute.sentetik_ikiz import (degerlendir, gercek_grafi, gercek_yukseklik,
                                   rastgele_yollar, sentetik_dem, varyant_grafi)

LON0, LAT0 = 29.0, 41.0


def _izgara_grafi(n=12):
    G = nx.DiGraph()
    for i in range(n):
        for j in range(n):
            G.add_node((i, j), boylam=LON0 + 0.0004 * j, enlem=LAT0 + 0.0003 * i)

    def metre(a, b):
        dx = ((G.nodes[a]["boylam"] - G.nodes[b]["boylam"]) * 111320.0
              * math.cos(math.radians(LAT0)))
        dy = (G.nodes[a]["enlem"] - G.nodes[b]["enlem"]) * 111132.0
        return math.hypot(dx, dy)

    for i in range(n):
        for j in range(n):
            for di, dj in ((0, 1), (1, 0)):
                a, b = (i, j), (i + di, j + dj)
                if b in G:
                    L = metre(a, b)
                    for u, v in ((a, b), (b, a)):
                        G.add_edge(u, v, uzunluk_m=L, tunnel=False, bridge=False,
                                   highway="residential", oklid_m=L)
    return G


def _sinir(G):
    lon = [d["boylam"] for _, d in G.nodes(data=True)]
    lat = [d["enlem"] for _, d in G.nodes(data=True)]
    return (min(lon), min(lat), max(lon), max(lat))


def test_sentetik_dem_gurultusuz_dogru():
    G = _izgara_grafi()
    dem = sentetik_dem(_sinir(G), LON0, LAT0, gurultu_m=0.0, bina_orani=0.0)
    Gh = varyant_grafi(G, dem, "ham", 0.0, LAT0)
    Gg = gercek_grafi(G, LON0, LAT0)
    for n, d in Gh.nodes(data=True):
        assert d["yukseklik_m"] == pytest.approx(Gg.nodes[n]["yukseklik_m"], abs=0.1)


def test_sentetik_dem_gurultu_std():
    G = _izgara_grafi()
    dem = sentetik_dem(_sinir(G), LON0, LAT0, gurultu_m=3.0, bina_orani=0.0, tohum=1)
    H, W = dem.z.shape
    i, j = np.mgrid[0:H, 0:W]
    lon = dem.x0 + (j + 0.5) * dem.dx
    lat = dem.y0 + (i + 0.5) * dem.dy
    fark = dem.z - gercek_yukseklik(lon, lat, LON0, LAT0)
    assert np.std(fark) == pytest.approx(3.0, rel=1e-6)


def test_ham_rmse_mertebesi():
    G = _izgara_grafi()
    dem = sentetik_dem(_sinir(G), LON0, LAT0, gurultu_m=3.0, bina_orani=0.0, tohum=2)
    Gh = varyant_grafi(G, dem, "ham", 0.0, LAT0)
    Gg = gercek_grafi(G, LON0, LAT0)
    r = degerlendir(Gh, Gg, [])
    assert 1.5 < r["rmse_yukseklik_m"] < 4.5


def test_degerlendir_ozdes():
    G = _izgara_grafi()
    Gg = gercek_grafi(G, LON0, LAT0)
    yollar = rastgele_yollar(G, n_cift=10, tohum=0, min_uzunluk_m=300.0)
    assert len(yollar) > 0
    r = degerlendir(Gg, Gg, yollar, min_enerji_kwh=0.001)
    assert r["rmse_yukseklik_m"] == 0.0
    assert r["n_enerji_yolu"] > 0
    assert r["enerji_hata_medyan"] == pytest.approx(0.0, abs=1e-12)


def test_varyant_bilinmeyen_hata():
    G = _izgara_grafi()
    dem = sentetik_dem(_sinir(G), LON0, LAT0, gurultu_m=0.0, bina_orani=0.0)
    with pytest.raises(ValueError):
        varyant_grafi(G, dem, "xyz", 1.0, LAT0)


def test_gercek_grafi_analitik():
    G = _izgara_grafi()
    Gg = gercek_grafi(G, LON0, LAT0)
    for n, d in Gg.nodes(data=True):
        beklenen = float(gercek_yukseklik(d["boylam"], d["enlem"], LON0, LAT0))
        assert d["yukseklik_m"] == pytest.approx(beklenen, abs=1e-9)


def test_dem_yumusatma_dogruyu_bozmaz():
    G = _izgara_grafi()
    dem = sentetik_dem(_sinir(G), LON0, LAT0, gurultu_m=0.0, bina_orani=0.0)
    Gd = varyant_grafi(G, dem, "dem", 30.0, LAT0)
    Gg = gercek_grafi(G, LON0, LAT0)
    for n, d in Gd.nodes(data=True):
        assert d["yukseklik_m"] == pytest.approx(Gg.nodes[n]["yukseklik_m"], abs=0.5)
