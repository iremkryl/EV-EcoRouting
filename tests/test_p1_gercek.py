import math
import networkx as nx
import pytest

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.p1_gercek import e1_ciftlerini_sec, analize_et, ozetle
from evroute.pareto_rota import (pareto_rotalari, ParetoZamanAsimi,
                                 ParetoKapasiteHatasi)


def ornek_graf():
    g=nx.DiGraph()
    for n,(x,y) in {'s':(0.,0.),'a':(1.,0.),'b':(1.,1.),
                     'c':(1.,-1.),'d':(2.,2.),'t':(3.,0.)}.items():
        g.add_node(n,x=x,y=y,yukseklik_m=0.)
    def ekle(u,v,t,e):
        d=math.hypot(g.nodes[u]['x']-g.nodes[v]['x'],
                     g.nodes[u]['y']-g.nodes[v]['y'])
        g.add_edge(u,v,sure_s=t,batarya_j=e,uzunluk_m=d*100,oklid_m=d)
    for u,v,t,e in [('s','a',2,4),('a','t',3,3),
                    ('s','b',3,3),('b','t',4,2),
                    ('s','c',4,2),('c','t',5,1),
                    ('s','d',5,5),('d','t',5,5)]:
        ekle(u,v,t,e)
    g.graph['arac']=REFERANS_ARAC.ad
    return g


def e1_ornekleri():
    rows=[]
    for i,d in enumerate([100,200,300,400,500,600,700,800]):
        for yon,s,t in [('ileri',f'a{i}',f'b{i}'),('donus',f'b{i}',f'a{i}')]:
            rows.append({'cift_grubu':str(i),'sigma_m':'30','yon':yon,
                         'kus_ucusu_m':str(d),'kaynak':s,'hedef':t})
    return rows


def test_e1_secim_ters_yon_ve_ayni_cift():
    sec=e1_ciftlerini_sec(e1_ornekleri(),2)
    assert len(sec)==4
    assert sec[0]['cift_grubu']==sec[1]['cift_grubu']
    assert sec[2]['cift_grubu']==sec[3]['cift_grubu']
    assert sec[0]['kaynak']==sec[1]['hedef']
    assert sec[0]['hedef']==sec[1]['kaynak']
    assert sec[0]['cift_grubu'] != sec[2]['cift_grubu']


def test_e1_eksik_ters_yon_reddedilir():
    x=e1_ornekleri()
    x.pop(1)
    with pytest.raises(ValueError, match='eksik/tekrarlı'):
        e1_ciftlerini_sec(x,2)


def test_p1_gercek_optimum_uclar_ve_dengeli():
    g=ornek_graf()
    sonuc,rotalar=analize_et(g,{'kaynak':'s','hedef':'t','cift_grubu':'2','yon':'ileri'},
                             max_etiket=1000,zaman_siniri_s=5)
    assert sonuc['durum']=='DOGRULANDI'
    assert sonuc['pareto_adet']==3
    assert sonuc['dengeli_sure_dk']==pytest.approx(7/60)
    assert sonuc['dengeli_enerji_wh']==pytest.approx(5/3600)
    assert sonuc['uretilen_etiket']>=3
    assert len(rotalar)==3
    assert ozetle([sonuc])['tam_kume_kapisi']=='GECTI'


def test_kapasite_esigi_dengeli_yol_donmez():
    sonuc,rotalar=analize_et(ornek_graf(),{'kaynak':'s','hedef':'t'},
                             max_etiket=1,zaman_siniri_s=5)
    assert sonuc['durum']=='ETIKET_SINIRI'
    assert sonuc['pareto_adet'] is None
    assert sonuc['dengeli_sure_dk'] is None
    assert rotalar==[]
    assert ozetle([sonuc])['tam_kume_kapisi']=='GECMEDI'
    assert sonuc['uretilen_etiket']==1


def test_zaman_esigi_kontrollu_hata():
    stat={}
    with pytest.raises(ParetoZamanAsimi):
        pareto_rotalari(ornek_graf(),'s','t',potansiyel={n:0 for n in ornek_graf()},
                       zaman_siniri_s=1e-12, istatistik=stat)
    assert stat['uretilen_etiket']==1


def test_zaman_siniri_ve_istatistik_parametre_kontrolu():
    g=ornek_graf()
    for val in (0,-1,float('nan'),float('inf')):
        with pytest.raises(ValueError):
            pareto_rotalari(g,'s','t',potansiyel={n:0 for n in g},zaman_siniri_s=val)


def test_normal_sure_butcesinde_istatistik_var():
    g=ornek_graf()
    stat={}
    r=pareto_rotalari(g,'s','t',potansiyel={n:0 for n in g},
                      zaman_siniri_s=5, istatistik=stat)
    assert len(r)==3
    assert stat['uretilen_etiket']>0
    assert stat['genisleyen_etiket']>0
    assert stat['kuyruk_tepe']>=1


def test_kapasite_istisnasinda_istatistik_var():
    g=ornek_graf()
    stat={}
    with pytest.raises(ParetoKapasiteHatasi):
        pareto_rotalari(g,'s','t',potansiyel={n:0 for n in g},
                       en_fazla_etiket=1,istatistik=stat)
    assert stat['uretilen_etiket']==1
