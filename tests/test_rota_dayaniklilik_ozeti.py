from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import csv

import pytest

SPEC = spec_from_file_location("rota_dayaniklilik_ozeti",
                              Path(__file__).resolve().parents[1] / "scripts" / "rota_dayaniklilik_ozeti.py")
MOD = module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def _yaz(path, records):
    with path.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def _rows():
    return [{"tohum": t, "gurultu_m": 1, "korelasyon_m": 15, "sigma_m": s,
             "n_od": 3, "n_istenen_od": 3, "referans": "analitik_sentetik_arazi",
             "pisman_norm_medyan": .01 * (t + 1), "pisman_norm_p90": .02 * (t + 1),
             "pisman_wh_p90": t, "tasarruf_hata_norm_mutlak_p90": .03,
             "tasarruf_hata_pp_mutlak_p90": "", "n_tasarruf_yuzde_gecerli": 0,
             "dugum_yogunlugu_farki_medyan": -.1} for t in range(2) for s in (0, 20)]


def test_matrisi_dogrular_ve_ozetler(tmp_path):
    rows = _rows()
    p = tmp_path / 'veri.csv'
    _yaz(p, rows)
    got = MOD.oku_ve_kontrol([p], tohumlar=(0, 1), gurultu=(1,), korelasyon=(15,), sigma=(0, 20))
    assert len(got) == 4
    ozet = MOD.tohumlari_ozetle(got, tohumlar=(0, 1), gurultu=(1,), korelasyon=(15,), sigma=(0, 20))
    assert len(ozet) == 2
    assert ozet[0]["pisman_norm_medyan_tohum_medyan"] == pytest.approx(.015)
    assert ozet[0]["tasarruf_hata_pp_mutlak_p90_tohum_medyan"] is None


def test_eksik_matrisi_reddeder(tmp_path):
    p = tmp_path / 'veri.csv'
    _yaz(p, _rows()[:-1])
    with pytest.raises(ValueError, match="eksik/fazla"):
        MOD.oku_ve_kontrol([p], tohumlar=(0, 1), gurultu=(1,), korelasyon=(15,), sigma=(0, 20))


def test_ayni_senaryo_tekrari_reddedilir(tmp_path):
    p = tmp_path / 'veri.csv'
    _yaz(p, _rows() + [_rows()[0]])
    with pytest.raises(ValueError, match="Yinelenen"):
        MOD.oku_ve_kontrol([p], tohumlar=(0, 1), gurultu=(1,), korelasyon=(15,), sigma=(0, 20))
