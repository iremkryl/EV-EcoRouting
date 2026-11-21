import pytest

from evroute.enerji_modeli import kwh_den_j
from evroute.soc_simulasyonu import yol_soc_simulasyonu

KAP = 10.0   # kWh


def test_doyma_olmadan_soc_azalir():
    r = yol_soc_simulasyonu([kwh_den_j(1.0)], 0.5, KAP)
    assert r.son_soc == pytest.approx(0.4)
    assert r.doyma_kaybi_j == 0.0 and r.uygulanabilir


def test_yuzde_yuzde_geri_kazanim_kaybolur():
    r = yol_soc_simulasyonu([-kwh_den_j(1.0)], 1.0, KAP)
    assert r.son_soc == 1.0
    assert r.doyma_kaybi_j == pytest.approx(kwh_den_j(1.0))


def test_sira_bagimliligi():
    a = kwh_den_j(1.0)
    once_inis = yol_soc_simulasyonu([-a, +a], 1.0, KAP)
    once_cikis = yol_soc_simulasyonu([+a, -a], 1.0, KAP)
    assert once_inis.son_soc == pytest.approx(0.9)      # iniş enerjisi kaybolur
    assert once_cikis.son_soc == pytest.approx(1.0)     # kayıp yok
    assert once_inis.doyma_kaybi_j > 0 and once_cikis.doyma_kaybi_j == 0.0


def test_rezerv_ihlali_isaretlenir():
    r = yol_soc_simulasyonu([kwh_den_j(1.0)] * 3, 0.3, KAP, soc_rezerv=0.15)
    # SoC: 0.3 -> 0.2 -> 0.1 (ihlal: indeks 1)
    assert r.ilk_ihlal_indeksi == 1 and not r.uygulanabilir


def test_gecersiz_girdi():
    with pytest.raises(ValueError):
        yol_soc_simulasyonu([0.0], 1.5, KAP)
    with pytest.raises(ValueError):
        yol_soc_simulasyonu([0.0], 0.5, 0.0)
