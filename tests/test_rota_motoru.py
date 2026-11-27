import networkx as nx
import pytest

from evroute.rastgele_graflar import rastgele_enerji_grafi
from evroute.rota_motoru import RotaMotoru, rota_ozeti, yol_gecerli_mi, yol_maliyeti
from evroute.yol_algoritmalari import (bellman_ford, indirgenmis_agirlik, oklid_sezgisel,
                                       tutarli_mi)


def test_en_ekonomik_bellman_ford_ile_ayni():
    for tohum in range(6):
        G = rastgele_enerji_grafi(70, tohum)
        m = RotaMotoru(G)
        for t in (15, 40, 69):
            bf = bellman_ford(G, 0, t, "batarya_j")
            a = m.en_ekonomik(0, t)
            d = m.en_ekonomik_dijkstra(0, t)
            assert a.maliyet == pytest.approx(bf.maliyet, rel=1e-9, abs=1e-6)
            assert d.maliyet == pytest.approx(bf.maliyet, rel=1e-9, abs=1e-6)


def test_en_hizli_ve_en_kisa_networkx_ile_ayni():
    for tohum in range(6):
        G = rastgele_enerji_grafi(70, tohum)
        m = RotaMotoru(G)
        for t in (15, 40, 69):
            assert m.en_hizli(0, t).maliyet == pytest.approx(
                nx.dijkstra_path_length(G, 0, t, weight="sure_s"), rel=1e-9)
            assert m.en_kisa(0, t).maliyet == pytest.approx(
                nx.dijkstra_path_length(G, 0, t, weight="uzunluk_m"), rel=1e-9)


def test_sezgiseller_tutarli():
    for tohum in range(4):
        G = rastgele_enerji_grafi(70, tohum)
        m = RotaMotoru(G)
        t = 69
        assert tutarli_mi(G, "sure_s", oklid_sezgisel(G, t, m.lam_sure), t)
        assert tutarli_mi(G, "uzunluk_m", oklid_sezgisel(G, t, m.lam_uzunluk), t)
        assert tutarli_mi(G, indirgenmis_agirlik("batarya_j", m.pi),
                          oklid_sezgisel(G, t, m.lam_enerji), t)


def test_yol_gecerli_ve_maliyet_tutarli():
    G = rastgele_enerji_grafi(70, 1)
    m = RotaMotoru(G)
    r = m.en_ekonomik(0, 50)
    assert yol_gecerli_mi(G, r.yol, 0, 50)
    assert yol_maliyeti(G, r.yol, "batarya_j") == pytest.approx(r.maliyet, rel=1e-9, abs=1e-6)
    oz = rota_ozeti(G, r.yol)
    assert oz["batarya_j"] == pytest.approx(r.maliyet, rel=1e-9, abs=1e-6)
    assert oz["n_kenar"] == len(r.yol) - 1


def test_gecersiz_yol_reddedilir():
    G = rastgele_enerji_grafi(70, 1)
    yok = next((a, b) for a in G.nodes for b in G.nodes if a != b and not G.has_edge(a, b))
    assert not yol_gecerli_mi(G, yok, yok[0], yok[1])
    r = RotaMotoru(G).en_ekonomik(0, 50)
    assert not yol_gecerli_mi(G, r.yol, 1, 50)
    assert not yol_gecerli_mi(G, r.yol, 0, 49)
