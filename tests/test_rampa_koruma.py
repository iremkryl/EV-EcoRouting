"""D5c rampa frekans tepkisi: mevcut 134 testi DEĞİŞTİRMEZ."""
import math
import numpy as np
import pytest
from evroute.rampa_koruma import (genlik_m, sinus_rampa_dem, teorik_korunma,
                                  rampa_korunma_olc)


def test_genlik_ve_parametre_dogrulama():
    assert genlik_m(100.0) == pytest.approx(20.0 / (2 * math.pi))
    with pytest.raises(ValueError):
        genlik_m(0)
    with pytest.raises(ValueError):
        sinus_rampa_dem(100, "bilinmeyen")
    with pytest.raises(ValueError):
        rampa_korunma_olc(100, "dogu_bati", 0, -1)


def test_teorik_gauss_kurali():
    assert teorik_korunma(200, 0) == 1.0
    assert teorik_korunma(200, 45) == pytest.approx(math.exp(-2 * math.pi ** 2 * 45**2 / 200**2))


@pytest.mark.parametrize("yon", ["dogu_bati", "kuzey_guney"])
@pytest.mark.parametrize("lam", [100.0, 200.0, 400.0])
def test_filtre_yokken_raster_sinusu_korunur(yon, lam):
    r = rampa_korunma_olc(lam, yon, math.pi / 4, 0.0)
    assert r["raster_genlik_korunma"] == pytest.approx(1.0, abs=1e-9)
    assert r["bilinear_10m_genlik_korunma"] > 0.6


@pytest.mark.parametrize("yon", ["dogu_bati", "kuzey_guney"])
def test_h7_sigma80_kisa_dalgayi_siler(yon):
    # H7 önceden belirlenmiştir; beklenti geçsin diye yöntem veya eşik değiştirilmez.
    for lam in (60.0, 100.0):
        r = rampa_korunma_olc(lam, yon, 0, 80.0)
        assert r["raster_genlik_korunma"] < 0.50
        assert r["bilinear_10m_genlik_korunma"] < 0.50


def test_smooth_sinus_yumusatma_teorikle_tutarli():
    r = rampa_korunma_olc(400, "dogu_bati", 0, 45)
    assert abs(r["raster_genlik_korunma"] - r["teorik_korunma"]) < 0.03


def test_daha_buyuk_sigma_daha_cok_genlik_kaybi():
    a = [rampa_korunma_olc(200, "kuzey_guney", 0, s)["raster_genlik_korunma"]
         for s in (0, 20, 45, 80)]
    assert all(x > y for x, y in zip(a, a[1:]))


def test_raster_noktalari_gurultusuz_ve_sonlu():
    d = sinus_rampa_dem(200, "dogu_bati", math.pi / 2)
    assert d.z.shape == (160, 160)
    assert np.isfinite(d.z).all()
    assert abs(d.z.max() - d.z.min()) > 1
