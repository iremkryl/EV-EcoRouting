from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))

from evroute.soc_kolay_ui import arac_etiketi, osm_aday_ozeti
from evroute.p2_4_entegrasyon import csv_metni
from p3_3_final_kabul import arac_kaynak_denetimi, sentetik_sarj_kabul, sarj_kaynak_denetimi,gercek_kabul
from p3_1_kavsak_dur_kalk_dogrulama import ornek_kavsak_grafi

def test_arac_ve_sarj_model_kabul():
    arac_kaynak_denetimi()
    sentetik_sarj_kabul()
    assert '1800 kg' in arac_etiketi('referans')
    assert '1906 kg' in arac_etiketi('tesla')
    assert '2144 kg' in arac_etiketi('togg')


def test_osm_elenme_nedeni():
    a=SimpleNamespace(durum='ERISIM_DOGRULANMADI')
    s=osm_aday_ozeti((a,a),{})
    assert '2 kayıt, 0' in s and 'erişim doğrulanmadı (2)' in s
    assert 'ilçede şarj istasyonu bulunmadığı anlamına gelmez' in s
    b=SimpleNamespace(durum='OSM_ADAYI_DOGRULANMAMIS')
    p={'secim':None,'istasyon_sayisi':1,'denenen_hedef_sayisi':0}
    assert 'rezervli erişim' in osm_aday_ozeti((b,),p)


def test_osm_kaynak_metaveri():
    G=ornek_kavsak_grafi()
    from pyproj import Transformer
    transform=Transformer.from_crs('EPSG:4326','EPSG:32635',always_xy=True)
    for d in G.nodes.values():
        d['x'],d['y']=transform.transform(d['boylam'],d['enlem'])
    for u,v,d in list(G.edges(data=True)):
        G.add_edge(v,u,**d)
    n=G.nodes[1]
    row={'kimlik':'OSM_node_123','enlem':n['enlem'],'boylam':n['boylam'],
         'erisim':'bilinmiyor','soket':'CCS2','dc_guc_kw':'75',
         'kaynak':'OPENSTREETMAP_DOGRULANMAMIS','indirme_utc':'2026-12-22T10:00:00+00:00',
         'osm_link':'https://www.openstreetmap.org/node/123'}
    r=sarj_kaynak_denetimi(G,csv_metni([row]))
    assert r['kayit']==1 and r['aday']==0 and r['izlenebilirlik_eksik']==0
    assert r['dagilim']=={'ERISIM_DOGRULANMADI':1}
    row['osm_link']=''
    assert sarj_kaynak_denetimi(G,csv_metni([row]))['izlenebilirlik_eksik']==1


def test_graf_kabul_akisi():
    assert gercek_kabul(ornek_kavsak_grafi(),0,2,'togg','yogun').startswith('UYGUN')


def test_bagimsiz_arac_batarya_secimi(tmp_path):
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_string(f"""
from pathlib import Path
from p3_1_kavsak_dur_kalk_dogrulama import ornek_kavsak_grafi
from evroute.soc_kolay_ui import kolay_soc_panel
kolay_soc_panel(ad='uskudar',sigma=30,kaynak=0,hedef=2,root=Path({str(tmp_path)!r}),
 graf_yukle=lambda *a:ornek_kavsak_grafi(),baslangic_adi='A',varis_adi='B',
 geometri_al=lambda a:None,st_folium=lambda *a,**k:None)
""").run()
    assert not app.exception
    assert [x.label for x in app.selectbox[:3]]==['Araç / kütle','Kullanılabilir batarya (kWh)','Trafik senaryosu']
    assert app.selectbox[1].options==['50 kWh','60 kWh']
    app.selectbox[0].set_value('togg').run()
    assert not app.exception and app.selectbox[1].options==['70 kWh','80 kWh']
    app.selectbox[1].set_value(80.).run()
    app.button[0].click().run()
    assert not app.exception and not app.error
    r=app.session_state['kolay_sonuc'][1]
    assert r['arac_kutle_kg']==2144 and r['kapasite_kwh']==80
    app.selectbox[0].set_value('tesla').run()
    assert not app.exception and app.info
    assert app.selectbox[1].options==['55 kWh','65 kWh']
