import itertools

import pytest

from evroute.enerji_modeli import (REFERANS_ARAC, AracParametreleri,
                                   indirgenmis_maliyet_j, j_den_kwh, kenar_enerjisi,
                                   kirilma_egimi, kwh_den_j)

V50 = 50.0 / 3.6


def test_birim_donusumu():
    assert kwh_den_j(1.0) == 3.6e6
    assert j_den_kwh(3.6e6) == 1.0
    assert j_den_kwh(kwh_den_j(12.34)) == pytest.approx(12.34)


def test_duz_yol_elle_hesap():
    e = kenar_enerjisi(1000.0, 0.0, 10.0, REFERANS_ARAC)
    assert e.sure_s == pytest.approx(100.0)
    assert e.yuvarlanma_j == pytest.approx(176580.0)
    assert e.aerodinamik_j == pytest.approx(38400.0)
    assert e.yercekimi_j == 0.0
    assert e.yardimci_j == pytest.approx(50000.0)
    assert e.batarya_j == pytest.approx(288866.6667, rel=1e-6)


def test_kirilma_egimi_tekerlek_enerjisini_sifirlar():
    for v in (5.0, V50, 22.0):
        g = kirilma_egimi(v, REFERANS_ARAC)
        assert g < 0
        L = 1000.0
        e = kenar_enerjisi(L, g * L, v, REFERANS_ARAC)
        assert abs(e.tekerlek_j) < 1e-6 * (e.yuvarlanma_j + e.aerodinamik_j)


def test_kirilma_egimi_mertebesi():
    assert -0.0143 < kirilma_egimi(V50, REFERANS_ARAC) < -0.0141


def test_dik_inis_negatif_maliyet():
    e = kenar_enerjisi(500.0, -50.0, V50, REFERANS_ARAC)   # yaklaşık %-10
    assert e.tekerlek_j < 0 and e.batarya_j < 0


def test_hafif_inis_tuketim_surer():
    e = kenar_enerjisi(1000.0, -5.0, V50, REFERANS_ARAC)   # %-0,5
    assert e.tekerlek_j > 0 and e.batarya_j > 0


def test_enerji_dh_ile_monoton_artar():
    onceki = None
    for dh in range(-100, 101, 10):
        b = kenar_enerjisi(500.0, float(dh), 10.0, REFERANS_ARAC).batarya_j
        if onceki is not None:
            assert b > onceki
        onceki = b


def test_gidis_donus_cevrim_enerjisi_pozitif():
    for dh in range(-120, 121, 20):
        yukari = kenar_enerjisi(400.0, float(dh), 10.0, REFERANS_ARAC).batarya_j
        asagi = kenar_enerjisi(400.0, float(-dh), 10.0, REFERANS_ARAC).batarya_j
        assert yukari + asagi > 0


def test_indirgenmis_maliyet_negatif_degil_tum_parametrelerde():
    for eta_d, eta_r, aux in itertools.product((0.8, 0.95, 1.0), (0.0, 0.5, 1.0),
                                                (0.0, 500.0, 3000.0)):
        arac = AracParametreleri(
            ad="t", kutle_kg=1500.0, yuvarlanma_katsayisi=0.012, cd_a_m2=0.7,
            tahrik_verimi=eta_d, rejen_verimi=eta_r, yardimci_guc_w=aux,
            kullanilabilir_kapasite_kwh=40.0)
        for L, dh, v in itertools.product((30.0, 300.0, 3000.0),
                                          range(-150, 151, 25), (2.0, 8.0, 20.0)):
            e = kenar_enerjisi(L, float(dh), v, arac)
            assert indirgenmis_maliyet_j(e, float(dh), arac) >= -1e-6


def test_gecersiz_parametre_hata_verir():
    temel = dict(ad="x", kutle_kg=1500.0, yuvarlanma_katsayisi=0.01, cd_a_m2=0.6,
                 tahrik_verimi=0.9, rejen_verimi=0.6, yardimci_guc_w=300.0,
                 kullanilabilir_kapasite_kwh=40.0)
    for alan, deger in (("kutle_kg", -1.0), ("tahrik_verimi", 0.0),
                        ("rejen_verimi", 1.2), ("kullanilabilir_kapasite_kwh", 0.0)):
        with pytest.raises(ValueError):
            AracParametreleri(**{**temel, alan: deger})
