"""P1.2: hedefe yonelik kesin Pareto budamasinin regresyon testleri."""
import math
import random

import networkx as nx
import pytest

from evroute.pareto_rota import (ParetoRota, ParetoKapasiteHatasi,
                                 pareto_rotalari)
from evroute.p1_gercek import analize_et


def _sure_enerji(g, path):
    return (sum(g[a][b]['sure_s'] for a,b in zip(path,path[1:])),
            sum(g[a][b]['batarya_j'] for a,b in zip(path,path[1:])))


def _tohumlar(g, s, t, pi):
    fastest=nx.shortest_path(g,s,t,weight='sure_s')
    economy=nx.shortest_path(g,s,t,weight=lambda u,v,d: d['batarya_j']+pi[u]-pi[v])
    return [ParetoRota(tuple(path),*_sure_enerji(g,path)) for path in (fastest,economy)]


def _brute(g,s,t):
    costs=[]
    for path in nx.all_simple_paths(g,s,t):
        costs.append(_sure_enerji(g,path))
    return sorted({(a,b) for a,b in costs if not any(
        (u<=a and v<=b and (u<a or v<b)) for u,v in costs)})


def test_80_rastgele_grafta_hedef_budamasi_tam_pareto_ile_ayni():
    rand=random.Random(24015)
    for seed in range(80):
        n=rand.randint(4,7)
        g=nx.DiGraph()
        pi={i:rand.randrange(0,50) for i in range(n)}
        g.add_nodes_from(range(n))
        for u in range(n):
            for v in range(n):
                if u != v and (rand.random() < 0.38 or (u,v)==(0,n-1)):
                    ts=rand.randint(1,14)
                    rw=rand.randint(1,18)
                    g.add_edge(u,v,sure_s=ts,batarya_j=rw-pi[u]+pi[v])
        start,end=0,n-1
        seeds=_tohumlar(g,start,end,pi)
        original=pareto_rotalari(g,start,end,potansiyel=pi)
        stats={}
        pruned=pareto_rotalari(g,start,end,potansiyel=pi,
                hedef_budama=True,bilinen_rotalar=seeds,istatistik=stats)
        reference=_brute(g,start,end)
        result=sorted({(r.sure_s,r.enerji_j) for r in pruned})
        assert result==reference, (seed,result,reference)
        assert sorted({(r.sure_s,r.enerji_j) for r in original})==reference
        assert stats['hedef_hazirlik_s']>=0
        assert stats['hedef_budanan']>=0


def test_dominasyon_icin_buyuk_grafta_25_etiket_yeterli():
    g=nx.DiGraph()
    g.add_edge('s','t',sure_s=1,batarya_j=1)
    for k in range(200):
        p=f'b{k}'
        g.add_edge('s',p,sure_s=2,batarya_j=2)
        g.add_edge(p,'t',sure_s=2,batarya_j=2)
    with pytest.raises(ParetoKapasiteHatasi):
        pareto_rotalari(g,'s','t',potansiyel={k:0 for k in g},en_fazla_etiket=25)
    stats={}
    r=pareto_rotalari(g,'s','t',potansiyel={k:0 for k in g},en_fazla_etiket=25,
                     hedef_budama=True,
                     bilinen_rotalar=[ParetoRota(('s','t'),1,1)],istatistik=stats)
    assert [(x.sure_s,x.enerji_j) for x in r]==[(1,1)]
    assert stats['uretilen_etiket']==1
    assert stats['hedef_budanan']>=1


def test_negatif_ham_maliyet_ve_ters_graf_alt_siniri():
    # Potansiyel: s=0 a=100 t=0. Raw e(s,a)=105; e(a,t)=-95, iki kenar toplam 10.
    g=nx.DiGraph()
    g.add_edge('s','a',sure_s=4,batarya_j=105)
    g.add_edge('a','t',sure_s=4,batarya_j=-95)
    g.add_edge('s','t',sure_s=4,batarya_j=20)
    pi={'s':0,'a':100,'t':0}
    seeds=_tohumlar(g,'s','t',pi)
    r=pareto_rotalari(g,'s','t',potansiyel=pi,hedef_budama=True,bilinen_rotalar=seeds)
    assert {(x.sure_s,x.enerji_j) for x in r}=={(4,20),(8,10)}


def test_bilinen_rotalar_gecersizse_reddet():
    g=nx.DiGraph()
    g.add_edge('s','t',sure_s=2,batarya_j=2)
    pi={'s':0,'t':0}
    with pytest.raises(ValueError, match='eşleşmiyor'):
        pareto_rotalari(g,'s','t',potansiyel=pi,hedef_budama=True,
                       bilinen_rotalar=[ParetoRota(('s','t'),2,3)])
    with pytest.raises(ValueError, match='yalnızca'):
        pareto_rotalari(g,'s','t',potansiyel=pi,
                       bilinen_rotalar=[ParetoRota(('s','t'),2,2)])


def test_erisilemez_dallanma_elenecek():
    g=nx.DiGraph()
    g.add_edge('s','t',sure_s=1,batarya_j=1)
    g.add_edge('s','b',sure_s=0.5,batarya_j=0.5)
    g.add_edge('b','c',sure_s=0.5,batarya_j=0.5)
    stat={}
    r=pareto_rotalari(g,'s','t',potansiyel={n:0 for n in g},
                     hedef_budama=True,istatistik=stat)
    assert len(r)==1 and r[0].yol==('s','t')
    assert stat['hedefe_erisilemeyen']>=1


def test_p1_gercek_sonucuyla_uyumlu():
    # p1_gercek sentetik ortamini kullan. Gercek ilce verisi gerektirmez.
    from test_p1_gercek import ornek_graf
    g=ornek_graf()
    out,r=analize_et(g,{'kaynak':'s','hedef':'t'},max_etiket=1000,zaman_siniri_s=5)
    assert out['durum']=='DOGRULANDI'
    assert len(r)==3
    assert out['hedef_hazirlik_s']>=0


def test_kaynak_esit_hedef_tek_sifir_maliyetli_rota():
    g=nx.DiGraph()
    g.add_edge('s','t',sure_s=1,batarya_j=2)
    stat={}
    r=pareto_rotalari(g,'s','s',potansiyel={'s':0,'t':0},
                     hedef_budama=True,istatistik=stat)
    assert [(p.yol,p.sure_s,p.enerji_j) for p in r]==[(('s',),0.0,0.0)]
    assert stat['incumbent_rota_sayisi']==1
