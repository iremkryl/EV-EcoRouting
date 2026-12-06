import copy

import networkx as nx
import numpy as np
import pytest

from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.graf_hazirlama import egim_ekle, utm_ekle
from evroute.p0_5_profil import (play_suzgeci, ozel_kenar,
                                profil_model_graflari, karsilastir, kosullu_karar)


def test_play_zero_eps_identity():
    v=np.array([1.,4.,-2.,5.])
    np.testing.assert_array_equal(play_suzgeci(v,0),v)


def test_play_endpoints_and_smoothing():
    h=np.array([12.,12.2,11.9,12.1,14.])
    filtered=play_suzgeci(h,2.0)
    assert filtered[0] == 12.0 and filtered[-1] == 14.0
    assert filtered.shape == h.shape
    assert np.all(np.isfinite(filtered))


def test_play_invalid():
    with pytest.raises(ValueError):
        play_suzgeci([0,1],-1)
    with pytest.raises(ValueError):
        play_suzgeci([1],1)
    with pytest.raises(ValueError):
        play_suzgeci([0,float('nan')],1)


def test_special_exemption_flag():
    assert ozel_kenar({'bridge':'yes'})
    assert ozel_kenar({'tunnel':True})
    assert not ozel_kenar({'tunnel':'no', 'bridge':'false'})


def test_select_simplest_passing_predefined():
    rows=[{'model':m,'medyan_abs_hata_norm':v,'p90_abs_hata_norm':v*2,
           'p90_pisman_norm':v/2} for m,v in [('A',.06),('B',.02),('C',.025)]]
    assert kosullu_karar(rows)=='C'
    assert kosullu_karar([{'model':'A','medyan_abs_hata_norm':.5,
                           'p90_abs_hata_norm':.5,'p90_pisman_norm':.5}])=='ARALIK_RAPORLA'


class TestDEM:
    def ornekle(self, lon, lat):
        lon=np.asarray(lon)
        return 20 + 3*np.sin((lon-29.0)*10000)


def tiny_graph():
    G=nx.DiGraph()
    G.add_node(1,boylam=29.0,enlem=41.0,yukseklik_m=20.)
    G.add_node(2,boylam=29.0007,enlem=41.0,yukseklik_m=21.)
    G.add_node(3,boylam=29.0014,enlem=41.0,yukseklik_m=22.)
    for u,v in ((1,2),(2,3),(1,3)):
        G.add_edge(u,v,uzunluk_m=65. if v-u==1 else 130.,
                   highway='residential',bridge=(u==1 and v==3),tunnel=False,maxspeed=None)
    utm_ekle(G)
    egim_ekle(G)
    enerji_ozniteliklerini_ekle(G)
    return G


def test_profile_models_endpoints_no_special_profile_and_oracle():
    G=tiny_graph()
    T=copy.deepcopy(G)
    idx={(str(u),str(v)):[(d['uzunluk_m'],None)] for u,v,d in G.edges(data=True)}
    profiles,diag=profil_model_graflari(G,T,idx,TestDEM(),TestDEM(),
                                      aralik_m=20, dogru_aralik_m=10,epsilon_m=2.)
    assert diag['n_ozel_kenar']==1
    assert profiles['B'][1][3]['batarya_j']==G[1][3]['batarya_j']
    assert profiles['C'][1][3]['batarya_j']==G[1][3]['batarya_j']
    assert diag['minimum_indirgenmis_j'] >= -1e-5
    rows,detail=karsilastir(profiles,[(1,3)])
    assert len(rows)==3 and len(detail)==3
    assert all(x['p90_pisman_norm'] >= 0 for x in rows)


def test_profiles_detect_invalid_topology():
    G=tiny_graph(); T=copy.deepcopy(G)
    T.remove_edge(1,2)
    with pytest.raises(ValueError):
        profil_model_graflari(G,T,{},TestDEM(),TestDEM())
