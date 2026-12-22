import math
import random
import sys
from pathlib import Path
from types import SimpleNamespace
import networkx as nx
import pytest

from evroute.algoritma_karsilastirma import enerji_algoritmalarini_karsilastir,cift_yonlu_astar
from evroute.enerji_modeli import REFERANS_ARAC,YERCEKIMI
from evroute.p2_4_entegrasyon import osm_indir
from evroute.yol_algoritmalari import NegatifKenarHatasi
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from p3_2_algoritma_ve_sarj_kabul import sarj_kontrol

def graph(seed=0):
    rnd=random.Random(seed)
    G=nx.DiGraph()
    for i in range(12):
        G.add_node(i,x=rnd.uniform(0,100),y=rnd.uniform(0,100),yukseklik_m=rnd.uniform(-5,5))
    pi={i:d['yukseklik_m']*REFERANS_ARAC.kutle_kg*YERCEKIMI for i,d in G.nodes(data=True)}
    for i in G:
        for j in G:
            if i!=j and rnd.random()<.25:
                G.add_edge(i,j,batarya_j=rnd.randint(0,5000)+pi[j]-pi[i])
    return G

@pytest.mark.parametrize('seed',range(12))
def test_dort_algoritma_yonlu_negatif_kenar(seed):
    G=graph(seed)
    for s,t in ((0,11),(11,0),(2,5),(4,4)):
        r=enerji_algoritmalarini_karsilastir(G,s,t)
        try:
            expected=nx.bellman_ford_path_length(G,s,t,weight='batarya_j')
        except nx.NetworkXNoPath:
            assert r['durum']=='ROTA_YOK'
        else:
            assert r['durum']=='DOGRULANDI'
            assert all(math.isclose(a['enerji_wh']*3600,expected,abs_tol=1e-5) for a in r['satirlar'])

def test_ilk_bulusma_optimum_degil():
    G=nx.DiGraph()
    G.add_weighted_edges_from([('s','a',1),('a','t',100),('s','b',50),('b','t',1),('s','t',80)])
    f=cift_yonlu_astar(G,'s','t',lambda u,v,d:d['weight'],lambda v:0,lambda v:0)
    assert f.maliyet==51 and f.yol==('s','b','t')
    assert cift_yonlu_astar(G,'t','s',lambda u,v,d:d['weight'],lambda v:0,lambda v:0) is None

def test_ekrandaki_yanlis_rota_yakalanir():
    G=nx.DiGraph()
    for i in range(3):
        G.add_node(i,x=i,y=0,yukseklik_m=0)
    G.add_edge(0,1,batarya_j=1)
    G.add_edge(1,2,batarya_j=1)
    G.add_edge(0,2,batarya_j=9)
    assert enerji_algoritmalarini_karsilastir(G,0,2,ekrandaki_yol=(0,2))['durum']=='UYUSMAZLIK'
    assert enerji_algoritmalarini_karsilastir(G,0,2,ekrandaki_yol=(0,1,2))['durum']=='DOGRULANDI'
    G[0][2]['batarya_j']=-1
    with pytest.raises(NegatifKenarHatasi):
        enerji_algoritmalarini_karsilastir(G,0,2)

@pytest.mark.parametrize('ad,yer',[('uskudar','Üsküdar'),('kadikoy','Kadıköy'),('besiktas','Beşiktaş'),('kartal','Kartal')])
def test_osm_dort_ilce_indirme_izinli(monkeypatch,tmp_path,ad,yer):
    import evroute.p2_4_entegrasyon as mod
    calls=[]
    monkeypatch.setitem(sys.modules,'osmnx',SimpleNamespace(features_from_place=lambda place,tags:calls.append((place,tags))))
    monkeypatch.setattr(mod,'osm_kayitlarini_csvye',lambda x:[])
    path=tmp_path/f'{ad}.csv'
    assert osm_indir(ad,path)==0 and path.exists()
    assert calls==[(f'{yer}, İstanbul, Türkiye',{'amenity':'charging_station'})]
    with pytest.raises(FileExistsError):
        osm_indir(ad,path)
    assert len(calls)==1

def test_sarj_verisi_yoksa_uydurma(tmp_path):
    assert sarj_kontrol(graph(),'kartal',root=tmp_path)['durum']=='LISTE_YOK'
