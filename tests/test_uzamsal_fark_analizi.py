import math
import numpy as np
import pytest

from evroute.uzamsal_fark_analizi import (
    fark_istatistikleri, deneysel_semivariogram,
    semivariogram_modeli_uydur, coklu_tohum_degerlendir,
)


def _dugumler(n=25):
    j, i = np.meshgrid(np.arange(n), np.arange(n))
    lon = 29.0 + j.ravel() * 0.00028
    lat = 41.0 + i.ravel() * 0.00022
    return lon, lat


def test_ortalama_ofset_medyan_ofset_farkli():
    h1 = [3.0, 3.0, 3.0, 13.0]
    r = fark_istatistikleri(h1, [0, 0, 0, 0])
    assert r['ortalama_ofset_m'] == pytest.approx(5.5)
    assert r['medyan_ofset_m'] == pytest.approx(3.0)
    assert r['ortalama_ofset_cikmis_rmse_m'] == pytest.approx(math.sqrt(18.75))
    assert r['medyan_ofset_cikmis_rmse_m'] == pytest.approx(5.0)


def test_ofset_degismesi_fark_yapilarini_degistirmez():
    lon, lat = _dugumler(20)
    rng = np.random.default_rng(5)
    z = rng.normal(size=len(lon))
    a = deneysel_semivariogram(lon, lat, z, tohum=3)
    b = deneysel_semivariogram(lon, lat, z + 100.0, tohum=3)
    for u, v in zip(a['bantlar'], b['bantlar']):
        assert u['n_cift'] == v['n_cift']
        if u['semivaryans_m2'] is not None:
            assert u['semivaryans_m2'] == pytest.approx(v['semivaryans_m2'])


def test_sabit_fark_sifir_semivaryans():
    lon, lat = _dugumler(22)
    a = deneysel_semivariogram(lon, lat, np.full(len(lon), 7.0))
    assert a['secilen_cift'] > 0
    assert all(x['semivaryans_m2'] == 0.0 for x in a['bantlar']
               if x['semivaryans_m2'] is not None)
    fit = semivariogram_modeli_uydur(a)
    assert fit['durum'] == 'sabit_fark'


def test_uzaklastikca_lineer_alan_semivaryansi_artar():
    lon, lat = _dugumler(26)
    z = (lon - lon.min()) * 111320.0 * math.cos(math.radians(41.0)) * .02
    d = deneysel_semivariogram(lon, lat, z, tohum=2)
    rows = [r for r in d['bantlar'] if r['semivaryans_m2'] is not None]
    assert len(rows) >= 5
    assert rows[-1]['semivaryans_m2'] > rows[0]['semivaryans_m2'] * 20


def test_sabit_eklenmesi_istatistikte_ortalama_disinda_degismez():
    rng = np.random.default_rng(2)
    z = rng.normal(size=120)
    a = fark_istatistikleri(z, np.zeros_like(z))
    b = fark_istatistikleri(z + 50, np.zeros_like(z))
    assert a['ortalama_ofset_cikmis_rmse_m'] == pytest.approx(b['ortalama_ofset_cikmis_rmse_m'])


def test_sayac_ornekleme_sinirina_uyar():
    lon, lat = _dugumler(50)
    r = deneysel_semivariogram(lon, lat, np.arange(len(lon)),
                              en_cok_dugum=200, en_cok_cift=700)
    assert r['ornek_dugum'] == 200
    assert r['secilen_cift'] <= 700


def test_bos_siniflar_fit_guvensiz():
    lon = [29.0, 29.1]
    lat = [41.0, 41.1]
    d = deneysel_semivariogram(lon, lat, [0, 1])
    assert d['secilen_cift'] == 0
    assert semivariogram_modeli_uydur(d)['durum'] == 'yetersiz_bant'


def test_gecersiz_ortak_dizi_hata():
    with pytest.raises(ValueError):
        fark_istatistikleri([np.nan, np.nan], [0, 1])
    with pytest.raises(ValueError):
        fark_istatistikleri([1, 2], [1])
    with pytest.raises(ValueError):
        deneysel_semivariogram([29, 29], [41], [1, 2])


def test_uc_tohum_ayni_sekle_sahip():
    lon, lat = _dugumler(24)
    z = np.random.default_rng(5).normal(size=len(lon))
    r = coklu_tohum_degerlendir(lon, lat, z, tohumlar=(0, 1, 2), en_cok_dugum=300)
    assert len(r['tekrarlar']) == 3
    assert {x['tohum'] for x in r['tekrarlar']} == {0, 1, 2}
    assert all(len(x['deney']['bantlar']) == 10 for x in r['tekrarlar'])
