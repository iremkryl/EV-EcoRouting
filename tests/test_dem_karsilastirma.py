import networkx as nx
import numpy as np
import pytest

from evroute.dem_karsilastirma import dem_karsilastir
from evroute.dem_ornekleme import DemDizisi


def _graf():
    G = nx.DiGraph()
    for i in range(6):
        G.add_node(i, boylam=29.00005 + i * .0003, enlem=41.00005 + i * .00015)
    for i in range(5):
        G.add_edge(i, i+1, uzunluk_m=50.0, bridge=False, tunnel=False)
        G.add_edge(i+1, i, uzunluk_m=50.0, bridge=False, tunnel=False)
    return G


def _dem(z):
    return DemDizisi(np.asarray(z, float), x0=28.998, y0=41.003, dx=0.0001, dy=-0.0001)


def test_ayni_dem_sifir_fark():
    G = _graf()
    z = np.arange(60 * 60, dtype=float).reshape(60, 60)
    d = _dem(z)
    r = dem_karsilastir(G, d, d)
    assert r['ortak_dugum_payi'] == 1.0
    assert r['yukseklik_farki_cop_eksi_srtm']['ham']['rmse'] == pytest.approx(0.0)
    assert r['kenar']['egim_farki_tum']['rmse'] == pytest.approx(0.0)


def test_sabit_ofset_egimi_etkilemez():
    G = _graf()
    x = np.arange(60 * 60, dtype=float).reshape(60, 60)
    r = dem_karsilastir(G, _dem(x+12), _dem(x))
    f = r['yukseklik_farki_cop_eksi_srtm']
    assert f['ham']['rmse'] == pytest.approx(12.0)
    assert f['medyan_ofset_m'] == pytest.approx(12.0)
    assert f['medyan_ofset_cikarilmis']['rmse'] == pytest.approx(0, abs=1e-8)
    assert r['kenar']['egim_farki_tum']['rmse'] == pytest.approx(0, abs=1e-12)


def test_nodata_esigi_korunur():
    G = _graf()
    z = np.ones((60, 60))
    d = _dem(z)
    bozuk = np.full((60, 60), np.nan)
    with pytest.raises(ValueError, match='yetersiz'):
        dem_karsilastir(G, d, _dem(bozuk))


def test_kopru_kenar_haric_istatistik():
    G = _graf()
    G[0][1]['bridge'] = True
    z = np.arange(60 * 60).reshape(60, 60).astype(float)
    r = dem_karsilastir(G, _dem(z), _dem(z))
    assert r['kenar']['n_tunel_kopru'] == 1
    assert r['kenar']['egim_farki_ozel_haric']['n'] == G.number_of_edges()-1
