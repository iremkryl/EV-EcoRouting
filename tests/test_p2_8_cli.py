from __future__ import annotations
import csv,hashlib,importlib.util,io,json,sys,zipfile
from pathlib import Path
import networkx as nx
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def mod():
    spec=importlib.util.spec_from_file_location('p28cli',ROOT/'scripts/p2_8_soc_kisitli_en_hizli_rota_deneyi.py')
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def graph():
    g=nx.DiGraph()
    for n in range(4):g.add_node(n,yukseklik_m=0.,x=float(n),y=float(n))
    for u,v,wh,seconds in ((0,1,250,12),(1,3,250,12),(0,2,200,24),(2,3,200,24)):
        g.add_edge(u,v,batarya_j=wh*3600.,sure_s=seconds,uzunluk_m=100.)
    return g


def patch(monkeypatch):
    import evroute.pilot_servis as ps
    import evroute.p2_4_entegrasyon as en
    from evroute.enerji_modeli import REFERANS_ARAC
    monkeypatch.setattr(ps,'graf_ac',lambda p:graph())
    monkeypatch.setattr(ps,'ana_bilesen_dugumleri',lambda G:set(G))
    monkeypatch.setattr(ps,'ornek_odler',lambda G,ids,n:[('Sentetik',0,3)])
    monkeypatch.setattr(en,'trafik_senaryosu_grafi',lambda G,arac,trafik:G)
    monkeypatch.setattr(en,'arac_olustur',lambda kod,cap:REFERANS_ARAC)


def test_rapor_ve_manifest(tmp_path,monkeypatch):
    patch(monkeypatch)
    cli=mod()
    out=cli.calistir(root=tmp_path,n_od=1,etiket='duman1',girdi=None)
    assert out.exists()
    with zipfile.ZipFile(out) as z:
        assert set(z.namelist())=={'p2_8_manifest.json','p2_8_zaman_soc_ozet.json',
                                  'p2_8_zaman_soc_karsilastirma.csv'}
        o=json.loads(z.read('p2_8_zaman_soc_ozet.json'))
        rows=list(csv.DictReader(io.StringIO(z.read('p2_8_zaman_soc_karsilastirma.csv').decode('utf8'))))
        assert o['kayit']==36 and len(rows)==36 and o['temel_kosul']==12
        assert o['limit_asildi']==0
        assert all(float(x['kazanilan_dakika'])>=0 for x in rows)
        assert all(x['hizli_durum']=='UYGUN' for x in rows)
        for n,sha in json.loads(z.read('p2_8_manifest.json'))['sha256'].items():
            assert hashlib.sha256(z.read(n)).hexdigest()==sha
    with pytest.raises(FileExistsError):cli.calistir(root=tmp_path,n_od=1,etiket='duman1',girdi=None)


def test_daha_dusuk_limit_eksik_olarak_gosterilir(tmp_path,monkeypatch):
    patch(monkeypatch)
    out=mod().calistir(root=tmp_path,n_od=1,etiket='limit',girdi=None,max_labels=2)
    with zipfile.ZipFile(out) as z:
        summary=json.loads(z.read('p2_8_zaman_soc_ozet.json'))
    assert summary['limit_asildi']>0
    assert summary['zaman_kazanci_var']==0


def test_p27_rapor_sha_ve_veri_esleme(tmp_path):
    cli=mod();f=tmp_path/'p27.zip'
    sample=('ilce,guzergah,trafik,baslangic_soc,sapma_yuzde,yeniden_opt_uygun\n'
            'uskudar,Sentetik,serbest,25,0,True\n')
    sha=hashlib.sha256(sample.encode()).hexdigest()
    with zipfile.ZipFile(f,'w') as z:
        z.writestr('p2_7_robust_yeniden_rota.csv',sample)
        z.writestr('p2_7_manifest.json',json.dumps({'sha256':{'p2_7_robust_yeniden_rota.csv':sha}}))
    old,h=cli._p27_kaynak(f)
    assert len(old)==1 and h==hashlib.sha256(f.read_bytes()).hexdigest()
    rows=[{'ilce':'uskudar','guzergah':'Sentetik','trafik':'serbest','baslangic_soc':25,
           'sapma_yuzde':0,'enerji_durum':'UYGUN'}]
    assert cli._kaynak_dogrula(rows,old)['dogrulanan_kayit']==1
    rows[0]['enerji_durum']='ROTA_YOK'
    with pytest.raises(ValueError,match='uyumsuz'):cli._kaynak_dogrula(rows,old)
    with zipfile.ZipFile(f,'w') as z:
        z.writestr('p2_7_robust_yeniden_rota.csv',sample+'extra')
        z.writestr('p2_7_manifest.json',json.dumps({'sha256':{'p2_7_robust_yeniden_rota.csv':sha}}))
    with pytest.raises(ValueError,match='bütünlük'):cli._p27_kaynak(f)


def test_gercek_kaynak_rapor_sema_ve_butunluk():
    p=ROOT/'reports'/'p2_7_toplu_robust1_n6.zip'
    if not p.exists():pytest.skip('Kullanıcı raporu test ortamında bulunmuyor')
    old,sha=mod()._p27_kaynak(p)
    assert len(old)==216 and len(sha)==64
