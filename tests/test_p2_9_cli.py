from __future__ import annotations
import csv
import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def cli():
    spec=importlib.util.spec_from_file_location('p29',ROOT/'scripts/p2_9_astar_soc_zaman_karsilastirmasi.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def graph():
    G=nx.DiGraph()
    for i in range(4):G.add_node(i,yukseklik_m=0.,x=float(i),y=float(i))
    for u,v,e,t in ((0,1,250,12),(1,3,250,12),(0,2,200,24),(2,3,200,24)):
        G.add_edge(u,v,batarya_j=e*3600,sure_s=t,uzunluk_m=100.)
    return G


def mock(monkeypatch):
    import evroute.pilot_servis as ps
    import evroute.p2_4_entegrasyon as en
    from evroute.enerji_modeli import REFERANS_ARAC
    monkeypatch.setattr(ps,'graf_ac',lambda p:graph())
    monkeypatch.setattr(ps,'ana_bilesen_dugumleri',lambda G:set(G))
    monkeypatch.setattr(ps,'ornek_odler',lambda G,ids,n:[('Duman',0,3)])
    monkeypatch.setattr(en,'arac_olustur',lambda kod,cap:REFERANS_ARAC)
    monkeypatch.setattr(en,'trafik_senaryosu_grafi',lambda G,arac,trafik:G)


def test_rapor_uretimi_ve_ikinci_calisma_engeli(tmp_path,monkeypatch):
    mock(monkeypatch)
    c=cli();out=c.calistir(root=tmp_path,girdi=None,n_od=1,etiket='test')
    with zipfile.ZipFile(out) as z:
        assert set(z.namelist())=={'p2_9_astar_karsilastirma.csv','p2_9_astar_ozet.json','p2_9_manifest.json'}
        summary=json.loads(z.read('p2_9_astar_ozet.json'))
        assert summary['kayit']==36 and summary['limit_asildi']==0
        rows=list(csv.DictReader(io.StringIO(z.read('p2_9_astar_karsilastirma.csv').decode('utf8'))))
        assert len(rows)==36 and all(x['hizli_durum']=='UYGUN' for x in rows)
        for n,h in json.loads(z.read('p2_9_manifest.json'))['sha256'].items():
            assert hashlib.sha256(z.read(n)).hexdigest()==h
    with pytest.raises(FileExistsError):c.calistir(root=tmp_path,girdi=None,n_od=1,etiket='test')


def test_rapor_sha_sahteciliği_engellenir(tmp_path):
    c=cli();f=tmp_path/'old.zip'
    data='ilce,guzergah,trafik,baslangic_soc,sapma_yuzde,enerji_durum,hizli_durum,hizli_dk\nuskudar,Duman,serbest,25,0,UYGUN,UYGUN,0.4\n'
    with zipfile.ZipFile(f,'w') as z:
        z.writestr('p2_8_zaman_soc_karsilastirma.csv',data)
        z.writestr('p2_8_manifest.json',json.dumps({'sha256':{
            'p2_8_zaman_soc_karsilastirma.csv':hashlib.sha256(data.encode()).hexdigest()}}))
    old,sha=c.onceki_oku(f)
    assert len(old)==1 and len(sha)==64
    r={'ilce':'uskudar','guzergah':'Duman','trafik':'serbest',
       'baslangic_soc':25,'sapma_yuzde':0,'enerji_durum':'UYGUN',
       'hizli_durum':'UYGUN','hizli_dk':0.4}
    assert c.karsilastir([r],old)['eslesen_kosul']==1
    r['hizli_dk']=0.5
    with pytest.raises(ValueError,match='süre uyuşmuyor'):
        c.karsilastir([r],old)
    with zipfile.ZipFile(f,'w') as z:
        z.writestr('p2_8_zaman_soc_karsilastirma.csv',data+'wrong')
        z.writestr('p2_8_manifest.json',json.dumps({'sha256':{
            'p2_8_zaman_soc_karsilastirma.csv':hashlib.sha256(data.encode()).hexdigest()}}))
    with pytest.raises(ValueError,match='SHA256'):
        c.onceki_oku(f)


def test_gercek_eski_raporu_acilirsa_kayit_sayisi_216():
    c=cli();f=ROOT/'reports'/'p2_8_toplu_hiz1_n6.zip'
    if not f.exists():pytest.skip('P2.8 gerçek raporu test ortamında bulunmuyor')
    rows,_=c.onceki_oku(f)
    assert len(rows)==216


def test_p28_p29_sentetik_iki_zip_capraz_butunluk(tmp_path,monkeypatch):
    mock(monkeypatch)
    spec=importlib.util.spec_from_file_location('p28src',ROOT/'scripts/p2_8_soc_kisitli_en_hizli_rota_deneyi.py')
    oldmod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oldmod)
    oldzip=oldmod.calistir(root=tmp_path,n_od=1,girdi=None,etiket='karsilastirma')
    newzip=cli().calistir(root=tmp_path,n_od=1,girdi=oldzip,etiket='astar')
    with zipfile.ZipFile(newzip) as z:
        data=json.loads(z.read('p2_9_astar_ozet.json'))
    assert data['p28_kontrol']['eslesen_kosul']==36
    assert data['p28_kontrol']['onceki_limit']==0
    assert data['hizli_uygun']==36
