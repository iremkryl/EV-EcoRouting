from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
import copy
import networkx as nx
from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi

spec=spec_from_file_location('p0_4_script',Path(__file__).resolve().parents[1]/'scripts'/'p0_4_kenar_profil_ablasyonu.py')
module=module_from_spec(spec)
spec.loader.exec_module(module)


def test_ablasyon_esit_profilde_degisiklik_yok():
    G=nx.DiGraph()
    for i in range(3):
        G.add_node(i,x=float(i*100),y=0.,yukseklik_m=0.)
    for u,v,L in [(0,1,100),(1,2,100),(0,2,230)]:
        G.add_edge(u,v,uzunluk_m=float(L),dh_m=0.,highway='residential',
                   maxspeed=None,tunnel=False,bridge=False,oklid_m=float(100*abs(u-v)))
    enerji_ozniteliklerini_ekle(G)
    for u,v,d in G.edges(data=True):
        d['profil_batarya_j']=d['batarya_j']
    res=module.ana_ablasyon(G,[(0,2)])
    assert res[0]['enerji_farki_normalize']==0
    assert res[0]['rota_degisti'] is False
    assert module._ozet(res)['tum']['rota_degisimi_pay']==0
