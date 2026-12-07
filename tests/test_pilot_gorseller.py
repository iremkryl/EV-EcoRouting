"""Pilot v0.1 veri sunumunun fizik/enerji modelini değiştirmediğini denetle."""
import pytest
from evroute.pilot_gorseller import (
    karsilastirma_satirlari, karsilastirma_ozeti, profil_satirlari,
    kenar_ortusmesi, dem_satirlari, dem_aralik_ozeti)


def ornek(eko_yol=(1,4,3), fark=100.0):
    def rota(yol, km, dk, wh):
        return {'yol':list(yol), 'mesafe_m':km*1000, 'sure_s':dk*60,
                'enerji_wh':wh, 'mesafe_km':[0.,km], 'yukseklik_m':[60.,75.],
                'kumulatif_wh':[0.,wh], 'cikis_m':15., 'inis_m':0.,
                'max_mutlak_egim_yuzde':7., 'n_negatif_enerjili_kenar':0}
    return {'rotalar':{'hizli':rota((1,2,3),6.5,7.,700.),
                       'kisa':rota((1,2,3),6.,10.,610.),
                       'eko':rota(eko_yol,6.2,11.,600.)},
            'tasarruf':{'tasarruf_wh':fark,'tasarruf_yuzde':fark/700.}}


def test_tablo_wh_kwh_ve_birimler():
    r=karsilastirma_satirlari(ornek())
    assert len(r)==3
    assert r[2]['Net enerji (Wh)']==600.
    assert r[2]['Net enerji (kWh)']==.6
    assert r[2]['Wh/km']==round(600/6.2,2)


def test_ozet_sure_ve_rotalar():
    x=karsilastirma_ozeti(ornek())
    assert x['ek_sure_dk']==pytest.approx(4.)
    assert x['ek_mesafe_m']==pytest.approx(-300.)
    assert not x['ayni_yol']


def test_ozet_ayni_rota():
    x=karsilastirma_ozeti(ornek(eko_yol=(1,2,3)))
    assert x['ayni_yol']


def test_profil_sayisal_uzun_form():
    s=profil_satirlari(ornek(),'enerji')
    assert len(s)==6 and s[-1]['Değer']==600.
    assert s[-1]['Mesafe (km)']==6.2
    assert len(profil_satirlari(ornek(),'yukseklik'))==6
    with pytest.raises(ValueError): profil_satirlari(ornek(),'sacma')


def test_profil_uyumsuz_uzunluk():
    x=ornek(); x['rotalar']['eko']['mesafe_km']=[0]
    with pytest.raises(ValueError):profil_satirlari(x,'yukseklik')


def test_kenar_ortusmesi_yonlu():
    assert kenar_ortusmesi([1,2,3],[1,2,3])==1
    assert kenar_ortusmesi([1,2,3],[3,2,1])==0
    assert kenar_ortusmesi([1,2,3],[1,2,4])==pytest.approx(1/3)
    assert kenar_ortusmesi([1],[1])==1


def test_dem_fark_aralik_ve_etiket():
    tum={0:ornek((1,4,3),100.),30:ornek((1,2,3),80.),45:ornek((1,4,3),50.)}
    sat=dem_satirlari(tum,30)
    assert len(sat)==3
    assert sat[1]['Seçili DEM eko rotasına örtüşme (%)']==100.
    assert sat[0]['Seçili DEM eko rotasına örtüşme (%)']==0.
    d=dem_aralik_ozeti(tum)
    assert (d['min_wh'],d['max_wh'])==(50.,100.)
    assert d['tumunde_pozitif']


def test_dem_bos_ve_olmayan_sigma():
    with pytest.raises(ValueError):dem_aralik_ozeti({})
    with pytest.raises(ValueError):dem_satirlari({0:ornek()},30)


def test_folium_harita_katmanlari_ve_kesikli_yol():
    import networkx as nx
    from evroute.pilot_gorseller import harita_ciz
    G=nx.DiGraph()
    G.add_node(1,enlem=41.0,boylam=29.0)
    G.add_node(3,enlem=41.01,boylam=29.01)
    r=ornek()
    for item in r['rotalar'].values():
        item['geometri']=[[41.0,29.0],[41.003,29.005],[41.01,29.01]]
    harita=harita_ciz(G,r,1,3,'En kısa')
    html=harita.get_root().render()
    assert 'En ekonomik' in html and 'En kısa' in html and 'En hızlı' in html
    assert '10,7' in html  # gri en kısa için dashArray
    assert 'feature_group' in html
