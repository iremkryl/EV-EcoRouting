import networkx as nx
import pytest

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.rastgele_graflar import rastgele_enerji_grafi, rastgele_potansiyel_grafi
from evroute.yol_algoritmalari import (NegatifCevrimHatasi, NegatifKenarHatasi, astar,
                                       bellman_ford, dijkstra, en_kucuk_oran,
                                       indirgenmis_agirlik, johnson_potansiyeli,
                                       oklid_sezgisel, potansiyelle_astar,
                                       potansiyelle_dijkstra, tutarli_mi,
                                       yukseklik_potansiyeli)

KUTLE = REFERANS_ARAC.kutle_kg
YAKLASIK = dict(rel=1e-9, abs=1e-6)


def _ornek_negatif_kenar_grafi():
    G = nx.DiGraph()
    G.add_edge("S", "A", w=2.0)
    G.add_edge("S", "B", w=3.0)
    G.add_edge("B", "A", w=-2.0)
    G.add_edge("A", "T", w=1.5)
    return G


def test_negatif_kenar_ornegi():
    G = _ornek_negatif_kenar_grafi()
    bf = bellman_ford(G, "S", "T", "w")
    assert bf.maliyet == pytest.approx(2.5)
    assert bf.yol == ("S", "B", "A", "T")
    yanlis = dijkstra(G, "S", "T", "w", negatif_kontrolu=False)
    assert yanlis.maliyet == pytest.approx(3.5)      # klasik Dijkstra YANLIŞ sonuç verir
    with pytest.raises(NegatifKenarHatasi):
        dijkstra(G, "S", "T", "w")
    pi = {"S": 0.0, "B": 0.0, "A": -2.0, "T": -0.5}
    r = potansiyelle_dijkstra(G, "S", "T", "w", pi)
    assert r.maliyet == pytest.approx(2.5)
    assert r.yol == bf.yol


def test_negatif_cevrim_tespit_edilir():
    G = nx.DiGraph()
    G.add_edge(0, 1, w=1.0)
    G.add_edge(1, 2, w=-3.0)
    G.add_edge(2, 1, w=1.0)
    G.add_edge(1, 3, w=1.0)
    with pytest.raises(NegatifCevrimHatasi):
        bellman_ford(G, 0, 3, "w")


def test_negatif_kenar_var_cevrim_yok_hata_vermez():
    G = _ornek_negatif_kenar_grafi()
    r = bellman_ford(G, "S", "A", "w")
    assert r.maliyet == pytest.approx(1.0)
    assert r.yol == ("S", "B", "A")


def test_bellman_ford_networkx_ile_ayni():
    negatif_goruldu = False
    for tohum in range(40):
        G, _ = rastgele_potansiyel_grafi(12, 0.25, tohum)
        negatif_goruldu = negatif_goruldu or any(d["w"] < 0 for _, _, d in G.edges(data=True))
        ref = nx.bellman_ford_path_length(G, 0, 11, weight="w")
        assert bellman_ford(G, 0, 11, "w").maliyet == pytest.approx(ref, **YAKLASIK)
    assert negatif_goruldu


def test_johnson_potansiyeli_negatif_agirlik_birakmaz():
    for tohum in range(30):
        G, _ = rastgele_potansiyel_grafi(12, 0.25, tohum)
        w2 = indirgenmis_agirlik("w", johnson_potansiyeli(G, "w"))
        assert all(w2(u, v, d) >= -1e-9 for u, v, d in G.edges(data=True))


def test_potansiyelle_dijkstra_bellman_ford_ile_ayni():
    for tohum in range(40):
        G, pi = rastgele_potansiyel_grafi(15, 0.2, tohum)
        bf = bellman_ford(G, 0, 14, "w")
        a = potansiyelle_dijkstra(G, 0, 14, "w", pi)
        b = potansiyelle_dijkstra(G, 0, 14, "w", johnson_potansiyeli(G, "w"))
        assert a.maliyet == pytest.approx(bf.maliyet, **YAKLASIK)
        assert b.maliyet == pytest.approx(bf.maliyet, **YAKLASIK)


def test_dijkstra_negatif_olmayan_agirlikta_networkx_ile_ayni():
    for tohum in range(15):
        G = rastgele_enerji_grafi(60, tohum)
        for t in (10, 30, 59):
            ref = nx.dijkstra_path_length(G, 0, t, weight="sure_s")
            assert dijkstra(G, 0, t, "sure_s").maliyet == pytest.approx(ref, **YAKLASIK)


def test_enerji_grafi_negatif_kenar_icerir():
    G = rastgele_enerji_grafi(60, 0)
    assert any(d["batarya_j"] < 0 for _, _, d in G.edges(data=True))


def test_enerji_grafi_indirgenmis_agirliklar_negatif_degil():
    for tohum in range(15):
        G = rastgele_enerji_grafi(60, tohum)
        w2 = indirgenmis_agirlik("batarya_j", yukseklik_potansiyeli(G, KUTLE))
        assert min(w2(u, v, d) for u, v, d in G.edges(data=True)) >= -1e-6


def test_enerji_potansiyelle_dijkstra_ham_enerjide_bellman_ford_ile_ayni():
    for tohum in range(15):
        G = rastgele_enerji_grafi(60, tohum)
        pi = yukseklik_potansiyeli(G, KUTLE)
        for t in (10, 30, 59):
            bf = bellman_ford(G, 0, t, "batarya_j")
            r = potansiyelle_dijkstra(G, 0, t, "batarya_j", pi)
            assert r.maliyet == pytest.approx(bf.maliyet, **YAKLASIK)


def test_astar_sezgiseli_tutarli():
    for tohum in range(10):
        G = rastgele_enerji_grafi(60, tohum)
        w_e = indirgenmis_agirlik("batarya_j", yukseklik_potansiyeli(G, KUTLE))
        for agirlik in ("sure_s", w_e):
            lam = en_kucuk_oran(G, agirlik)
            assert tutarli_mi(G, agirlik, oklid_sezgisel(G, 59, lam), 59)
        kotu = lambda v: 0.0 if v == 59 else 1e9
        assert not tutarli_mi(G, "sure_s", kotu, 59)


def test_astar_dijkstra_ve_bellman_ford_ile_ayni_maliyet():
    for tohum in range(15):
        G = rastgele_enerji_grafi(80, tohum)
        pi = yukseklik_potansiyeli(G, KUTLE)
        w_e = indirgenmis_agirlik("batarya_j", pi)
        lam_t = en_kucuk_oran(G, "sure_s")
        lam_e = en_kucuk_oran(G, w_e)
        for t in (20, 50, 79):
            a = astar(G, 0, t, "sure_s", oklid_sezgisel(G, t, lam_t))
            d = dijkstra(G, 0, t, "sure_s")
            assert a.maliyet == pytest.approx(d.maliyet, **YAKLASIK)
            ae = potansiyelle_astar(G, 0, t, "batarya_j", pi, oklid_sezgisel(G, t, lam_e))
            bf = bellman_ford(G, 0, t, "batarya_j")
            assert ae.maliyet == pytest.approx(bf.maliyet, **YAKLASIK)


def test_astar_ziyaret_dijkstradan_fazla_degil():
    for tohum in range(15):
        G = rastgele_enerji_grafi(80, tohum)
        lam_t = en_kucuk_oran(G, "sure_s")
        for t in (20, 50, 79):
            a = astar(G, 0, t, "sure_s", oklid_sezgisel(G, t, lam_t))
            d = dijkstra(G, 0, t, "sure_s")
            assert a.ziyaret_edilen <= d.ziyaret_edilen


def test_astar_negatif_kenari_reddeder():
    G = _ornek_negatif_kenar_grafi()
    with pytest.raises(NegatifKenarHatasi):
        astar(G, "S", "T", "w", lambda v: 0.0)


def test_ulasilamayan_hedef_none():
    G = nx.DiGraph()
    G.add_edge(0, 1, w=1.0)
    G.add_node(2)
    assert dijkstra(G, 0, 2, "w") is None
    assert bellman_ford(G, 0, 2, "w") is None
    assert astar(G, 0, 2, "w", lambda v: 0.0) is None
