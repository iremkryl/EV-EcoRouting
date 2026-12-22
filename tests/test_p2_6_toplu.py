from __future__ import annotations
import csv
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
from evroute.p2_6_saglamlik import rota_soc_dayaniklilik
from evroute.p2_6_sonuc_analizi import rapor_ozeti,sarj_esikleri_deneyi
from evroute.p2_5_sarj_karar import sarj_ve_direkt_karsilastir,sentetik_demo_istasyonu


def graph():
    g=nx.DiGraph()
    for i in range(4):g.add_node(i,x=i*100,y=0,enlem=41,boylam=29,yukseklik_m=0.)
    # 0-1-3 = 400Wh, 200s; 0-2-3 = 500Wh, 40s
    for u,v,e,tm in [(0,1,200,100),(1,3,200,100),(0,2,250,20),(2,3,250,20)]:
        g.add_edge(u,v,batarya_j=e*3600,sure_s=tm,uzunluk_m=100)
    return g


def test_dayaniklilik_norm_uygun_muhafazakar_ihlal():
    g=nx.DiGraph()
    g.add_edge('a','b',batarya_j=600*3600,uzunluk_m=100)
    r=rota_soc_dayaniklilik(g,['a','b'],kapasite_kwh=50,baslangic_soc=21.3,rezerv_soc=20)
    assert [x['durum'] for x in r]==['UYGUN','REZERV_IHLALI','REZERV_IHLALI']
    assert r[0]['rezerv_marji_wh']==pytest.approx(50)
    assert r[1]['ilk_rezerv_ihlal_kenari']==1


def test_dayaniklilik_rejenerasyon_doyumu():
    g=nx.DiGraph()
    g.add_edge(0,1,batarya_j=-200*3600,uzunluk_m=100)
    g.add_edge(1,2,batarya_j=100*3600,uzunluk_m=100)
    r=rota_soc_dayaniklilik(g,[0,1,2],kapasite_kwh=50,baslangic_soc=100,rezerv_soc=20)
    assert r[0]['depolanamayan_rejen_wh']==pytest.approx(200)
    assert r[0]['varis_soc_yuzde']==pytest.approx(99.8)
    assert r[2]['depolanamayan_rejen_wh']==pytest.approx(160)
    assert r[2]['varis_soc_yuzde']==pytest.approx(99.76)


@pytest.mark.parametrize('params',[
    {'kapasite_kwh':0},{'rezerv_soc':35},{'sapmalar':(-0.2,)},
    {'sapmalar':(float('nan'),)},{'kapasite_kwh':float('nan')},
])
def test_dayaniklilik_gecersiz(params):
    data=dict(kapasite_kwh=50,baslangic_soc=30,rezerv_soc=20)
    data.update(params)
    with pytest.raises(ValueError):rota_soc_dayaniklilik(graph(),[0,1,3],**data)


def test_dayaniklilik_kopuk_graf():
    with pytest.raises(ValueError):rota_soc_dayaniklilik(graph(),[0,3],
        kapasite_kwh=50,baslangic_soc=30,rezerv_soc=20)


def test_direkt_bilinen_uygun_hizli_yol_karsilastirmasi():
    g=graph()
    d=sarj_ve_direkt_karsilastir(g,0,3,kapasite_kwh=50,soc=25,rezerv=20,
        kutle_kg=1800,istasyonlar=(sentetik_demo_istasyonu(g,[0,1,3]),),
        direkt_alternatifler=({'tur':'en_hizli','uygun':True,'yol':(0,2,3),'varis_soc_yuzde':24},))
    assert d['direkt']['uygun']
    assert d['direkt']['tur']=='en_hizli'
    assert d['direkt']['sure_dk']==pytest.approx(40/60)
    assert d['direkt']['aday_sayisi']==2
    assert d['durum']=='DIREKT_UYGUN'


def test_direkt_uygunsuz_aday_yok_sayilir():
    g=graph()
    d=sarj_ve_direkt_karsilastir(g,0,3,kapasite_kwh=50,soc=25,rezerv=20,
        kutle_kg=1800,direkt_alternatifler=({'tur':'en_hizli','uygun':False,'yol':(0,2,3)},))
    assert d['direkt']['tur']=='SoC-en-yuksek-varis'


def test_direkt_gecersiz_yol_reddedilir():
    g=graph()
    with pytest.raises(ValueError):sarj_ve_direkt_karsilastir(g,0,3,
        kapasite_kwh=50,soc=25,rezerv=20,kutle_kg=1800,
        direkt_alternatifler=({'uygun':True,'yol':(2,3)},))


def _rapor_zip(tmp_path):
    p=tmp_path/'p2_5_deneme_sonuclar.zip'
    keys=['ilce','guzergah','kaynak','hedef','trafik','soc','kapasite_kwh',
        'sarj_modeli','sarjsiz_uygun','sarj_kaynagi','sarjli_aday_var',
        'karar','sarjli_toplam_dk']
    rows=[]
    for m,t in [('sabit',15.),('kademeli',16.)]:
        rows.append({'ilce':'uskudar','guzergah':'OD','kaynak':'0','hedef':'3',
           'trafik':'serbest','soc':'25','kapasite_kwh':'50',
           'sarj_modeli':m,'sarjsiz_uygun':'False','sarj_kaynagi':'SENTETIK_DEMO',
           'sarjli_aday_var':'True','karar':'YALNIZ_SARJLI_ADAY','sarjli_toplam_dk':str(t)})
    output=io.StringIO();w=csv.DictWriter(output,fieldnames=keys);w.writeheader();w.writerows(rows)
    data=output.getvalue().encode()
    import hashlib
    with zipfile.ZipFile(p,'w') as z:
        z.writestr('p2_5_uskudar_deneme.csv',data)
        z.writestr('p2_5_deneme_manifest.json',json.dumps({'sha256':{'p2_5_uskudar_deneme.csv':hashlib.sha256(data).hexdigest()}}))
    return p


def test_rapor_dedup_model_esleme(tmp_path):
    p=_rapor_zip(tmp_path)
    o=rapor_ozeti(p)
    assert o['kayit_sayisi']==2 and o['benzersiz_senaryo']==1
    assert o['model_suresi_farkli_senaryo']==1
    assert o['kararlar']=={'YALNIZ_SARJLI_ADAY':1}


def test_manifest_tahrifat_red(tmp_path):
    p=_rapor_zip(tmp_path)
    with zipfile.ZipFile(p,'r') as z: original={n:z.read(n) for n in z.namelist()}
    original['p2_5_uskudar_deneme.csv']=b'bozuk'
    with zipfile.ZipFile(p,'w') as z:
        for name,value in original.items():z.writestr(name,value)
    with pytest.raises(ValueError):rapor_ozeti(p)


def test_sarj_esik_senaryolari():
    r=sarj_esikleri_deneyi()
    assert len(r)==4
    assert r[0]['sabit_dk']==r[0]['kademeli_dk']
    assert all(x['kademeli_dk']>=x['sabit_dk'] for x in r)
    assert any(x['kademeli_dk']>x['sabit_dk'] for x in r)


def test_arayuz_degisiklikleri():
    t=(ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf-8')
    assert 'pilot v0.5.' in t
    assert 'Denenen şarj hedefi sayısı' in t
    assert 'Enerji belirsizliğine karşı SoC dayanıklılığı' in t
    assert 'şarjsız uygulanabilir rota' in t
    assert 'Hesaplanan şarj hedefi:' not in t


def test_cli_raporu(tmp_path):
    import importlib.util
    spec=importlib.util.spec_from_file_location('p26',(ROOT/'scripts/p2_6_soc_enerji_stres_denetimi.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    src=_rapor_zip(tmp_path)
    dest=mod.calistir(src,root=tmp_path)
    assert dest.exists()
    with zipfile.ZipFile(dest) as z:
        o=json.loads(z.read('p2_6_p25_kalite_ozeti.json'))
        assert o['benzersiz_senaryo']==1
        assert 'p2_6_sarj_esik_karsilastirmasi.csv' in z.namelist()
    # Her iki cagri da ayni gecici cikti konumunu kullanmali.
    # Aksi halde varsayilan ROOT/reports icine sentetik test raporu yazilir.
    assert dest.parent == tmp_path/'reports'
    with pytest.raises(FileExistsError):
        mod.calistir(src, root=tmp_path)


def test_gercek_graf_taramasi_sahte_agda(tmp_path,monkeypatch):
    import importlib.util
    import evroute.pilot_servis as ps
    import evroute.p2_4_entegrasyon as en
    spec=importlib.util.spec_from_file_location('p26real',ROOT/'scripts/p2_6_soc_enerji_stres_denetimi.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    g=graph()
    monkeypatch.setattr(ps,'graf_ac',lambda path:g)
    monkeypatch.setattr(ps,'ana_bilesen_dugumleri',lambda graph:set(graph.nodes))
    monkeypatch.setattr(ps,'ornek_odler',lambda graph,ids,n:[('Deneme',0,3)])
    monkeypatch.setattr(en,'trafik_senaryosu_grafi',lambda graph,arac,trafik:graph)
    monkeypatch.setattr(en,'arac_olustur',lambda kod,kap:object())
    monkeypatch.setattr(en,'senaryo_grafi_od',lambda graph,s,t,arac,soc,rezerv:{
        'durum':'TAMAMLANDI','soc_opt':{'durum':'UYGUN','yol':(0,1,3),
        'sure_dk':200/60,'varis_soc_yuzde':soc-0.8}})
    rows,o=mod.gercek_graf_taramasi(tmp_path,adlar=('uskudar','kadikoy'),
        n_od=1,trafikler=('serbest','orta'),soclar=(25.,))
    assert len(rows)==4 and o['toplam_kosul']==4
    assert o['nominal_uygun']==4
    assert all(row['stres10_uygun'] and row['stres20_uygun'] for row in rows)
    source=_rapor_zip(tmp_path)
    dest=mod.calistir(source,gercek_graf=True,root=tmp_path,n_od=1)
    with zipfile.ZipFile(dest) as z:
        assert 'p2_6_gercek_graf_soc_stres.csv' in z.namelist()
        assert 'p2_6_gercek_graf_soc_stres_ozet.json' in z.namelist()
