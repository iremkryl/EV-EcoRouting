import csv
import io
import json
import zipfile
from pathlib import Path
import sys
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from p4_1_nihai_kabul import (rota_karsilastir, rota_satirlari, dosya_yaz, soc_satirlari,
    algoritma_satirlari, run)
from evroute.hizli_rota_motoru import HizliRotaMotoru
from evroute.rota_motoru import RotaMotoru
from evroute.hizli_dengeli import hizli_dengeli_rota
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.kavsak_modeli import dur_kalk_senaryosu_grafi
from test_pilot_servis import graph

def test_rapor_dort_rota_ve_uc_amac():
    G=graph();m=HizliRotaMotoru(G)
    rows,checks,perf,base=rota_karsilastir(G,'test',1,3,m,RotaMotoru(G))
    assert len(rows)==4 and len(checks)==3 and all(x['esit'] for x in checks)
    assert perf['csr_uc_rota_ms']>=0 and perf['dengeli_ek_ms']>=0
    assert next(x for x in rows if x['rota']=='denge')['optimalite']=='ADAY_KUMESI'
    d=hizli_dengeli_rota(G,1,3,m,temel=base['rotalar'])
    base['rotalar']['eko']['enerji_wh']+=1
    with pytest.raises(AssertionError):rota_satirlari(G,'test',1,3,base,d)

def test_soc_ve_dort_algoritma():
    G=graph();H=dur_kalk_senaryosu_grafi(G,REFERANS_ARAC,'orta')
    rows,elapsed,_=soc_satirlari(H,'test',1,3,REFERANS_ARAC,'orta',50.,HizliRotaMotoru(H))
    assert elapsed>=0 and len(rows)==2
    assert all(r['durum']=='UYGUN' and 20<=r['min_soc']<=100 for r in rows)
    rows,ok=algoritma_satirlari(G,1,3,'test','sentetik')
    assert ok and len(rows)==4 and all(r['esit'] for r in rows)

def test_zip_verisi_ve_uzerine_yazma(tmp_path):
    path=tmp_path/'rapor.zip'
    dosya_yaz(path,{'sonuc':'EKSIK_VEYA_HATA'},{'rotalar':[{'enerji_wh':1.0,'ad':'Üsküdar'}]})
    before=path.read_bytes()
    with zipfile.ZipFile(path) as z:
        assert json.loads(z.read('ozet.json'))['sonuc']=='EKSIK_VEYA_HATA'
        row=next(csv.DictReader(io.StringIO(z.read('rotalar.csv').decode('utf-8-sig'))))
        assert row['ad']=='Üsküdar' and row['enerji_wh']=='1.0'
    with pytest.raises(FileExistsError):dosya_yaz(path,{}, {})
    assert path.read_bytes()==before

def test_eksik_veri_basari_degil(tmp_path,monkeypatch):
    import p4_1_nihai_kabul as mod
    for name in ('arac_kaynak_denetimi','sentetik_kontrol','sentetik_sarj_kabul'):
        monkeypatch.setattr(mod,name,lambda:None)
    r,path=run(root=tmp_path)
    assert r['sonuc']=='EKSIK_VEYA_HATA' and path.exists()
    assert any(x['durum']=='HATA' for x in r['kontroller'])

def test_tam_akis_kucuk_yapay_graf(tmp_path,monkeypatch):
    import pickle
    import p4_1_nihai_kabul as mod
    from evroute.p2_4_entegrasyon import csv_metni
    G=graph();G.graph['kapsam']='istanbul'
    p=tmp_path/'data'/'processed';p.mkdir(parents=True)
    for name in ('istanbul','kadikoy'):
        (p/f'{name}_enerji_dem30.pkl').write_bytes(pickle.dumps(G))
    p=tmp_path/'data'/'charging';p.mkdir()
    a=G.nodes[2]
    (p/'istanbul_osm_sarj.csv').write_text(csv_metni([dict(kimlik='OSM_node_1',
        enlem=a['enlem'],boylam=a['boylam'],erisim='yes',soket='CCS2',dc_guc_kw='75',
        kaynak='OPENSTREETMAP_DOGRULANMAMIS',osm_link='https://www.openstreetmap.org/node/1',
        indirme_utc='2026-12-23T00:00:00+00:00')]),encoding='utf-8-sig')
    monkeypatch.setattr(mod,'sehir_ornekleri',lambda idx:[(f'yapay {i}',1,3) for i in range(6)])
    monkeypatch.setattr(mod,'konum_cifti',lambda *a:(1,3,0.,0.))
    r,path=run(root=tmp_path)
    assert r['sonuc']=='BASARILI',r['kontroller']
    assert r['tablo_satir_sayilari']['rotalar']==28
    assert r['tablo_satir_sayilari']['optimum_karsilastirma']==21
    assert r['tablo_satir_sayilari']['algoritmalar']==4
    assert r['tablo_satir_sayilari']['soc']==13
    assert path.exists()
