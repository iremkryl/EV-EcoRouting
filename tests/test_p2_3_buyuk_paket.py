import math
from pathlib import Path
import sys
import json

import networkx as nx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))

from evroute.p2_3_kapasite_senaryolari import (
    kapasite_kayitlari,soc_kapasite_taramasi,ozetle)
from evroute.p2_3_sarj_prototip import SarjIstasyonu,sarj_dakikasi,tek_durak_sarj_planla


def test_kapasite_senaryolari_gercek_diye_etiketlenmiyor():
    data=kapasite_kayitlari()
    assert len(data)==6
    assert all('SENARYO' in x[2] or 'varsayımı' in x[2] for x in data)
    assert max(x[1] for x in data if x[0]=='togg')<=88.5

@pytest.mark.parametrize('kw,percent',[(50,5),(100,2.5)])
def test_sarj_suresi(kw,percent):
    assert sarj_dakikasi(50,20,20+percent,kw,1.)==pytest.approx(60*50*(percent/100)/kw)

@pytest.mark.parametrize('bad',[-1,0,float('nan')])
def test_sarj_gucu_gecersiz(bad):
    with pytest.raises(ValueError):SarjIstasyonu('x','a',bad)

@pytest.mark.parametrize('bad',[-1,0,1.1,float('nan')])
def test_sarj_verimi_gecersiz(bad):
    with pytest.raises(ValueError):SarjIstasyonu('x','a',50,bad)


def _sarj_graph():
    G=nx.DiGraph()
    for i in range(3):G.add_node(i,yukseklik_m=0.)
    G.add_edge(0,1,batarya_j=350*3600,sure_s=60)
    G.add_edge(1,2,batarya_j=350*3600,sure_s=60)
    return G


def test_sarj_senaryosu_dogrulama():
    G=_sarj_graph()
    result=tek_durak_sarj_planla(G,0,2,istasyonlar=[SarjIstasyonu('fake',1,50)],
      kapasite_kwh=50,baslangic_soc=21,rezerv_soc=20,kutle_kg=1800,
      hedef_soclar=(21,22,25,30))
    assert result['durum']=='ADAY_PLAN'
    x=result['secim']
    assert x['sarj_dakika']>=0 and x['hedefe_varis_soc']>=20
    assert x['rota1']==(0,1) and x['rota2']==(1,2)
    assert result['aday_sayisi']>=1


def test_sarj_yoksa_guvenli_durum():
    assert tek_durak_sarj_planla(_sarj_graph(),0,2,istasyonlar=[],
      kapasite_kwh=50,baslangic_soc=21,rezerv_soc=20,kutle_kg=1800)['durum']=='ISTASYON_YOK'


def test_ulasilamayan_istasyon():
    G=_sarj_graph();G.add_node(8,yukseklik_m=0.)
    r=tek_durak_sarj_planla(G,0,2,istasyonlar=[SarjIstasyonu('fake',8,50)],
      kapasite_kwh=50,baslangic_soc=21,rezerv_soc=20,kutle_kg=1800)
    assert r['durum']=='SARJLI_ROTA_YOK'


def _road_graph():
    G=nx.DiGraph()
    for i in range(3):G.add_node(i,yukseklik_m=0.,x=i*1000.,y=0.)
    for u,v,length in [(0,1,1000),(1,2,1000),(0,2,2300)]:
        G.add_edge(u,v,uzunluk_m=float(length),oklid_m=float(abs(u-v)*1000),dh_m=0.,highway='residential',maxspeed='30')
    return G


def test_soc_kapasite_senaryosu_entegre():
    G=_road_graph(); before=dict(G[0][1])
    rows=soc_kapasite_taramasi(G,[('Test',0,2)],soclar=(21.2,50.),rezerv=20.)
    assert len(rows)==3*2*1*2
    assert dict(G[0][1])==before # orijinal graf etkilenmez
    assert {r['arac'] for r in rows}=={'referans','togg','tesla'}
    assert all('Üretici kalibrasyonu değil' in r['notlar'] for r in rows)
    assert ozetle(rows)['n_kayit']==12


def test_gecersiz_soc_and_duplicate():
    with pytest.raises(ValueError):soc_kapasite_taramasi(_road_graph(),[('Test',0,2)],(10,),20)
    with pytest.raises(ValueError):soc_kapasite_taramasi(_road_graph(),[('Test',0,2)],(30,30),20)
    with pytest.raises(ValueError):soc_kapasite_taramasi(_road_graph(),[('X',0,2),('Y',0,2)],(30,),20)


def test_toplu_cli_sentetik_iki_ilce(tmp_path,monkeypatch):
    import importlib.util,hashlib,csv,zipfile
    p=Path(__file__).resolve().parents[1]/'scripts'/'p2_3_batarya_kapasite_soc_deneyi.py'
    spec=importlib.util.spec_from_file_location('p23cli_test',p)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    G=_road_graph()
    monkeypatch.setattr(module,'graf_ac',lambda _:G)
    monkeypatch.setattr(module,'ana_bilesen_dugumleri',lambda _:set(G.nodes))
    monkeypatch.setattr(module,'ornek_odler',lambda graph,nodes,n:[('Test',0,2)]*n)
    zip_path=module.calistir(tmp_path,'unit',n_od=1,soclar=(21.2,25.),adlar=('uskudar','kadikoy'))
    assert zip_path.exists()
    with zipfile.ZipFile(zip_path) as z:
        names=set(z.namelist())
        assert len(names)==6
        for city in ('uskudar','kadikoy'):
            pre=f'p2_3_{city}_unit_n1'
            raw=z.read(pre+'_sonuc.csv')
            j=json.loads(z.read(pre+'_ozet.json'))
            assert j['n_kayit']==12
            assert hashlib.sha256(raw).hexdigest()==j['sonuc_sha256']
        demo=json.loads(z.read('p2_3_sarj_sentetik_unit.json'))
        assert demo['tur']=='YALNIZCA_SENTETIK_DEMO'
        assert demo['sonuc']['durum']=='ADAY_PLAN'
    with pytest.raises(FileExistsError):
        module.calistir(tmp_path,'unit',n_od=1,soclar=(21.2,25.),adlar=('uskudar','kadikoy'))
    # Aynı etiketle yarım kalan işlemde SHA256 doğrulanmış CSV/JSON tekrar hesaplanmasın.
    zip_path.unlink()
    (tmp_path/'reports'/'p2_3_iki_ilce_unit_n1_rapor.md').unlink()
    monkeypatch.setattr(module,'graf_ac',lambda _: (_ for _ in ()).throw(AssertionError('Tekrar hesapladı')) )
    assert module.calistir(tmp_path,'unit',n_od=1,soclar=(21.2,25.),adlar=('uskudar','kadikoy')).exists()


def test_istasyon_csv_yukle(tmp_path):
    from evroute.p2_3_sarj_prototip import istasyon_csv_yukle
    path=tmp_path/'istasyonlar.csv'
    path.write_text('kimlik,dugum,guc_kw,kaynak,verim\nI1,1,50,KULLANICI_TESTI,0.90\n',encoding='utf-8')
    s=istasyon_csv_yukle(path,_sarj_graph())
    assert len(s)==1 and s[0].dugum==1 and s[0].dc_guc_kw==50
    path.write_text('kimlik,dugum,guc_kw,kaynak\nI1,999,50,deneme\n',encoding='utf-8')
    with pytest.raises(ValueError):istasyon_csv_yukle(path,_sarj_graph())
