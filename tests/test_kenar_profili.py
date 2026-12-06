"""P0.4 fizik ve gerçek geometri okuma testleri."""
import math
import tempfile
from pathlib import Path

import networkx as nx
import numpy as np
import pytest
from pyproj import Transformer

from evroute.dem_ornekleme import DemDizisi
from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.graf_hazirlama import utm_ekle
from evroute.kenar_profili import (GeometriSayaci, _koordinatlar,
                                   ham_geometri_indeksi, profil_enerjisi,
                                   profile_ornekle, profili_ekle,
                                   uzunluk_raporu)


def grafik():
    G=nx.DiGraph()
    for i,(x,y,h) in enumerate([(29.0,41.0,0.0),(29.002,41.0,0.0),
                                 (29.003,41.0,0.0)]):
        G.add_node(i,boylam=x,enlem=y,yukseklik_m=h)
    G.add_edge(0,1,uzunluk_m=169.0,dh_m=0.0,egim=0.0,highway='residential',maxspeed=None,
               tunnel=False,bridge=False)
    G.add_edge(1,2,uzunluk_m=84.0,dh_m=0.0,egim=0.0,highway='residential',maxspeed=None,
               tunnel=False,bridge=False)
    G=utm_ekle(G)
    enerji_ozniteliklerini_ekle(G)
    return G


def dem_tepe():
    # 30m ortada yükselen, kenarlarda sıfır olan yapay yükseklik profili
    w,s,e,n=28.998,40.998,29.006,41.002
    step=0.000025
    W=int((e-w)/step)+3
    H=int((n-s)/step)+3
    x=w+(np.arange(W)+0.5)*step
    z=25*np.exp(-((x-29.001)/0.0004)**2)
    data=np.broadcast_to(z[None,:],(H,W)).copy()
    return DemDizisi(z=data,x0=w,y0=n,dx=step,dy=-step)


def test_dogru_geometri_eslestirme_ve_yon():
    G=grafik()
    idx={('0','1'):[(169.0,'LINESTRING (29.002 41.0, 29.001 41.0003, 29.0 41.0)')]}
    c=GeometriSayaci()
    a=_koordinatlar(0,1,G,idx,c)
    assert a[0]==(29.0,41.0) and a[-1]==(29.002,41.0)
    assert c.gercek_geometri==1


def test_geometri_uzunluk_karsilastirmasi():
    G=grafik()
    c=GeometriSayaci()
    a=_koordinatlar(0,1,G,{('0','1'):[(250.0,'LINESTRING (29 41,29.002 41)')]},c)
    assert len(a)==2 and c.en_yakin_farkli_uzunluk==1


def test_profil_enerjisi_ve_potansiyel_teoremi():
    G=grafik()
    dem=dem_tepe()
    idx={('0','1'):[(169.0,'LINESTRING (29.0 41.0, 29.002 41.0)')],
         ('1','2'):[(84.0,None)]}
    info=profili_ekle(G,idx,dem,aralik_m=15)
    assert G[0][1]['profil_n_parca']>1
    assert abs(G[0][1]['profil_batarya_j']-G[0][1]['batarya_j'])>1
    assert info['indirgeyici_ihlal_sayisi']==0
    assert info['min_toplam_indirgenmis_j']>=-1e-6
    assert info['geometri_sayaci']['gercek_geometri']==1
    assert info['geometri_sayaci']['duz_cizgi_fallback']==1


def test_tek_parca_enerjisi_esit():
    G=grafik()
    en=G[0][1]['batarya_j']
    p,_=profil_enerjisi([169.0],[0.0],G[0][1]['hiz_kmh'])
    assert p==pytest.approx(en)


def test_uzunluk_raporu_km_paylari():
    x=uzunluk_raporu(grafik())
    assert x['n_kenar']==2
    assert x['esikler']['100']['n_kenar']==1
    assert x['esikler']['100']['toplam_km_payi']==pytest.approx(169/253)


def test_geometri_graphml_import(tmp_path):
    G=nx.MultiDiGraph()
    G.add_node('1',x=29.0,y=41.0)
    G.add_node('2',x=29.001,y=41.0)
    G.add_edge('1','2',length=84.0,geometry='LINESTRING (29 41, 29.001 41)')
    path=tmp_path/'osm.graphml'
    nx.write_graphml(G,path)
    idx=ham_geometri_indeksi(path)
    assert len(idx[('1','2')])==1


def test_gecersiz_aralik_hata():
    G=grafik()
    a=Transformer.from_crs('EPSG:4326','EPSG:32635',always_xy=True)
    b=Transformer.from_crs('EPSG:32635','EPSG:4326',always_xy=True)
    with pytest.raises(ValueError):
        profile_ornekle(G,0,1,[(29.0,41.0),(29.002,41.0)],dem_tepe(),a,b,-1)
