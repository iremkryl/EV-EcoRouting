import networkx as nx
import pytest

from evroute.kalite_analizi import (dh_uzunluk_bagintisi, kure_elipsoid_uc_oranlari,
                                    negatif_enerji_payi, uc_egim_anatomisi,
                                    uzunluk_oran_analizi)


def _kenar_grafi(kenarlar):
    """kenarlar: [(L, dh), ...]; her kenar ayrı düğüm çifti."""
    G = nx.DiGraph()
    for i, (L, dh) in enumerate(kenarlar):
        u, v = 2 * i, 2 * i + 1
        G.add_node(u, boylam=29.0, enlem=41.0, yukseklik_m=0.0, x=0.0, y=0.0)
        G.add_node(v, boylam=29.0, enlem=41.0, yukseklik_m=float(dh), x=float(L), y=0.0)
        G.add_edge(u, v, uzunluk_m=float(L), dh_m=float(dh), egim=dh / L,
                   highway="residential", tunnel=False, bridge=False, oklid_m=float(L))
    return G


def test_kure_elipsoid_uc_oranlari():
    r_n, r_m = kure_elipsoid_uc_oranlari(41.0)
    assert r_n == pytest.approx(0.99744, abs=1e-4)
    assert r_m == pytest.approx(1.00127, abs=1e-4)


def test_uzunluk_oran_analizi_sentetik():
    G = nx.DiGraph()
    ucler = [((0, 0), (1000, 0), 997.5), ((0, 0), (0, 1000), 1001.3), ((0, 0), (1000, 0), 1200.0)]
    for i, ((x1, y1), (x2, y2), L) in enumerate(ucler):
        u, v = 2 * i, 2 * i + 1
        G.add_node(u, x=float(x1), y=float(y1))
        G.add_node(v, x=float(x2), y=float(y2))
        G.add_edge(u, v, uzunluk_m=L, oklid_m=1000.0)
    r = uzunluk_oran_analizi(G)
    assert r["oran_min"] == pytest.approx(0.9975)
    assert r["pay_lt_0_999"] == pytest.approx(1 / 3)
    assert r["pay_lt_0_99"] == 0.0
    assert r["isaretlilerin_dogu_bati_payi_gt_0_7"] == 1.0
    assert r["ort_oran_dogu_bati_gt_0_8"] == pytest.approx((0.9975 + 1.2) / 2)
    assert r["ort_oran_kuzey_guney_lt_0_3"] == pytest.approx(1.0013)


def test_uc_egim_anatomisi():
    G = _kenar_grafi([(20, 6), (100, 40), (50, 5), (20, -7)])
    r = uc_egim_anatomisi(G, esik=0.25, n_liste=10)
    assert r["n"] == 3
    assert r["pay_L_lt_30"] == pytest.approx(2 / 3)
    assert r["liste"][0]["egim_yuzde"] == pytest.approx(40.0)
    assert uc_egim_anatomisi(G, esik=0.9)["n"] == 0


def test_dh_uzunluk_bagintisi_gurultu_tabani_ve_arazi():
    L = [8, 12, 15, 18, 100, 120, 150, 180]
    taban = _kenar_grafi([(x, 3.0) for x in L])
    arazi = _kenar_grafi([(x, 0.05 * x) for x in L])
    assert dh_uzunluk_bagintisi(taban)["egim_orani_kisa_uzun"] == pytest.approx(10.0, rel=1e-6)
    assert dh_uzunluk_bagintisi(arazi)["egim_orani_kisa_uzun"] == pytest.approx(1.0, rel=1e-6)


def test_negatif_enerji_payi():
    dik = negatif_enerji_payi(_kenar_grafi([(100, 5), (100, -5)]))
    assert dik["pay_negatif_enerjili"] == 0.5 and dik["pay_egim_kirilma_alti"] == 0.5
    hafif = negatif_enerji_payi(_kenar_grafi([(100, 1), (100, -1)]))
    assert hafif["pay_negatif_enerjili"] == 0.0 and hafif["pay_egim_kirilma_alti"] == 0.0
