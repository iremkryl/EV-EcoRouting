import importlib.util
from pathlib import Path

import pytest

spec=importlib.util.spec_from_file_location('birlesik_ozet',Path(__file__).resolve().parents[1]/'scripts'/'p0_3_birlesik_ikiz_ozet.py')
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def satir(seed,sigma,p50,p90,err):
    return {'tohum':seed,'puruz_m':1.5,'gurultu_m':3,'korelasyon_m':65,'sigma_m':sigma,
            'n_od':20,'n_scr_gecerli':16,'pisman_norm_medyan':p50,
            'pisman_norm_p90':p90,'tasarruf_hata_norm_mutlak_p90':err,
            'scr_medyan':.8}


def test_tohum_birlestir_kural_en_kucuk_sigma():
    vals=[]
    for t in range(5):
        vals.extend([satir(t,0,.02,.1,.1),satir(t,20,.005,.03,.02),
                     satir(t,30,.004,.02,.03)])
    summary,choice=mod.tohumlari_birlestir(vals)
    assert len(summary)==3 and len(choice)==1
    assert choice[0]['secim_sigma_m']==20
    assert choice[0]['h6_u_ipucu_kesifsel']
    assert summary[1]['scr_dislanan_pay']== pytest.approx(.2)


def test_tohum_eksikse_reddet():
    vals=[satir(t,0,.1,.1,.1) for t in range(4)]
    with pytest.raises(ValueError,match='Beklenen'):
        mod.tohumlari_birlestir(vals)


def test_eksik_parametre_ve_tekrar_reddedilir():
    vals=[satir(t,0,.1,.1,.1) for t in range(5)]
    vals.append(satir(1,0,.1,.1,.1))
    with pytest.raises(ValueError,match='Tohum eksik'):
        mod.tohumlari_birlestir(vals)
