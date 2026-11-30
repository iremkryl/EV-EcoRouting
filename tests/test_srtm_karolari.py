import zipfile

import pytest

from evroute.srtm_karolari import (HGT_3601_BOYUT, karo_kodu,
                                  gerekli_srtm_karolari, srtm_karosu_bul)


def test_karo_kodu():
    assert karo_kodu(40, 28) == 'N40E028'
    assert karo_kodu(-3, -80) == 'S03W080'


def test_gerekli_srtm_karolari_eksik(tmp_path):
    yollar, eksik = gerekli_srtm_karolari((28.99, 40.99, 29.01, 41.02), tmp_path)
    assert yollar == []
    assert set(eksik) == {'N40E028', 'N40E029', 'N41E028', 'N41E029'}


def test_bozuk_hgt_reddedilir(tmp_path):
    (tmp_path / 'N40E028.hgt').write_bytes(b'123')
    with pytest.raises(ValueError, match='Bozuk'):
        srtm_karosu_bul(40, 28, tmp_path)


def test_zip_bozuk_hgt_reddedilir(tmp_path):
    with zipfile.ZipFile(tmp_path / 'N40E028.SRTMGL1.hgt.zip', 'w') as z:
        z.writestr('N40E028.SRTMGL1.hgt', b'123')
    with pytest.raises(ValueError, match='beklenen boyutta'):
        srtm_karosu_bul(40, 28, tmp_path)
