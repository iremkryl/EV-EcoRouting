from __future__ import annotations
import networkx as nx
import pytest
from evroute.e1_oncul import (ortak_guclu_bilesen, ortak_topoloji_kontrolu,
                             od_ornekle, duz_dunya_kontrolu, duz_kenar_j)


def g_sahte():
    g=nx.DiGraph()
    for n,x,y,z in ((1,0,0,5),(2,1000,0,6),(3,2000,0,4),(4,3000,1000,7)):
        g.add_node(n,x=x,y=y,yukseklik_m=z)
    for u,v in ((1,2),(2,1),(2,3),(3,2),(3,4),(4,3),(1,4),(4,1)):
        L=1600. if abs(u-v)>1 else 1000.
        g.add_edge(u,v,uzunluk_m=L,hiz_kmh=30.,sure_s=L/(30/3.6),batarya_j=L*300,dh_m=0,oklid_m=L)
    return g


def test_ortak_scc_ve_topoloji():
    g=g_sahte();h=g.copy()
    ortak_topoloji_kontrolu({0:g,30:h})
    assert ortak_guclu_bilesen({0:g,30:h})==set(g.nodes)
    h.remove_edge(1,2)
    with pytest.raises(ValueError,match='topolojisi farklı'):
        ortak_topoloji_kontrolu({0:g,30:h})


def test_hiz_farki_yasak():
    g=g_sahte();h=g.copy();h[1][2]['hiz_kmh']=32.
    with pytest.raises(ValueError,match='hiz_kmh'):
        ortak_topoloji_kontrolu({0:g,30:h})


def test_od_deterministik():
    g=g_sahte();n=set(g.nodes)
    assert od_ornekle(g,n,3,17,min_m=100)==od_ornekle(g,n,3,17,min_m=100)
    for name,u,v in od_ornekle(g,n,3,17,min_m=100):
        assert u!=v


def test_od_kosullari():
    g=g_sahte()
    with pytest.raises(ValueError):od_ornekle(g,set(g),0,3)
    with pytest.raises(ValueError):od_ornekle(g,{1},1,3)


def test_flat_savings_nonnegative_and_graph_not_changed():
    g=g_sahte()
    before=[(u,v,d.copy()) for u,v,d in g.edges(data=True)]
    res=duz_dunya_kontrolu(g,1,4,(1,2,3,4))
    assert res['duz_tasarruf_wh']>=-1e-7
    assert res['duz_eko_j']<=res['duz_hizli_j']+1e-6
    assert before==[(u,v,d.copy()) for u,v,d in g.edges(data=True)]


def test_duz_agirlik():
    assert duz_kenar_j({'uzunluk_m':100,'hiz_kmh':30})>0
    with pytest.raises(ValueError):duz_kenar_j({'uzunluk_m':0,'hiz_kmh':30})


def test_dem_degisen_dh_sure_farki_kabul():
    """Regression: sigma=30 DEM farklılığında süre değişimi geçerli olabilir."""
    import math
    g = g_sahte()
    h = g.copy()
    L = h[1][2]["uzunluk_m"]
    h[1][2]["dh_m"] = 100.0
    h[1][2]["sure_s"] = math.hypot(L, 100.0) / (h[1][2]["hiz_kmh"] / 3.6)
    assert h[1][2]["sure_s"] != g[1][2]["sure_s"]
    ortak_topoloji_kontrolu({0: g, 30: h})
    assert ortak_guclu_bilesen({0: g, 30: h}) == set(g)


def test_sure_fiziksel_baglami_bozuksa_reddet():
    g = g_sahte()
    h = g.copy()
    h[1][2]["sure_s"] += 1.0
    with pytest.raises(ValueError, match="sure_s fizik modeliyle tutarsız"):
        ortak_topoloji_kontrolu({0: g, 30: h})


def test_sure_yukseklik_eksikse_reddet():
    g = g_sahte()
    h = g.copy()
    del h[1][2]["dh_m"]
    with pytest.raises(ValueError, match="eksik kenar özelliği dh_m"):
        ortak_topoloji_kontrolu({0: g, 30: h})
