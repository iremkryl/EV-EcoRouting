from __future__ import annotations
import csv
import importlib.util
import io
import json
import hashlib
import math
from pathlib import Path
import sys
import zipfile

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.p2_4_entegrasyon import (TRAFIK,arac_olustur,
    trafik_senaryosu_grafi,senaryo_grafi_od,tek_od_hesapla,
    _kw,_soket_mevcut,istasyon_eslestir,csv_metni,tek_durak_gercek_aday,
    osm_kayitlarini_csvye)


def _graf():
    # UTM geometrisini kurup OSMnx yerel projenin gerçek node attribute formatını kullan.
    from pyproj import Transformer
    to_utm=Transformer.from_crs(4326,32635,always_xy=True)
    G=nx.DiGraph()
    for i,(lat,lon) in enumerate([(41.02,29.03),(41.0205,29.0305),(41.021,29.031)]):
        x,y=to_utm.transform(lon,lat)
        G.add_node(i,x=x,y=y,enlem=lat,boylam=lon,yukseklik_m=0.)
    for i,j,L,typ in [(0,1,500,'residential'),(1,2,500,'residential'),
                       (0,2,1400,'primary'),(2,0,1400,'primary'),
                       (2,1,500,'residential'),(1,0,500,'residential')]:
        G.add_edge(i,j,uzunluk_m=L,dh_m=0.,hiz_kmh=50 if typ=='primary' else 30,
                   highway=typ,batarya_j=0,sure_s=1,
                   oklid_m=1000. if (i,j) in ((0,2),(2,0)) else 500.)
    return G


def _csv(x):
    return csv_metni(x)


def _station(**kw):
    x=dict(kimlik='OSM_node_123',ad='Deneme',enlem='41.02050000',boylam='29.03050000',
           erisim='yes',soket='CCS2',dc_guc_kw='50',kaynak='OPENSTREETMAP_DOGRULANMAMIS',
           indirme_utc='2026-12-18T00:00:00+00:00',osm_link='https://www.openstreetmap.org/node/123')
    x.update(kw)
    return x


def test_trafik_serbest_mantigi():
    G=_graf();before=dict(G[0][1]);a=arac_olustur('referans',50)
    g=trafik_senaryosu_grafi(G,a,'serbest')
    assert dict(G[0][1])==before
    assert g[0][1]['hiz_kmh']==30
    assert g[0][1]['sure_s']>0
    assert math.isfinite(g[0][1]['batarya_j'])


def test_yogun_ana_yolda_daha_hizli():
    g=trafik_senaryosu_grafi(_graf(),arac_olustur('referans',50),'yogun')
    assert g[0][2]['hiz_kmh']==pytest.approx(50*.65)
    assert g[0][1]['hiz_kmh']==pytest.approx(30*.45)
    assert g[0][1]['sure_s']>0


def test_trafik_kopya_ustune_yeniden_hesapla_idempotent():
    a=arac_olustur('referans',50)
    g=trafik_senaryosu_grafi(_graf(),a,'orta')
    h=trafik_senaryosu_grafi(g,a,'orta')
    assert h[0][1]['hiz_kmh']==pytest.approx(g[0][1]['hiz_kmh'])
    assert h[0][1]['batarya_j']==pytest.approx(g[0][1]['batarya_j'])


def test_arac_kapasitesi_kaynak_senaryo():
    for kod,caps in [('referans',(50,60)),('tesla',(55,65)),('togg',(70,80))]:
        for capacity in caps:
            a=arac_olustur(kod,capacity)
            assert a.kullanilabilir_kapasite_kwh==capacity
            assert a.kutle_kg>0
    with pytest.raises(ValueError):arac_olustur('tesla',75)
    with pytest.raises(ValueError):arac_olustur('empty',50)


def test_trafik_gecersiz():
    with pytest.raises(ValueError):trafik_senaryosu_grafi(_graf(),arac_olustur('referans',50),'gercek')
    G=_graf();G[0][1]['hiz_kmh']=0
    with pytest.raises(ValueError):trafik_senaryosu_grafi(G,arac_olustur('referans',50))


def test_tahminler_sonlu_ve_guvenli():
    r,G=tek_od_hesapla(_graf(),0,2,arac_kodu='referans',kapasite_kwh=50,
                       baslangic_soc=25,rezerv_soc=20,trafik='orta')
    assert r['durum']=='TAMAMLANDI'
    assert r['hizli']['sure_dk']>0
    assert r['eko']['enerji_wh']>0
    assert r['soc_opt']['durum']=='UYGUN'
    assert r['soc_opt']['varis_soc_yuzde']>=20


@pytest.mark.parametrize('x,expected', [('150 kW',150),('50 kW;150 kW',50),
       ('150000 W',150),('junk',None),('0 kW',None),('150',None),('',None),
       ('150 kW;4000 W',4)])
def test_kw_parsing(x,expected):
    assert _kw(x)==expected


@pytest.mark.parametrize('x,truth',[('yes',True),('1',True),('0',False),('no',False),('',False),(None,False)])
def test_socket(x,truth):assert _soket_mevcut(x) is truth


def test_osm_snapping_and_candidate():
    out=istasyon_eslestir(_graf(),_csv([_station()]))
    assert len(out)==1
    assert out[0].dugum==1
    assert out[0].mesafe_m<1
    assert out[0].durum=='OSM_ADAYI_DOGRULANMAMIS'


@pytest.mark.parametrize('change,status', [({'erisim':'private'},'ERISIM_DOGRULANMADI'),
    ({'erisim':'bilinmiyor'},'ERISIM_DOGRULANMADI'),({'soket':'BILINMIYOR'},'CCS2_DOGRULANMADI'),
    ({'dc_guc_kw':''},'GUCU_BILINMIYOR'),({'enlem':'41.030000'},'YOLDAN_UZAK'),
    ({'enlem':'0'},'GECERSIZ_KONUM')])
def test_osm_guvenli_filtre(change,status):
    assert istasyon_eslestir(_graf(),_csv([_station(**change)]))[0].durum==status


def test_osm_kopya_ve_tekrarlama_hatasi():
    with pytest.raises(ValueError):istasyon_eslestir(_graf(),_csv([_station(),_station()]))
    with pytest.raises(ValueError):istasyon_eslestir(_graf(),'a,b\n1,2')


def test_osm_indirme_yalniz_opsiyonel(monkeypatch,tmp_path):
    import evroute.p2_4_entegrasyon as x
    path=tmp_path/'candidate.csv';path.write_text('mevcut',encoding='utf-8')
    with pytest.raises(FileExistsError):x.osm_indir('uskudar',path)
    with pytest.raises(ValueError):x.osm_indir('izmir',tmp_path/'test.csv')


def test_osm_aday_plan_indirimsiz():
    G=_graf();a=istasyon_eslestir(G,_csv([_station(erisim='private')]))
    H=trafik_senaryosu_grafi(G,arac_olustur('referans',50))
    out=tek_durak_gercek_aday(H,0,2,adaylar=a,kapasite_kwh=50,soc=25,
                              rezerv=20,kutle_kg=1800)
    assert out['durum']=='DOGRULANABILIR_ADAY_YOK'


def test_osm_aday_sarj_bolum():
    G=_graf();a=istasyon_eslestir(G,_csv([_station()]))
    H=trafik_senaryosu_grafi(G,arac_olustur('referans',50))
    r=tek_durak_gercek_aday(H,0,2,adaylar=a,kapasite_kwh=50,soc=25,
                            rezerv=20,kutle_kg=1800)
    assert r['durum']=='ADAY_PLAN'
    assert r['secim']['istasyon']=='OSM_node_123'
    assert r['secim']['sarj_dakika']>=0
    assert r['veri_turu']=='DOGRULANMAMIS_OSM_ADAYLARI'


def test_rapor_cli_ziplendi(tmp_path,monkeypatch):
    spec=importlib.util.spec_from_file_location('p24cli',ROOT/'scripts'/'p2_4_trafik_soc_sarj_deneyi.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    G=_graf()
    monkeypatch.setattr(m,'graf_ac',lambda path:G)
    monkeypatch.setattr(m,'ana_bilesen_dugumleri',lambda G:set(G.nodes))
    monkeypatch.setattr(m,'ornek_odler',lambda G,ids,n:[('Örnek',0,2)])
    out=m.calistir(tmp_path,etiket='test',n_od=1,adlar=('uskudar','kadikoy'),
                   soclar=(25.,100.))
    with zipfile.ZipFile(out) as z:
        names=set(z.namelist())
        assert len(names)==6 # 2x CSV+JSON, one summary, one manifest
        manifest=json.loads(z.read('p2_4_test_manifest.json'))
        for name,hash_ in manifest['dosyalar_sha256'].items():
            assert hashlib.sha256(z.read(name)).hexdigest()==hash_
        o=json.loads(z.read('p2_4_test_ozet.json'))
        assert o['ilceler']['uskudar']['n_kayit']==18 # 3 cars *3 traffic*1 od*2 soc
        assert not o['ilceler']['uskudar']['istasyon_snapshot']
    with pytest.raises(FileExistsError):m.calistir(tmp_path,etiket='test',n_od=1,adlar=('uskudar',))


def test_pilot_st_tab_exist():
    import ast
    tree = ast.parse((ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf-8'))
    tabs = [n for n in ast.walk(tree) if isinstance(n, ast.Assign)
            and isinstance(n.value, ast.Call) and ast.unparse(n.value.func) == 'st.tabs']
    assert any(isinstance(t, ast.Tuple) and any(isinstance(e, ast.Name) and e.id == 'sek_p24' for e in t.elts)
               and isinstance(n.value.args[0], (ast.List, ast.Tuple))
               and len(t.elts) == len(n.value.args[0].elts)
               for n in tabs for t in n.targets)
    panel = next(n for n in ast.walk(tree) if isinstance(n, ast.With)
                 and any(ast.unparse(i.context_expr) == 'sek_p24' for i in n.items))
    branch = next(n for n in panel.body if isinstance(n, ast.If)
                  and ast.unparse(n.test) == "'--teknik-arsiv' not in sys.argv")
    calls = {ast.unparse(n.func) for stmt in branch.body for n in ast.walk(stmt) if isinstance(n, ast.Call)}
    assert {'kolay_soc_panel', 'soc_panel'} <= calls
    assert branch.orelse


def test_osm_snapshot_yalniz_acik_bilgi():
    from shapely.geometry import Point
    import geopandas as gpd
    import pandas as pd
    idx=pd.MultiIndex.from_tuples([('node',123),('node',124)],names=['element','id'])
    frame=gpd.GeoDataFrame({
        'amenity':['charging_station','charging_station'],
        'access':['yes','private'],
        'socket:type2_combo':['2','yes'],
        'socket:type2_combo:output':['150 kW',''],
        'name':['Test A','Test B'],
        'motorcar':['yes','yes'],
    },index=idx,geometry=[Point(29.03,41.02),Point(29.04,41.03)],crs='EPSG:4326')
    rows=osm_kayitlarini_csvye(frame)
    assert len(rows)==2
    assert rows[0]['dc_guc_kw']=='150'
    assert rows[1]['dc_guc_kw']==''
    assert rows[0]['kaynak']=='OPENSTREETMAP_DOGRULANMAMIS'
    assert rows[0]['osm_link']=='https://www.openstreetmap.org/node/123'
