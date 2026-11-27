import pytest

from evroute.hiz_tablosu import (GENEL_VARSAYILAN_KMH, etiket_var_mi, hiz_belirle,
                                 maxspeed_ayristir)


def test_maxspeed_sayi():
    assert maxspeed_ayristir("50") == 50.0
    assert maxspeed_ayristir(" 70 ") == 70.0


def test_maxspeed_birimli():
    assert maxspeed_ayristir("30 mph") == pytest.approx(48.28032)
    assert maxspeed_ayristir("50 km/h") == 50.0


def test_maxspeed_gecersiz():
    for v in (None, "", "none", "signals", "walk", "3", "200", "TR:urban", float("nan")):
        assert maxspeed_ayristir(v) is None


def test_maxspeed_liste_ve_liste_metni():
    assert maxspeed_ayristir(["50", "30"]) == 30.0
    assert maxspeed_ayristir("['50', '30']") == 30.0
    assert maxspeed_ayristir(["signals", "50"]) == 50.0


def test_hiz_belirle_oncelik():
    assert hiz_belirle({"maxspeed": "60", "highway": "residential"}) == (60.0, "osm")
    assert hiz_belirle({"maxspeed": None, "highway": "residential"}) == (30.0, "tablo")
    assert hiz_belirle({"highway": "primary"}) == (50.0, "tablo")
    assert hiz_belirle({"highway": "bilinmeyen_sinif"}) == (GENEL_VARSAYILAN_KMH, "varsayilan")
    assert hiz_belirle({}) == (GENEL_VARSAYILAN_KMH, "varsayilan")


def test_hiz_belirle_liste_metni_highway():
    assert hiz_belirle({"highway": "['primary', 'secondary']"}) == (50.0, "tablo")
    assert hiz_belirle({"highway": ["secondary", "primary"]}) == (40.0, "tablo")


def test_etiket_var_mi():
    assert etiket_var_mi("yes") and etiket_var_mi(["no", "viaduct"]) and etiket_var_mi("['yes']")
    assert not etiket_var_mi(None) and not etiket_var_mi("no")
    assert not etiket_var_mi(["no"]) and not etiket_var_mi("")
