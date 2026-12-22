from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import math
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.p2_7_robust_plan import (
    enerji_stres_grafi,stres_altinda_yeniden_rota,sarjli_aday_stres_kontrol,
    istasyon_csv_kalite)


def graph():
    """Nominalde daha iyi ama yuksek baslangic talebiyle streste dayanıksız rota."""
    g=nx.DiGraph()
    for n,alt in ((0,0.),(1,120.),(2,0.),(3,0.)):
        g.add_node(n,x=n*10.,y=n*5.,enlem=41.,boylam=29.,yukseklik_m=alt)
    # 0-1-3: 700-200=500 Wh nominal, ama ilk dik cikis nedeniyle sadece
    # 750Wh butceyle gecilebilir; %10 stres bunun uzerine cikar.
    for u,v,wh,dak in ((0,1,700,100),(1,3,-200,100),
                       (0,2,275,100),(2,3,275,100)):
        g.add_edge(u,v,batarya_j=wh*3600.,sure_s=dak,uzunluk_m=100.,hiz_kmh=36.,dh_m=0.)
    return g


def kwargs():
    return dict(kapasite_kwh=50.,baslangic_soc=21.5,rezerv_soc=20.,
                kutle_kg=REFERANS_ARAC.kutle_kg)


def test_enerji_stres_grafi_kopya_ve_isaret():
    G=graph();H=enerji_stres_grafi(G,.2)
    assert H is not G
    assert G[0][1]['batarya_j']==700*3600.
    assert H[0][1]['batarya_j']==pytest.approx(840*3600)
    assert H[1][3]['batarya_j']==pytest.approx(-160*3600)
    assert H[0][2]['batarya_j']==pytest.approx(330*3600)
    assert 'p27_sapma' not in G.graph
    with pytest.raises(ValueError,match='tekrar'):
        enerji_stres_grafi(H,.2)

@pytest.mark.parametrize('delta',[float('nan'),-0.1,1.01,float('inf')])
def test_gecersiz_sapma(delta):
    with pytest.raises(ValueError):enerji_stres_grafi(graph(),delta)


def test_stres_de_gercekten_farkli_yol_buldu():
    G=graph();r=stres_altinda_yeniden_rota(G,0,3,**kwargs(),yollar_dahil=True)
    normal,ten,twenty=r['sonuclar']
    assert all(x['nominal_uygun'] for x in r['sonuclar'])
    assert r['yollar'][0.]==(0,1,3)
    assert r['yollar'][.2]==(0,2,3)
    assert normal['nominal_yol_streste_uygun']
    assert ten['yeniden_yol_kurtardi'] and twenty['yeniden_yol_kurtardi']
    assert not twenty['nominal_yol_streste_uygun']
    assert twenty['yeniden_opt_uygun'] and twenty['nominal_yoldan_farkli']
    assert twenty['yeniden_opt_varis_soc']>=20.
    assert G[0][1]['batarya_j']==700*3600


def test_yuksek_rezervde_nominal_varama():
    G=graph()
    r=stres_altinda_yeniden_rota(G,0,3,kapasite_kwh=50.,
        baslangic_soc=20.1,rezerv_soc=20.,kutle_kg=1800)
    assert not r['sonuclar'][0]['yeniden_opt_uygun']
    assert all(not x['yeniden_yol_kurtardi'] for x in r['sonuclar'])
    assert all(x['nominal_yol_streste_uygun'] is None for x in r['sonuclar'])


def test_nominal_sonuc_uyusmayan_yol_reddedilir():
    r={'durum':'UYGUN','yol':(1,3),'varis_soc_yuzde':20.}
    with pytest.raises(ValueError):
        stres_altinda_yeniden_rota(graph(),0,3,**kwargs(),nominal_sonuc=r)


def test_gercek_sarj_bacaklari_sapma_ile_sure_uzar():
    g=graph()
    p={'rota1':(0,2),'rota2':(2,3),'sarj_hedef_soc':30.,'sarj_gucu_kw':75.}
    r=sarjli_aday_stres_kontrol(g,p,kapasite_kwh=50.,
        baslangic_soc=25.,rezerv_soc=20.)
    assert len(r)==3 and all(x['uygun'] for x in r)
    assert r[2]['istasyon_varis_soc'] < r[0]['istasyon_varis_soc']
    assert r[2]['sarj_dk']>r[0]['sarj_dk']
    assert r[2]['toplam_dk']>r[0]['toplam_dk']


def test_sarj_plani_ilk_bacak_streste_ihlal():
    g=graph()
    p={'rota1':(0,1),'rota2':(1,3),'sarj_hedef_soc':60.,'sarj_gucu_kw':75.}
    r=sarjli_aday_stres_kontrol(g,p,kapasite_kwh=50.,
        baslangic_soc=21.5,rezerv_soc=20.)
    assert r[0]['uygun']
    assert not r[1]['uygun'] and not r[2]['uygun']
    assert r[2]['toplam_dk'] is None


def test_sarj_kopuk_bacak_reddedilir():
    p={'rota1':(0,1),'rota2':(2,3),'sarj_hedef_soc':60,'sarj_gucu_kw':75}
    with pytest.raises(ValueError):sarjli_aday_stres_kontrol(graph(),p,
        kapasite_kwh=50.,baslangic_soc=25.,rezerv_soc=20.)


def _csv():
    keys=['kimlik','enlem','boylam','erisim','soket','dc_guc_kw','kaynak','indirme_utc']
    rows=[{'kimlik':'OSM_node_1','enlem':41.02,'boylam':29.1,'erisim':'public',
           'soket':'CCS2','dc_guc_kw':60,'kaynak':'OSM',
           'indirme_utc':'2026-12-01T00:00:00+00:00'},
          {'kimlik':'OSM_node_2','enlem':60,'boylam':35,'erisim':'private',
           'soket':'BILINMIYOR','dc_guc_kw':'','kaynak':'OSM',
           'indirme_utc':'2025-01-01T00:00:00+00:00'}]
    buf=io.StringIO();wr=csv.DictWriter(buf,fieldnames=keys);wr.writeheader();wr.writerows(rows)
    return buf.getvalue()


def test_osm_tag_analizi_dogru_ve_ayri():
    r=istasyon_csv_kalite(_csv(),simdi=datetime(2026,12,18,tzinfo=timezone.utc))
    assert r['kayit']==2 and r['tum_taglar_mevcut']==1
    assert r['eski_snapshot']==1 and r['gecerli_konum']==1
    assert 'musaitlik' in r['uyari']


def test_osm_tekrarlı_id_reddedilir():
    t=_csv().replace('OSM_node_2','OSM_node_1')
    with pytest.raises(ValueError,match='tekrarli'):istasyon_csv_kalite(t)


def _module():
    spec=importlib.util.spec_from_file_location('p27',ROOT/'scripts/p2_7_stres_altinda_soc_rota_arama.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m


def test_rapor_ustune_yazilmaz_ve_manifest(tmp_path,monkeypatch):
    import evroute.pilot_servis as ps
    import evroute.p2_4_entegrasyon as en
    monkeypatch.setattr(ps,'graf_ac',lambda p:graph())
    monkeypatch.setattr(ps,'ana_bilesen_dugumleri',lambda G:set(G))
    monkeypatch.setattr(ps,'ornek_odler',lambda G,ids,n:[('Sentetik',0,3)])
    monkeypatch.setattr(en,'trafik_senaryosu_grafi',lambda G,arac,trafik:G)
    monkeypatch.setattr(en,'arac_olustur',lambda kod,kap:REFERANS_ARAC)
    p=_module()
    f=p.calistir(root=tmp_path,n_od=1,etiket='kontrol',girdi=None)
    assert f.exists()
    with zipfile.ZipFile(f) as z:
        assert set(z.namelist())=={
            'p2_7_robust_yeniden_rota.csv','p2_7_robust_ozet.json','p2_7_manifest.json'}
        d=json.loads(z.read('p2_7_robust_ozet.json'))
        r=list(csv.DictReader(io.StringIO(z.read('p2_7_robust_yeniden_rota.csv').decode())))
        assert d['od_soc_kosulu']==12 and len(r)==36
        for k,v in json.loads(z.read('p2_7_manifest.json'))['sha256'].items():
            assert hashlib.sha256(z.read(k)).hexdigest()==v
    with pytest.raises(FileExistsError):
        p.calistir(root=tmp_path,n_od=1,etiket='kontrol',girdi=None)


def test_kaynak_p26_kontrolu_sahte_csv(tmp_path):
    p=_module();f=tmp_path/'p26.zip'
    data='ilce,guzergah,trafik,baslangic_soc,opt_uygun,stres10_uygun,stres20_uygun\nuskudar,A,serbest,25,True,False,True\n'
    with zipfile.ZipFile(f,'w') as z:z.writestr('p2_6_gercek_graf_soc_stres.csv',data)
    index,sha=p._kaynak_kontrol(f)
    assert len(index)==1 and sha==hashlib.sha256(f.read_bytes()).hexdigest()
    rows=[{'ilce':'uskudar','guzergah':'A','trafik':'serbest','baslangic_soc':25.,
           'sapma_yuzde':float(d),'nominal_uygun':True,'nominal_yol_streste_uygun':b}
         for d,b in [(0,True),(10,False),(20,True)]]
    assert p._karsilastir_p26(rows,index)['eslesen_kosul']==1
    rows[2]['nominal_yol_streste_uygun']=False
    with pytest.raises(ValueError,match='uyusmuyor'):p._karsilastir_p26(rows,index)


def test_arayuz_yeni_ozellikleri_ve_onceki_kavramlar():
    t=(ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf8')
    for snippet in ('pilot v0.5.3','stres_altinda_yeniden_rota',
                    'sarjli_aday_stres_kontrol','p27_rapor',
                    'Stres altında yeniden rota','Denenen şarj hedefi sayısı',
                    'Haritada vurgula'):
        assert snippet in t
