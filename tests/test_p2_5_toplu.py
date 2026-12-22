from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.p2_5_sarj_karar import (
    sarj_suresi_dk,koridor_sirasi,sentetik_demo_istasyonu,
    soc_profil_noktalari,sarj_ve_direkt_karsilastir,sarj_modeli_degistir)
from evroute.p2_4_entegrasyon import (csv_metni,istasyon_eslestir,
    trafik_senaryosu_grafi,arac_olustur)


def _graf():
    G=nx.DiGraph()
    for n,x,y in [(0,0,0),(1,500,0),(2,1000,0),(3,250,1000),(4,750,1000)]:
        G.add_node(n,x=x,y=y,enlem=41.02+y/111000,
                   boylam=29.03+x/85000,yukseklik_m=0.)
    for u,v,e,L in [(0,1,400,500),(1,2,400,500),(0,2,900,1000),
                    (0,3,400,1100),(3,4,400,500),(4,2,400,1100)]:
        G.add_edge(u,v,batarya_j=e*3600.,sure_s=L/10.,uzunluk_m=L,
                   dh_m=0.,hiz_kmh=36.,highway='residential',
                   oklid_m=math.hypot(G.nodes[u]['x']-G.nodes[v]['x'],
                                       G.nodes[u]['y']-G.nodes[v]['y']))
    return G


def _osm(kod,lat,lon,status='yes'):
    return {'kimlik':code if (code:=kod) else kod,'ad':'Test adayı',
         'enlem':str(lat),'boylam':str(lon),'erisim':status,'soket':'CCS2',
         'dc_guc_kw':'75','kaynak':'OSM_SNAPSHOT', 'indirme_utc':'2026-12-18',
         'osm_link':''}


def test_sarj_modeli_doyum_etkisi():
    sabit=sarj_suresi_dk(50,30,90,100,model='sabit',baglanti_dk=0)
    kad=sarj_suresi_dk(50,30,90,100,model='kademeli',baglanti_dk=0)
    assert sabit==pytest.approx(20.)
    assert kad>sabit
    assert sarj_suresi_dk(50,60,80,100,model='kademeli',baglanti_dk=4)>4
    assert sarj_suresi_dk(50,80,80,100)==0


@pytest.mark.parametrize('kw',[{'guc_kw':0},{'hedef_soc':101},{'baslangic_soc':50,'hedef_soc':49},
    {'kapasite_kwh':-1},{'model':'gercek'},{'verim':1.2},{'baglanti_dk':-1},
    {'kapasite_kwh':float('nan')}])
def test_gecersiz_sarj(kw):
    default=dict(kapasite_kwh=50,baslangic_soc=20,hedef_soc=50,guc_kw=75)
    default.update(kw)
    with pytest.raises(ValueError):sarj_suresi_dk(**default)


def test_demo_istasyonu_acik_isaretli():
    g=_graf();s=sentetik_demo_istasyonu(g,[0,1,2])
    assert s.dugum==1 and s.kod=='SENTETIK_DEMO'
    assert 'SENTETIK' in s.kaynak
    assert sentetik_demo_istasyonu(g,[0,2]) is None


def test_uygunsuz_direkt_ama_sarj_ile_uygun():
    g=_graf();s=sentetik_demo_istasyonu(g,[0,1,2])
    r=sarj_ve_direkt_karsilastir(g,0,2,kapasite_kwh=50,soc=21.2,rezerv=20,
         kutle_kg=1800,istasyonlar=[s],baz_yol=[0,1,2],model='sabit')
    assert r['durum']=='YALNIZ_SARJLI_ADAY'
    assert not r['direkt']['uygun']
    assert r['secim'] is not None
    assert r['secim']['istasyon']=='SENTETIK_DEMO'
    assert r['secim']['hedefe_varis_soc']>=20
    assert r['secim']['rota1']==(0,1)
    assert r['secim']['rota2']==(1,2)
    assert r['denenen_hedef_sayisi']>0


def test_modeller_ayni_yollari_tekrar_hesaplamadan_karsilastirir():
    g=_graf();st=sentetik_demo_istasyonu(g,[0,1,2])
    a=sarj_ve_direkt_karsilastir(g,0,2,kapasite_kwh=50,soc=21.2,rezerv=20,
       kutle_kg=1800,istasyonlar=(st,),model='sabit')
    b=sarj_modeli_degistir(a,50,model='kademeli')
    assert b['durum']=='YALNIZ_SARJLI_ADAY'
    assert b['secim']['toplam_dakika']>=a['secim']['toplam_dakika']-1e-8
    assert len(a['alternatifler'])==len(b['alternatifler'])
    assert a['direkt']==b['direkt']


def test_kesin_rotasiz_ve_direkt_durumlari():
    g=_graf()
    r=sarj_ve_direkt_karsilastir(g,0,2,kapasite_kwh=50,soc=21.2,rezerv=20,
                                 kutle_kg=1800)
    assert r['durum']=='ROTA_BULUNAMADI'
    x=sarj_ve_direkt_karsilastir(g,0,2,kapasite_kwh=50,soc=25,rezerv=20,
                                 kutle_kg=1800)
    assert x['durum']=='DIREKT_UYGUN'


def test_osm_istasyon_koridor_sirasi():
    g=_graf()
    # gerçek indekste UTM koordinatları geometrik eşleştirilmeli
    # Burada yalnızca koridor sıralayıcıyı soyut OSM veri modeliyle doğruluyoruz.
    from evroute.p2_4_entegrasyon import IstasyonAdayi
    a=IstasyonAdayi('yakın',1,0.,75.,'OSM_ADAYI_DOGRULANMAMIS','A','OSM','')
    b=IstasyonAdayi('uzak',3,0.,75.,'OSM_ADAYI_DOGRULANMAMIS','B','OSM','')
    c=IstasyonAdayi('özel',4,0.,75.,'ERISIM_DOGRULANMADI','C','OSM','')
    ranked=koridor_sirasi(g,0,2,[b,c,a],baz_yol=(0,1,2),azami_aday=2)
    assert [v.kod for v,d in ranked]==['yakın','uzak']
    assert ranked[0][1]==pytest.approx(0)
    assert ranked[1][1]>0
    with pytest.raises(ValueError):koridor_sirasi(g,0,2,[a],azami_aday=0)


def test_dolu_bataryada_spark_soh_chart():
    g=_graf()
    p=soc_profil_noktalari(g,[0,1,2],kapasite_kwh=50,baslangic_soc=25,rezerv_soc=20)
    assert len(p)==3 and p[-1]['Mesafe (km)']==pytest.approx(1)
    assert p[-1]['SoC (%)']==pytest.approx(23.4)
    assert p[0]['Rezerv (%)']==20


def test_pilot_v051_yeni_ekranlar_ve_eskiler():
    text=(ROOT/'scripts'/'pilot_uygulama.py').read_text(encoding='utf-8')
    assert 'Çalışma bölgesi' in text and "'kadikoy'" in text
    assert 'sentetik_demo_istasyonu' in text
    assert 'OSM şarj adaylarını indir' in text
    assert 'soc_profil_noktalari' in text
    assert 'Batarya doluluğuna göre yönlendirme ve şarj durağı planlama henüz eklenmedi' not in text
    assert "'pilot_ornek_senaryo'" in text
    assert 'p25_rapor' in text


def test_toplu_tek_komut_zip(tmp_path,monkeypatch):
    spec=importlib.util.spec_from_file_location('p25cli',ROOT/'scripts'/'p2_5_sarj_egrisi_karsilastirma.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    g=_graf()
    monkeypatch.setattr(m,'graf_ac',lambda path:g)
    monkeypatch.setattr(m,'ana_bilesen_dugumleri',lambda G:set(G.nodes))
    monkeypatch.setattr(m,'ornek_odler',lambda G,ids,n:[('Demo',0,2)])
    out=m.calistir(tmp_path,etiket='test1',adlar=('uskudar','kadikoy'),
         n_od=1,trafikler=('serbest',),soclar=(21.2,25.))
    with zipfile.ZipFile(out) as z:
        names=z.namelist()
        assert len(names)==6 # 2 CSV + 2 istasyon JSON + özet ve manifest
        mani=json.loads(z.read('p2_5_test1_manifest.json'))
        for f,h in mani['sha256'].items():assert hashlib.sha256(z.read(f)).hexdigest()==h
        o=json.loads(z.read('p2_5_test1_ozet.json'))
        assert o['ilceler']['uskudar']['satir']==4
        assert o['ilceler']['uskudar']['istasyon_turu']=={'SENTETIK_DEMO':4}
        csv1=list(csv.DictReader(io.StringIO(z.read('p2_5_uskudar_test1.csv').decode('utf-8-sig'))))
        assert len(csv1)==4
        assert set(r['sarj_modeli'] for r in csv1)=={'sabit','kademeli'}
    with pytest.raises(FileExistsError):m.calistir(tmp_path,etiket='test1',adlar=('uskudar',))
