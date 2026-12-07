import networkx as nx
import pytest
from evroute.graf_hazirlama import utm_ekle, egim_ekle
from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.pilot_servis import (DugumIndeksi,ana_bilesen_dugumleri,ornek_odler,
                                  rota_hesapla, geometri_yolu,oracle_dogrula)

def graph():
    G=nx.DiGraph()
    for n,(lon,lat,h) in enumerate([(29.,41.,20.),(29.001,41.,21.),(29.002,41.,20.),
                                    (29.001,41.001,25.)],1):
        G.add_node(n,boylam=lon,enlem=lat,yukseklik_m=h)
    for u,v in [(1,2),(2,3),(1,4),(4,3),(3,1),(2,1),(3,4),(4,1)]:
        G.add_edge(u,v,uzunluk_m=140. if 4 in (u,v) else 95.,highway='residential',
                   maxspeed=None,tunnel=False,bridge=False)
    utm_ekle(G);egim_ekle(G);enerji_ozniteliklerini_ekle(G)
    return G

def test_scc_and_examples():
    G=graph(); scc=ana_bilesen_dugumleri(G)
    assert len(scc)==4 and len(ornek_odler(G,scc))>0

def test_kdtree():
    G=graph(); di=DugumIndeksi.olustur(G)
    nearest,d=di.en_yakin_latlon(41.,29.)
    assert nearest==1 and d<1
    with pytest.raises(ValueError):di.en_yakin_latlon(100,30)

def test_routes_and_oracle():
    G=graph();r=rota_hesapla(G,1,3)
    assert set(r['rotalar'])=={'hizli','kisa','eko'}
    assert r['rotalar']['eko']['mesafe_m']>0
    assert r['tasarruf']['tasarruf_j']>=-1e-5
    assert oracle_dogrula(G,1,3,r['rotalar']['eko']['yol'])['esit']

def test_shape_geometry_profiles():
    G=graph();r=rota_hesapla(G,1,3)
    eco=r['rotalar']['eko'];coords=geometri_yolu(G,eco['yol'])
    assert len(coords)==len(eco['yol'])
    assert len(eco['mesafe_km'])==len(eco['yukseklik_m'])==len(eco['kumulatif_wh'])

def test_same_node_fails():
    with pytest.raises(ValueError):rota_hesapla(graph(),1,1)
