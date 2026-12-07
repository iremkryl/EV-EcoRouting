"""Pilot v0.2 görsel geliştirmeleri için regresyon testleri."""
import math
import pytest
import networkx as nx
from evroute.pilot_gorseller import (
    od_etiketleri, odak_rota_kodu, secili_rota_ozeti, rota_dugum_satirlari,
    harita_ciz,
)
from evroute.pilot_servis import ADLAR


def veri():
    def rota(yol, wh, dk, km):
        return dict(yol=yol, geometri=[[41.01,29.00],[41.02,29.01]],
                    enerji_wh=wh, sure_s=dk*60, mesafe_m=km*1000,
                    n_negatif_enerjili_kenar=4, max_mutlak_egim_yuzde=9,
                    ziyaret_edilen=101, mesafe_km=[0,km], kumulatif_wh=[0,wh])
    return {'rotalar': {
        'hizli':rota([1,2],653.25,7.38,6.641),
        'kisa':rota([1,2],548.33,10.15,6.056),
        'eko':rota([1,2],540.84,10.36,6.088)}}


def test_ornek_nokta_etiketleri_gercek_adres_iddiasi_yok():
    assert od_etiketleri('Doğu → Batı') == ('Doğu örnek noktası','Batı örnek noktası')
    assert od_etiketleri('Alçak → Yüksek') == ('Alçak örnek noktası','Yüksek örnek noktası')
    assert od_etiketleri('belirsiz') == ('Başlangıç örnek noktası','Hedef örnek noktası')


def test_koordinat_etiketi_ve_hatalar():
    x=od_etiketleri('Serbest', (41.123456,29.03456),(41.0,29.1))
    assert '41.12346' in x[0] and '29.10000' in x[1]
    with pytest.raises(ValueError): od_etiketleri('serbest', (41,29), None)
    with pytest.raises(ValueError): od_etiketleri('serbest', (math.nan,29),(41,29))


def test_odak_her_secimde_dogru_rota():
    assert odak_rota_kodu('Üç rota') == 'eko'
    for kod, ad in ADLAR.items():
        assert odak_rota_kodu(ad) == kod
    with pytest.raises(ValueError): odak_rota_kodu('bilinmiyor')


def test_secili_rota_metrikleri_degisiyor():
    r=veri()
    h=secili_rota_ozeti(r, 'hizli')
    e=secili_rota_ozeti(r, 'eko')
    assert h['enerji_wh']==653.25 and e['enerji_wh']==540.84
    assert h['sure_dk']==pytest.approx(7.38)
    assert e['mesafe_km']==pytest.approx(6.088)
    assert h['wh_km']==pytest.approx(653.25/6.641)
    with pytest.raises(ValueError): secili_rota_ozeti(r,'yanlis')


def test_rota_dugum_csv_konum_ve_birimler():
    G=nx.DiGraph()
    G.add_node(1, enlem=41.01,boylam=29.0,yukseklik_m=80)
    G.add_node(2, enlem=41.02,boylam=29.01,yukseklik_m=95)
    rows=rota_dugum_satirlari(G, veri()['rotalar']['eko'])
    assert rows[0]['Düğüm']=='1' and rows[-1]['Yükseklik (m)']==95
    assert rows[-1]['Kümülatif net enerji (Wh)']==540.84
    r=veri()['rotalar']['eko'];r['mesafe_km']=[0]
    with pytest.raises(ValueError): rota_dugum_satirlari(G,r)


def test_odak_harita_katmanlarini_kapatmiyor_vurguluyor():
    import folium
    G=nx.DiGraph()
    G.add_node(1,enlem=41.01,boylam=29.0)
    G.add_node(2,enlem=41.02,boylam=29.01)
    m=harita_ciz(G, veri(),1,2,ADLAR['kisa'])
    gruplar=[child for child in m._children.values() if isinstance(child,folium.FeatureGroup)]
    assert len(gruplar)==3
    assert all(g.show for g in gruplar)
    assert gruplar[-1].layer_name==ADLAR['kisa']
    polylines=[next(c for c in g._children.values() if isinstance(c,folium.PolyLine)) for g in gruplar]
    assert polylines[-1].options['weight']==9
    assert polylines[-1].options['opacity']==1.0
    assert all(p.options['opacity']==pytest.approx(.27) for p in polylines[:-1])
    assert polylines[-1].options['dashArray']=='10,7'


def test_uc_rota_harita_hepsini_belirgin_gosteriyor():
    import folium
    G=nx.DiGraph()
    G.add_node(1,enlem=41.01,boylam=29.0)
    G.add_node(2,enlem=41.02,boylam=29.01)
    m=harita_ciz(G, veri(),1,2,'Üç rota')
    groups=[g for g in m._children.values() if isinstance(g,folium.FeatureGroup)]
    assert len(groups)==3
    assert all(next(p for p in g._children.values() if isinstance(p,folium.PolyLine)).options['opacity']==.9 for g in groups)
