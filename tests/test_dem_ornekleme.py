import numpy as np
import pytest

from evroute.dem_ornekleme import DemDizisi, dem_oku


def _duzlem_dizisi(H=40, W=50, x0=28.9, y0=41.1, dx=0.001, dy=-0.001,
                   a=300.0, b=500.0, c=25.0):
    i, j = np.mgrid[0:H, 0:W]
    lon = x0 + (j + 0.5) * dx
    lat = y0 + (i + 0.5) * dy
    z = c + a * (lon - x0) + b * (lat - y0)
    return DemDizisi(z=z, x0=x0, y0=y0, dx=dx, dy=dy), (a, b, c)


def test_duzlem_tam_yeniden_uretilir():
    dem, (a, b, c) = _duzlem_dizisi()
    rng = np.random.default_rng(1)
    col = rng.uniform(0.0, 48.0, 200)
    row = rng.uniform(0.0, 38.0, 200)
    lon = dem.x0 + (col + 0.5) * dem.dx
    lat = dem.y0 + (row + 0.5) * dem.dy
    beklenen = c + a * (lon - dem.x0) + b * (lat - dem.y0)
    np.testing.assert_allclose(dem.ornekle(lon, lat), beklenen, rtol=1e-12, atol=1e-9)


def test_piksel_merkezinde_piksel_degeri():
    dem, _ = _duzlem_dizisi()
    lon = dem.x0 + (7 + 0.5) * dem.dx
    lat = dem.y0 + (11 + 0.5) * dem.dy
    assert dem.ornekle(lon, lat) == pytest.approx(dem.z[11, 7], rel=1e-12)


def test_sinir_disi_nan():
    dem, _ = _duzlem_dizisi()
    assert np.isnan(dem.ornekle(dem.x0 - 0.01, dem.y0 - 0.01))
    assert np.isnan(dem.ornekle(dem.x0 + 10.0, dem.y0 - 0.01))


def test_nan_komsu_nan_verir():
    dem, _ = _duzlem_dizisi()
    z = dem.z.copy()
    z[2, 2] = np.nan
    d2 = DemDizisi(z=z, x0=dem.x0, y0=dem.y0, dx=dem.dx, dy=dem.dy)
    lon = dem.x0 + (1.5 + 0.5) * dem.dx
    lat = dem.y0 + (1.5 + 0.5) * dem.dy
    assert np.isnan(d2.ornekle(lon, lat))
    lon2 = dem.x0 + (20.5 + 0.5) * dem.dx
    lat2 = dem.y0 + (20.5 + 0.5) * dem.dy
    assert np.isfinite(d2.ornekle(lon2, lat2))


def test_mozaik_kes_sentetik_geotiff(tmp_path):
    pytest.importorskip("rasterio")
    import rasterio
    from rasterio.transform import from_origin

    res, n = 0.01, 100

    def duzlem(lon, lat):
        return 50.0 + 1000.0 * (lon - 28.0) + 2000.0 * (lat - 40.0)

    yollar = []
    for lo in (28, 29):
        cols = lo + (np.arange(n) + 0.5) * res
        rows = 41.0 - (np.arange(n) + 0.5) * res
        LON, LAT = np.meshgrid(cols, rows)
        p = tmp_path / f"karo_{lo}.tif"
        with rasterio.open(p, "w", driver="GTiff", height=n, width=n, count=1,
                           dtype="float32", crs="EPSG:4326",
                           transform=from_origin(lo, 41.0, res, res)) as ds:
            ds.write(duzlem(LON, LAT).astype("float32"), 1)
        yollar.append(p)
    dem = dem_oku(yollar, (28.95, 40.3, 29.05, 40.4), tampon=0.01)
    rng = np.random.default_rng(0)
    lon = rng.uniform(28.96, 29.04, 100)   # iki karonun dikişini (29.0) aşar
    lat = rng.uniform(40.31, 40.39, 100)
    np.testing.assert_allclose(dem.ornekle(lon, lat), duzlem(lon, lat), atol=1e-2)


def test_dem_gauss_sabit_korunur():
    from evroute.dem_ornekleme import dem_gauss_yumusat
    d = DemDizisi(z=np.full((40, 50), 50.0), x0=28.9, y0=41.1, dx=0.001, dy=-0.001)
    s = dem_gauss_yumusat(d, 100.0, 41.0)
    np.testing.assert_allclose(s.z, 50.0, rtol=1e-12)


def test_dem_gauss_duzlem_ic_bolgede_korunur():
    from evroute.dem_ornekleme import dem_gauss_yumusat
    i, j = np.mgrid[0:60, 0:70]
    z = 10.0 + 0.7 * j + 0.4 * i
    d = DemDizisi(z=z, x0=28.9, y0=41.1, dx=0.001, dy=-0.001)
    s = dem_gauss_yumusat(d, 100.0, 41.0)
    np.testing.assert_allclose(s.z[10:-10, 10:-10], z[10:-10, 10:-10], rtol=1e-9)


def test_dem_gauss_gurultuyu_azaltir():
    from evroute.dem_ornekleme import dem_gauss_yumusat
    rng = np.random.default_rng(0)
    d = DemDizisi(z=rng.normal(0, 1, (80, 80)), x0=28.9, y0=41.1, dx=0.001, dy=-0.001)
    s = dem_gauss_yumusat(d, 100.0, 41.0)
    assert np.std(s.z) < 0.7 * np.std(d.z)


def test_dem_gauss_nan_korunur():
    from evroute.dem_ornekleme import dem_gauss_yumusat
    z = np.full((30, 30), 5.0)
    z[10, 10] = np.nan
    s = dem_gauss_yumusat(DemDizisi(z=z, x0=28.9, y0=41.1, dx=0.001, dy=-0.001), 100.0, 41.0)
    assert np.isnan(s.z[10, 10]) and np.isfinite(s.z[10, 11])


def test_dem_gauss_sigma_sifir_ayni_nesne():
    from evroute.dem_ornekleme import dem_gauss_yumusat
    d = DemDizisi(z=np.ones((5, 5)), x0=0.0, y0=1.0, dx=0.1, dy=-0.1)
    assert dem_gauss_yumusat(d, 0.0, 41.0) is d
