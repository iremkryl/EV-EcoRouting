import networkx as nx
import numpy as np
import pytest

from evroute.dem_ornekleme import DemDizisi
from evroute.gercek_dem import graf_siniri
from evroute.kopru_inceleme import (akor_sapmasi, bilesen_raporu, capa_dugumleri,
                                    isaretli_bilesenler, osm_baglantisi)

X0, Y0, DX, DY = 29.0, 41.0, 0.001, -0.001


def _yol(n=7, tunel=(), kopru=(), yukseklikler=None):
    G = nx.DiGraph()
    for i in range(n):
        h = 50.0 if yukseklikler is None else yukseklikler[i]
        G.add_node(i, boylam=X0 + (5 + 5 * i + 0.5) * DX, enlem=Y0 + 10.5 * DY,
                   yukseklik_m=h)
    for i in range(n - 1):
        for u, v in ((i, i + 1), (i + 1, i)):
            G.add_edge(u, v, uzunluk_m=100.0, tunnel=(i in tunel), bridge=(i in kopru))
    return G


def _dem(vadi=False):
    z = np.full((30, 80), 50.0)
    if vadi:
        z[:, 20:30] = 10.0
    return DemDizisi(z=z, x0=X0, y0=Y0, dx=DX, dy=DY)


def test_isaretli_bilesenler():
    G = _yol(tunel=(2, 3), kopru=(4,))
    assert len(isaretli_bilesenler(G, tunel=True, kopru=False)) == 1
    assert sorted(isaretli_bilesenler(G, tunel=True, kopru=False)[0]) == [2, 3, 4]
    bil = isaretli_bilesenler(G, tunel=True, kopru=True)
    assert len(bil) == 1 and sorted(bil[0]) == [2, 3, 4, 5]


def test_capa_dugumleri():
    G = _yol(tunel=(2, 3))
    bil = isaretli_bilesenler(G)[0]
    assert sorted(bil) == [2, 3, 4]
    assert sorted(capa_dugumleri(G, bil)) == [2, 4]


def test_akor_sapmasi_duz_ve_vadi():
    G = _yol(n=9)
    assert abs(akor_sapmasi(G, 1, 7, _dem(vadi=False))) < 1e-9
    s = akor_sapmasi(G, 1, 7, _dem(vadi=True))
    assert s == pytest.approx(-40.0, abs=1e-6)


def test_bilesen_raporu_ve_baglanti():
    G = _yol(n=9, tunel=(2, 3, 4))
    bil = isaretli_bilesenler(G)[0]
    r = bilesen_raporu(G, bil, _dem(vadi=True))
    assert r["tunel"] and not r["kopru"] and r["n_dugum"] == 4 and r["n_kenar"] == 3
    assert r["toplam_uzunluk_m"] == 300.0
    assert r["akor_sapma_max_m"] is not None and r["osm"].startswith("https://www.openstreetmap.org/")
    assert osm_baglantisi(41.0, 29.0).endswith("#map=18/41.000000/29.000000")


def test_graf_siniri():
    G = nx.DiGraph()
    G.add_node(1, boylam=29.1, enlem=41.0)
    G.add_node(2, boylam=28.9, enlem=41.2)
    assert graf_siniri(G) == (28.9, 41.0, 29.1, 41.2)
