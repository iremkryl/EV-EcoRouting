from __future__ import annotations

import itertools
import random
import sys
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.p3_0_soc_pareto import soc_pareto_rotalari,dengeli_soc_sec
from evroute.p2_9_zaman_astar import soc_en_hizli_astar
from evroute.soc_simulasyon import yol_soc_kontrolu


def g():
    G=nx.DiGraph()
    for n in range(4):G.add_node(n,yukseklik_m=0)
    for u,v,e,dt in ((0,1,650,10),(1,3,100,10),(0,2,200,25),(2,3,200,25)):
        G.add_edge(u,v,batarya_j=e*3600.,sure_s=dt)
    return G


def get(G=None,soc=25,**kwargs):
    return soc_pareto_rotalari(G if G is not None else g(),0,3,
           kapasite_kwh=50.,baslangic_soc_yuzde=soc,
           rezerv_soc_yuzde=20.,**kwargs)


def test_iki_uc_ve_denge():
    x=get();assert x['durum']=='TAMAMLANDI' and x['pareto_adet']==2
    assert x['en_hizli']['yol']==(0,1,3)
    assert x['en_ekonomik']['yol']==(0,2,3)
    assert get(zaman_onceligi=1)['secim']['yol']==(0,1,3)
    assert get(zaman_onceligi=0)['secim']['yol']==(0,2,3)


def test_rezerv_hizliyi_eler():
    x=get(soc=21.2)
    assert x['pareto_adet']==1 and x['secim']['yol']==(0,2,3)


def test_rota_yok_ayri_durum():
    x=get(soc=20)
    assert x['durum']=='TAMAMLANDI' and x['pareto_adet']==0 and x['secim'] is None


def test_limitte_kismi_kume_sunmuyor():
    x=get(max_labels=2)
    assert x['durum']=='LIMIT_ASILDI' and x['rotalar'] is None
    assert x['pareto_adet'] is None and x['secim'] is None
    x=get(max_expansions=1)
    assert x['durum']=='LIMIT_ASILDI' and x['rotalar'] is None


def test_doyumda_ham_net_enerji_yeterli_degil():
    G=nx.DiGraph();G.add_nodes_from([0,1,2])
    G.add_edge(0,1,batarya_j=-900*3600,sure_s=2)
    G.add_edge(1,2,batarya_j=650*3600,sure_s=2)
    G.add_edge(0,2,batarya_j=200*3600,sure_s=6)
    r=soc_pareto_rotalari(G,0,2,kapasite_kwh=50,
                          baslangic_soc_yuzde=100,rezerv_soc_yuzde=98)
    assert r['durum']=='TAMAMLANDI' and r['pareto_adet']==2
    assert r['en_hizli']['yol']==(0,1,2)
    assert r['en_ekonomik']['yol']==(0,2)
    assert r['en_hizli']['depolanamayan_rejen_wh']==pytest.approx(900)


def test_tamamen_baskin_yol_elensin():
    H=g();H.add_edge(0,3,batarya_j=100*3600,sure_s=12)
    r=get(H)
    assert r['pareto_adet']==1 and r['en_hizli']['yol']==(0,3)


def test_kaynak_hedef_ayni():
    r=soc_pareto_rotalari(g(),0,0,baslangic_soc_yuzde=30,
        rezerv_soc_yuzde=20)
    assert r['pareto_adet']==1 and r['secim']['yol']==(0,)


def test_yonlu_erisim_yok():
    H=g();H.remove_edge(1,3);H.remove_edge(2,3)
    r=get(H)
    assert r['durum']=='TAMAMLANDI' and r['pareto_adet']==0


def test_graf_degismiyor():
    H=g();before=repr(list(H.edges(data=True)))
    get(H);assert before==repr(list(H.edges(data=True)))


def test_input_validation():
    with pytest.raises(ValueError):get(zaman_onceligi=-1)
    with pytest.raises(ValueError):dengeli_soc_sec([],zaman_onceligi=2)
    with pytest.raises(ValueError):get(max_labels=1)


def oracle(G,s,t,*,soc=50,capacity=5,reserve=20):
    candidates=[]
    for path in nx.all_simple_paths(G,s,t):
        result=yol_soc_kontrolu(G,path,kullanilabilir_kapasite_kwh=capacity,
            baslangic_soc_yuzde=soc,rezerv_soc_yuzde=reserve)
        if result.durum!='UYGUN':continue
        dt=sum(G[a][b]['sure_s'] for a,b in zip(path,path[1:]))/60
        candidates.append((tuple(path),dt,result.varis_soc_yuzde))
    front=[]
    for x in candidates:
        dominated=any((y[1]<=x[1]+1e-9 and y[2]>=x[2]-1e-9 and
            (y[1]<x[1]-1e-9 or y[2]>x[2]+1e-9)) for y in candidates if y!=x)
        if not dominated:front.append(x)
    return front


@pytest.mark.parametrize('seed',range(60))
def test_rastgele_dag_oracle(seed):
    rng=random.Random(seed);G=nx.DiGraph()
    G.add_nodes_from(range(7))
    for u in range(6):
        for v in range(u+1,7):
            if v==u+1 or rng.random()<.39:
                G.add_edge(u,v,batarya_j=rng.randint(-300,1200)*3600.,
                           sure_s=rng.randint(3,70))
    expected=oracle(G,0,6)
    res=soc_pareto_rotalari(G,0,6,kapasite_kwh=5,
        baslangic_soc_yuzde=50,rezerv_soc_yuzde=20,max_labels=100000)
    assert res['durum']=='TAMAMLANDI',seed
    got=res['rotalar']
    # Eşit son noktalar farklı yollardan gelebilir; çözüm uzayında farklı yol
    # temsilcisi çıkması mümkündür. Ölçüt noktalarını karşılaştırıyoruz.
    assert sorted({(round(p['sure_dk'],9),round(p['varis_soc_yuzde'],9)) for p in got})== \
           sorted({(round(x[1],9),round(x[2],9)) for x in expected}),seed
    for r in got:
        chk=yol_soc_kontrolu(G,r['yol'],kullanilabilir_kapasite_kwh=5,
            baslangic_soc_yuzde=50,rezerv_soc_yuzde=20)
        assert chk.durum=='UYGUN'
    fast=soc_en_hizli_astar(G,0,6,kapasite_kwh=5,
        baslangic_soc_yuzde=50,rezerv_soc_yuzde=20)
    if got:assert res['en_hizli']['sure_dk']==pytest.approx(fast['sure_dk'])
    else:assert fast['durum']=='ROTA_YOK'
