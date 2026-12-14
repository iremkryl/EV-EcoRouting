"""Gercek rota motoruna baglanan kucuk sentetik ag smoke testi."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import networkx as nx
from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi
from evroute.e1_oncul import ortak_guclu_bilesen
from evroute.e1_ana import dengeli_od_ornekle, main_ozet


def test_uc_sigma_gercek_motor_ve_oracle():
    module_path=Path(__file__).resolve().parents[1]/'scripts'/'e1_ana_deney.py'
    spec=importlib.util.spec_from_file_location('e1_ana_deney_mod',module_path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    graflar={}
    for sigma in (0,30,45):
        g=nx.DiGraph()
        g.graph['arac']=REFERANS_ARAC.ad
        for i in range(5):
            for j in range(5):
                g.add_node((i,j),x=i*1000.0,y=j*1000.0,
                    yukseklik_m=i*8+j*4+((i*j)%3 if sigma==0 else 0.0))
        for i in range(5):
            for j in range(5):
                for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
                    u=(i,j);v=(i+di,j+dj)
                    if v not in g:continue
                    dh=g.nodes[v]['yukseklik_m']-g.nodes[u]['yukseklik_m']
                    e=kenar_enerjisi(1000.,dh,40/3.6,REFERANS_ARAC)
                    g.add_edge(u,v,batarya_j=e.batarya_j,uzunluk_m=1000.,
                        hiz_kmh=40.,dh_m=dh,sure_s=e.sure_s,oklid_m=1000.)
        graflar[sigma]=g
    uygun=ortak_guclu_bilesen(graflar)
    od,design=dengeli_od_ornekle(graflar[0],uygun,12,42)
    assert len(od)==12
    rows,oracle=m.rota_hesapla(graflar,'uskudar',od,oracle_adet=2)
    assert len(rows)==36
    assert oracle=={'oracle_test':6,'oracle_uyum':6}
    assert set(r['ilce'] for r in rows)=={'uskudar'}
    ozet=main_ozet(rows,30,bootstrap_n=50)
    assert ozet['n_od']==12
    assert ozet['n_bagimsiz_cift']==6
