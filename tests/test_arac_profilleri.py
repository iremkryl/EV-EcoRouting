import pytest

from evroute.arac_profilleri import AracKatalogKaydi, profil_getir, soc_icin_kapasite


def test_referans_50_kwh():
    assert soc_icin_kapasite(profil_getir('referans')) == 50.0


def test_togg_brut_kapasite_soc_kapasitesi_degil():
    p = profil_getir('togg_t10x_v2_2025')
    assert p.brut_batarya_kwh == 88.5
    assert p.kullanilabilir_batarya_kwh is None
    with pytest.raises(ValueError, match='doğrulanmadı'):
        soc_icin_kapasite(p)


def test_tesla_batarya_kapasitesi_bilinmiyor():
    p = profil_getir('tesla_modely_rwd_2026')
    assert p.brut_batarya_kwh is None
    assert p.kullanilabilir_batarya_kwh is None
    with pytest.raises(ValueError):
        soc_icin_kapasite(p)


def test_acik_varsayim_kapasitesi_mumkun():
    p = profil_getir('togg_t10x_v2_2025')
    assert soc_icin_kapasite(p, acik_kullanilabilir_kwh=80.0) == 80.0
    with pytest.raises(ValueError, match='brüt'):
        soc_icin_kapasite(p, acik_kullanilabilir_kwh=90.0)


def test_bilinmeyen_profil_hata():
    with pytest.raises(ValueError):
        profil_getir('tesla_x')


def test_katalog_sayi_dogrulama():
    p = profil_getir('referans')
    data = vars(p).copy()
    data['brut_batarya_kwh'] = float('nan')
    with pytest.raises(ValueError):
        AracKatalogKaydi(**data)
