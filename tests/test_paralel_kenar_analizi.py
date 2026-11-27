import networkx as nx
import pytest

from evroute.paralel_kenar_analizi import paralel_kenar_analizi


def test_paralel_kenar_analizi_sentetik():
    M = nx.MultiDiGraph()
    M.add_edge(1, 2, length=100.0, highway="residential")
    M.add_edge(1, 2, length=105.0, highway="primary")           # daha uzun ama daha hızlı
    M.add_edge(2, 3, length=80.0, highway="residential")
    M.add_edge(3, 4, length=50.0, highway="residential")
    M.add_edge(3, 4, length=50.0, highway="residential")        # özdeş paralel
    M.add_edge(4, 4, length=10.0, highway="service")            # döngü: sayılmaz
    r = paralel_kenar_analizi(M)
    assert r["n_kenar_toplam"] == 5 and r["n_ayri_cift"] == 3 and r["n_paralel_cift"] == 2
    assert r["atilan_km"] == pytest.approx((105.0 + 50.0) / 1000.0)
    assert r["atilan_km_payi"] == pytest.approx(155.0 / 385.0)
    assert r["uzunluk_orani_max"] == pytest.approx(1.05)
    assert r["zaman_kaybi_max"] == pytest.approx((100.0 / (30.0 / 3.6)) / (105.0 / (50.0 / 3.6)) - 1.0)
    assert r["pay_tutulan_yavas"] == 0.5
    assert r["pay_sinif_farkli"] == 0.5


def test_paralel_yok():
    M = nx.MultiDiGraph()
    M.add_edge(1, 2, length=100.0, highway="residential")
    r = paralel_kenar_analizi(M)
    assert r["n_paralel_cift"] == 0 and r["atilan_km"] == 0.0
    assert r["pay_tutulan_yavas"] is None and r["zaman_kaybi_max"] is None
