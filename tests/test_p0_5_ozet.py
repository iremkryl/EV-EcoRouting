import importlib.util
from pathlib import Path
import pytest

# Betik yardımcı fonksiyonlarını proje kökünden yükle.
path=Path(__file__).resolve().parents[1] / 'scripts' / 'p0_5_ozet.py'
spec=importlib.util.spec_from_file_location('p0_5_ozet_test_module', path)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_five_seed_aggregate_and_gate():
    rows=[]
    for seed in range(5):
        for model, value in [('A',.01),('B',.04),('C',.025)]:
            rows.append(dict(puruz_m=1.5,gurultu_m=3,korelasyon_m=65,sigma_m=30,
                             aralik_m=20,model=model,tohum=seed,
                             medyan_abs_hata_norm=value,p90_abs_hata_norm=value*2,
                             medyan_imzali_hata_norm=value,p90_pisman_norm=value/2,
                             medyan_pisman_norm=value/4,rota_tam_eslesme_pay=.5))
    result=mod.birlestir(rows,5)
    assert len(result)==3
    assert all(x['hucre_karari']=='A' for x in result)


def test_incomplete_seeds_rejected():
    with pytest.raises(ValueError):
        mod.birlestir([dict(puruz_m=0,gurultu_m=1,korelasyon_m=65,sigma_m=0,
                             aralik_m=20,model='A',tohum=0)],5)
