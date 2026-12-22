"""SoC karar özeti: optimumluk ve istasyon iddialarını korumalı sun."""
import sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.bitirme_soc_karar import karar_ozeti


def ana(*, uygun=True, marj=40):
    return {'durum':'TAMAMLANDI','soc_opt':(
        {'durum':'UYGUN','sure_dk':12.,'varis_soc_yuzde':21.5,'rezerv_marji_wh':marj}
        if uygun else {'durum':'ROTA_YOK'})}


def hizli(durum='UYGUN', *, stres=False):
    rows=[{'sapma_yuzde':0.,'hizli_durum':durum,'hizli_dk':10.,
           'hizli_varis_soc':21.1,'hizli_marj_wh':100.,'enerji_durum':'UYGUN'}]
    if stres:rows.append({'sapma_yuzde':20.,'hizli_durum':'ROTA_YOK','enerji_durum':'ROTA_YOK'})
    return {'sonuclar':rows}


def test_tek_bakista_enerji_ve_zaman():
    o=karar_ozeti(ana(),hizli())
    assert o['durum']=='UYGUN'
    assert o['satirlar'][0]['Süre (dk)']=='12.00'
    assert o['satirlar'][1]['Süre (dk)']=='10.00'
    assert o['satirlar'][2]['Durum']=='Aday bulunamadı'
    assert 'rezerv sınırına yakın' in o['uyari']


def test_hizli_hesaplanmazsa_optimum_iddiasi_yok():
    o=karar_ozeti(ana())
    assert o['satirlar'][1]['Durum']=='Hesaplanmadı'
    assert 'doğrulanamadı' in o['mesaj']


def test_arama_limiti_rota_yok_degildir():
    o=karar_ozeti(ana(),hizli('LIMIT_ASILDI'))
    assert o['satirlar'][1]['Durum']=='Arama sınırı'
    assert 'arama sınırı aşıldı' in o['uyari']


def test_sarjli_aday_asla_dogrulanmis_gosterilmez():
    p={'secim':{'toplam_dakika':30.,'hedefe_varis_soc':25.}}
    o=karar_ozeti(ana(uygun=False),hizli('ROTA_YOK'),p)
    assert o['durum']=='SARJ_ADAYI'
    assert o['satirlar'][2]['Durum']=='Doğrulanmamış aday'
    assert 'müsaitlik' in o['uyari']


def test_sarjsiz_yol_yok_sarj_yok():
    o=karar_ozeti(ana(uygun=False),hizli('ROTA_YOK'))
    assert o['durum']=='BELIRSIZ'
    assert 'gerçek ulaşımın imkânsız' in o['mesaj']


def test_stres_sonuclari_uyari_verir():
    o=karar_ozeti(ana(marj=100),hizli(stres=True))
    assert '+%20' in o['uyari']


def test_fast_uygun_ekonomik_yoksa_veri_tutarsiz():
    with pytest.raises(ValueError,match='enerji-optimum'):
        karar_ozeti(ana(uygun=False),hizli())


def test_senaryo_ve_manj_esigi_dogrulanir():
    with pytest.raises(ValueError):karar_ozeti({'durum':'YOL_YOK'})
    with pytest.raises(ValueError):karar_ozeti(ana(),marj_esigi_wh=-1)
