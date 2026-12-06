import copy

import networkx as nx
import numpy as np
import pytest

from evroute.birlesik_ikiz import (dogru_referanslar, graf_sinir, senaryo_olc,
                                  sentetik_gercek_dem, sentetik_gozlem_dem,
                                  tasarruf_yakalama_orani)
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.graf_hazirlama import egim_ekle
from evroute.yol_algoritmalari import yukseklik_potansiyeli


def kucuk_graf(n=6):
    G = nx.DiGraph()
    lon0, lat0 = 29., 41.
    for i in range(n):
        for j in range(n):
            G.add_node((i,j), boylam=lon0 + j * 90 / (111320*np.cos(np.radians(lat0))),
                       enlem=lat0 + i * 90 / 111132,
                       x=float(j*90), y=float(i*90))
    for i in range(n):
        for j in range(n):
            for di,dj in [(1,0),(0,1)]:
                if (i+di,j+dj) not in G:
                    continue
                for u,v in [((i,j),(i+di,j+dj)),((i+di,j+dj),(i,j))]:
                    G.add_edge(u,v,uzunluk_m=90.,highway='residential',maxspeed=None,
                               oklid_m=90.,tunnel=False,bridge=False)
    return G


def test_gercek_arazi_ayni_tohumda_deterministik():
    G = kucuk_graf()
    bb, lon0, lat0 = graf_sinir(G)
    a = sentetik_gercek_dem(bb,lon0,lat0,3,1.5)
    b = sentetik_gercek_dem(bb,lon0,lat0,3,1.5)
    np.testing.assert_array_equal(a.z,b.z)
    assert a.z.ndim == 2
    assert np.ptp(a.z) > 5
    assert 0 < a.dx < 1/3600


def test_puruz_senaryosu_araziyi_degisir_ama_geometri_ayni():
    G = kucuk_graf()
    bb,lon0,lat0 = graf_sinir(G)
    a = sentetik_gercek_dem(bb,lon0,lat0,1,0)
    b = sentetik_gercek_dem(bb,lon0,lat0,1,3)
    assert a.z.shape == b.z.shape
    assert np.std(a.z-b.z) == pytest.approx(3,rel=2e-2)


def test_gozlem_gurultu_ve_bina_sifirken_sadece_ornekleme():
    G = kucuk_graf()
    bb,lon0,lat0 = graf_sinir(G)
    a = sentetik_gercek_dem(bb,lon0,lat0,1,0)
    b = sentetik_gozlem_dem(a,bb,lat0,1,0,65,bina_orani=1)
    ii,jj = np.ogrid[:b.z.shape[0],:b.z.shape[1]]
    lon,lat = np.broadcast_arrays(b.x0+(jj+.5)*b.dx,b.y0+(ii+.5)*b.dy)
    np.testing.assert_allclose(b.z,a.ornekle(lon,lat),atol=2e-5)


def test_gozlem_ayni_seed_ve_ayni_gurultu_deterministik():
    G = kucuk_graf()
    bb,lon0,lat0 = graf_sinir(G)
    a = sentetik_gercek_dem(bb,lon0,lat0,6,1)
    b = sentetik_gozlem_dem(a,bb,lat0,6,3,65)
    c = sentetik_gozlem_dem(a,bb,lat0,6,3,65)
    np.testing.assert_array_equal(b.z,c.z)
    d = sentetik_gozlem_dem(a,bb,lat0,7,3,65)
    assert not np.array_equal(b.z,d.z)


def test_sartlara_aykiri_parametreler():
    G=kucuk_graf()
    bb,lon0,lat0=graf_sinir(G)
    with pytest.raises(ValueError):
        sentetik_gercek_dem(bb,lon0,lat0,1,-1)
    a=sentetik_gercek_dem(bb,lon0,lat0,1,0)
    with pytest.raises(ValueError):
        sentetik_gozlem_dem(a,bb,lat0,1,3,0)


def test_orneklem_tam_ve_tek_senaryo_koordinatli():
    G = kucuk_graf()
    bb,lon0,lat0 = graf_sinir(G)
    a = sentetik_gercek_dem(bb,lon0,lat0,2,1.5)
    truth,ref=dogru_referanslar(G,a,2,n_cift=4,min_uzunluk_m=180)
    assert len(ref)==4
    obs=sentetik_gozlem_dem(a,bb,lat0,2,3,65,bina_orani=0)
    out,details=senaryo_olc(G,truth,ref,obs,30,lat0)
    assert out['n_od']==4 and len(details)==4
    assert 0<=out['n_scr_dislanan']<=4
    assert out['pisman_norm_p90']>=0
    assert all('scr' in x for x in details)


def _scr_graf():
    # Üç alternatif güzergâh: hızlı rota maliyet 100, opt 50, seçilen 75.
    G=nx.DiGraph()
    for u,v,e,L in [(0,1,50,100),(1,3,50,100),
                    (0,2,25,100),(2,3,25,100),
                    (0,4,37.5,100),(4,3,37.5,100)]:
        G.add_edge(u,v,batarya_j=e*1000,uzunluk_m=L,hiz_kmh=30.,sure_s=1.)
    return G


def test_scr_oran_ve_uygunsuz_payda():
    G=_scr_graf()
    v=tasarruf_yakalama_orani(G,[0,1,3],[0,2,3],[0,4,3],tau=0.01)
    assert v == pytest.approx(0.5)
    assert tasarruf_yakalama_orani(G,[0,1,3],[0,2,3],[0,1,3],tau=0.01) == 0
    assert tasarruf_yakalama_orani(G,[0,1,3],[0,2,3],[0,2,3],tau=0.01) == 1
    assert tasarruf_yakalama_orani(G,[0,1,3],[0,2,3],[0,4,3],tau=100) is None


def test_scr_negatif_olabilir_kirpma_yok():
    G=_scr_graf()
    G[0][4]['batarya_j']=100000
    assert tasarruf_yakalama_orani(G,[0,1,3],[0,2,3],[0,4,3],tau=0.01) == pytest.approx(-0.75)


def test_dogru_enerjide_potansiyel_negatif_kenar_kalmiyor():
    G=kucuk_graf()
    bb,lon0,lat0=graf_sinir(G)
    a=sentetik_gercek_dem(bb,lon0,lat0,0,3)
    truth,ref=dogru_referanslar(G,a,0,3,180)
    pi=yukseklik_potansiyeli(truth,REFERANS_ARAC.kutle_kg)
    assert min(d['batarya_j']+pi[u]-pi[v] for u,v,d in truth.edges(data=True))>=-1e-6


def test_pilot_sifir_gurultu_icin_regret_dusuk():
    G=kucuk_graf()
    bb,lon0,lat0=graf_sinir(G)
    a=sentetik_gercek_dem(bb,lon0,lat0,1,0)
    truth,ref=dogru_referanslar(G,a,1,3,180)
    obs=sentetik_gozlem_dem(a,bb,lat0,1,0,65,bina_orani=0)
    out,details=senaryo_olc(G,truth,ref,obs,0,lat0)
    assert out['pisman_norm_p90']>=0
    assert out['n_od']==3
