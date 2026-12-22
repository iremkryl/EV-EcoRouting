import math
import networkx as nx
import pytest
from evroute.hizli_rota_motoru import HizliRotaMotoru
from evroute.hizli_dengeli import hizli_dengeli_rota
from evroute.rota_motoru import RotaMotoru
from evroute.yol_algoritmalari import NegatifKenarHatasi
from evroute.enerji_modeli import REFERANS_ARAC,YERCEKIMI
from evroute.p2_4_entegrasyon import senaryo_grafi_od
from test_pilot_servis import graph

def test_csr_uc_optimum():
    g=graph();fast=HizliRotaMotoru(g);old=RotaMotoru(g)
    for a in g:
        for b in g:
            for name in ('en_hizli','en_kisa','en_ekonomik'):
                x=getattr(fast,name)(a,b);y=getattr(old,name)(a,b)
                assert x.maliyet==pytest.approx(y.maliyet,abs=1e-6)
                assert x.yol[0]==a and x.yol[-1]==b
                assert all(g.has_edge(i,j) for i,j in zip(x.yol,x.yol[1:]))
def test_sifir_negatif_ve_yon():
    g=nx.DiGraph()
    g.add_node('a',yukseklik_m=1.);g.add_node('b',yukseklik_m=0.)
    g.add_edge('a','b',sure_s=1.,uzunluk_m=10.,batarya_j=-REFERANS_ARAC.kutle_kg*YERCEKIMI)
    m=HizliRotaMotoru(g)
    assert m.en_ekonomik('a','b').yol==('a','b')
    assert m.en_ekonomik('b','a') is None
    g['a']['b']['batarya_j']-=10.
    with pytest.raises(NegatifKenarHatasi):HizliRotaMotoru(g)

def yollar():
    g=nx.DiGraph()
    for i,n in enumerate('sabct'):
        g.add_node(n,yukseklik_m=0.,enlem=41+i/1000,boylam=29.,x=float(i),y=0.)
    for n,T,E in [('a',10,100),('b',60,20),('c',30,50)]:
        for u,v in [('s',n),(n,'t')]:
            g.add_edge(u,v,sure_s=T/2,batarya_j=E/2,uzunluk_m=100.,dh_m=0.,oklid_m=1.)
    return g
def test_dengeli_orta_aday():
    g=yollar();m=HizliRotaMotoru(g)
    a=hizli_dengeli_rota(g,'s','t',m)
    assert a['durum']=='HIZLI_ADAY' and a['rota']['yol']==('s','c','t')
    assert a['dengeli_tasarruf_wh']>0 and a['dengeli_ek_sure_dk']>0
    assert a['pareto_adet']==3
def test_denge_ortak_optimum():
    g=yollar()
    g['s']['a']['batarya_j']=g['a']['t']['batarya_j']=1.
    a=hizli_dengeli_rota(g,'s','t',HizliRotaMotoru(g))
    assert a['rota']['yol']==('s','a','t') and a['tek_secenek']
def test_soc_hizli_kanit_ve_geri_donus():
    g=graph();m=HizliRotaMotoru(g)
    a=senaryo_grafi_od(g,1,3,REFERANS_ARAC,80.,20.,motor=m)
    b=senaryo_grafi_od(g,1,3,REFERANS_ARAC,80.,20.)
    assert a['soc_opt']['kanit']=='KISITSIZ_ENERJI_OPTIMUMU_SOC_UYGUN'
    assert a['soc_opt']['varis_soc_yuzde']==pytest.approx(b['soc_opt']['varis_soc_yuzde'])
    a=senaryo_grafi_od(g,1,3,REFERANS_ARAC,20.,20.,motor=m)
    b=senaryo_grafi_od(g,1,3,REFERANS_ARAC,20.,20.)
    assert a['soc_opt']['durum']==b['soc_opt']['durum']

def test_soc_sure_hizli_yolda_reverse_yok(monkeypatch):
    import evroute.p2_9_zaman_astar as mod
    g=graph()
    def fail(*a):raise AssertionError('ters Dijkstra gereksiz')
    monkeypatch.setattr(mod,'zaman_hazirligi',fail)
    assert mod.soc_en_hizli_astar(g,1,3,baslangic_soc_yuzde=80.)['durum']=='UYGUN'
