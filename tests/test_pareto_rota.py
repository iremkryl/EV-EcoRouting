import math
import networkx as nx
import pytest
from evroute.pareto_rota import (pareto_rotalari, dengeli_rota_sec,
                                 ParetoKapasiteHatasi)


def g_ekle(g,u,v,t,e):
    g.add_edge(u,v,sure_s=t,batarya_j=e)


def test_uc_pareto_ve_dengeli():
    g=nx.DiGraph()
    for u,v,t,e in [('s','a',2,4),('a','t',3,3),
                    ('s','b',3,3),('b','t',4,2),
                    ('s','c',4,2),('c','t',5,1),
                    ('s','d',5,5),('d','t',5,5)]:g_ekle(g,u,v,t,e)
    res=pareto_rotalari(g,'s','t',potansiyel={n:0 for n in g})
    assert [(r.sure_s,r.enerji_j) for r in res]==[(5,7),(7,5),(9,3)]
    assert dengeli_rota_sec(res).yol==('s','b','t')


def test_negatif_ham_enerji_potansiyelle_korunur():
    g=nx.DiGraph()
    g_ekle(g,'s','a',4,105)
    g_ekle(g,'a','t',4,-95)
    g_ekle(g,'s','t',4,20)
    res=pareto_rotalari(g,'s','t',potansiyel={'s':0,'a':100,'t':0})
    assert {(r.sure_s,r.enerji_j) for r in res}=={(4,20),(8,10)}


def test_negatif_indirgenmis_kenar_reddedilir():
    g=nx.DiGraph()
    g_ekle(g,'s','t',1,-1)
    with pytest.raises(ValueError,match='Negatif indirgenmiş'):
        pareto_rotalari(g,'s','t',potansiyel={'s':0,'t':0})


def test_yeniden_agirliklandirma_butun_yollarda_enerjiye_geri_doner():
    g=nx.DiGraph()
    g_ekle(g,'s','a',2,20)
    g_ekle(g,'a','t',2,-6)
    g_ekle(g,'s','t',1,30)
    pi={'s':1,'a':16,'t':5}
    r=pareto_rotalari(g,'s','t',potansiyel=pi)
    assert {(p.sure_s,p.enerji_j) for p in r}=={(1,30),(4,14)}


def test_etiket_butcesi_kesinlikten_odun_vermeden_hata():
    g=nx.DiGraph()
    g_ekle(g,'s','a',1,1);g_ekle(g,'a','t',1,1)
    with pytest.raises(ParetoKapasiteHatasi):
        pareto_rotalari(g,'s','t',potansiyel={n:0 for n in g},en_fazla_etiket=1)


def test_ayni_yol_kopyalanmaz_ve_ulasim_yoksa_bos():
    g=nx.DiGraph()
    g_ekle(g,'s','a',1,1);g_ekle(g,'s','b',1,1)
    g_ekle(g,'a','t',1,1);g_ekle(g,'b','t',1,1)
    g.add_node('k')
    r=pareto_rotalari(g,'s','t',potansiyel={n:0 for n in g})
    assert len(r)==1 and (r[0].sure_s,r[0].enerji_j)==(2,2)
    assert pareto_rotalari(g,'s','k',potansiyel={n:0 for n in g})==[]
    assert dengeli_rota_sec([]) is None
