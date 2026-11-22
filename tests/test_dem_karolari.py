from evroute.dem_karolari import (gerekli_karolar, karo_adi, karo_dosyasi_bul, karo_url)


def test_karo_adi_kuzey_dogu():
    assert karo_adi(41, 29) == "Copernicus_DSM_COG_10_N41_00_E029_00_DEM"


def test_karo_adi_guney_bati():
    assert karo_adi(-3, -12) == "Copernicus_DSM_COG_10_S03_00_W012_00_DEM"


def test_gerekli_karolar_istanbul_dort_karo():
    k = gerekli_karolar(28.5, 40.8, 29.5, 41.2)
    assert sorted(k) == [(40, 28), (40, 29), (41, 28), (41, 29)]


def test_gerekli_karolar_tek_karo():
    assert gerekli_karolar(29.01, 40.9, 29.1, 40.95) == [(40, 29)]


def test_karo_url():
    u = karo_url(41, 29)
    assert u.endswith("/Copernicus_DSM_COG_10_N41_00_E029_00_DEM/"
                      "Copernicus_DSM_COG_10_N41_00_E029_00_DEM.tif")
    assert u.startswith("https://copernicus-dem-30m.s3.amazonaws.com/")


def test_karo_dosyasi_bul(tmp_path):
    assert karo_dosyasi_bul(41, 29, tmp_path) is None
    (tmp_path / "Copernicus_DSM_COG_10_N41_00_E029_00_DEM.tif").touch()
    assert karo_dosyasi_bul(41, 29, tmp_path).name.endswith("N41_00_E029_00_DEM.tif")
