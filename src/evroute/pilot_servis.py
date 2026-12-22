"""EV-EcoRouting v0: gerçek ön-hesaplı ağlarda doğrulanabilir üç rota.

Enerji: TOPLAMSAL. Tüm Wh/kWh model tahminidir, gerçek araç tüketimi değildir.
Sadece uç-nokta enerji grafı; profil P0.5 sonucuna göre sonraki sürümde entegre edilir.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import math
import pickle

import networkx as nx
import numpy as np
from scipy.spatial import cKDTree

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.kenar_profili import GeometriSayaci, _koordinatlar, ham_geometri_indeksi
from evroute.rota_motoru import RotaMotoru, rota_ozeti
from evroute.rota_olcutleri import tasarruf_olcutleri
from evroute.yol_algoritmalari import bellman_ford

SIGMALAR=(0,30,45)
ADLAR={"hizli":"En hızlı", "kisa":"En kısa", "eko":"En ekonomik", "denge":"Dengeli"}


def graf_ac(yol: str | Path) -> nx.DiGraph:
    path=Path(yol)
    if not path.is_file():
        raise FileNotFoundError(f"Enerji grafı bulunamadı: {path}. Önce gercek_enerji_grafi_olustur.py çalıştır.")
    with path.open('rb') as f:
        G=pickle.load(f)
    if not isinstance(G,nx.DiGraph) or G.is_multigraph():
        raise ValueError('DiGraph bekleniyor')
    if not G.number_of_nodes() or not G.number_of_edges():
        raise ValueError('Boş graf')
    for n,d in G.nodes(data=True):
        for k in ('x','y','boylam','enlem','yukseklik_m'):
            if k not in d: raise ValueError(f'Düğüm özelliği eksik: {k}, {n}')
    for u,v,d in G.edges(data=True):
        for k in ('uzunluk_m','sure_s','batarya_j','dh_m','hiz_kmh'):
            if k not in d: raise ValueError(f'Kenar özelliği eksik: {k}, {u}->{v}')
    return G


def ana_bilesen_dugumleri(G: nx.DiGraph)->set:
    """Tek bir bölgede her çiftin rota bulunabilmesi için SCC."""
    if not G.number_of_nodes():
        raise ValueError('Boş graf')
    return set(max(nx.strongly_connected_components(G), key=len))


@lru_cache(maxsize=1)
def _utm_transformer():
    from pyproj import Transformer
    return Transformer.from_crs('EPSG:4326','EPSG:32635',always_xy=True)


@dataclass
class DugumIndeksi:
    nodes: tuple
    xy: np.ndarray
    tree: cKDTree

    @classmethod
    def olustur(cls,G,izinli_dugumler=None):
        ids=tuple(n for n in G.nodes if izinli_dugumler is None or n in izinli_dugumler)
        if not ids: raise ValueError('İzinli düğüm bulunamadı')
        xy=np.array([(float(G.nodes[n]['x']),float(G.nodes[n]['y'])) for n in ids])
        return cls(ids,xy,cKDTree(xy))

    def en_yakin_utm(self,x,y):
        dist,i=self.tree.query((float(x),float(y)))
        return self.nodes[int(i)], float(dist)

    def en_yakin_latlon(self,lat,lon):
        if not (math.isfinite(lat) and math.isfinite(lon) and 40<lat<42 and 27.5<lon<31):
            raise ValueError('Geçerli İstanbul koordinatları girilmeli')
        x,y=_utm_transformer().transform(lon,lat)
        return self.en_yakin_utm(x,y)


def ornek_odler(G, ids, n=6):
    """Gerçek graf düğümlerinden, bağlantısı garanti edilmiş deterministik örnek çiftler.

    Coğrafi yer adı iddiası taşımaz: yalnızca coğrafi koordinat dağılımına dayalıdır.
    """
    nodes=tuple(ids)
    if len(nodes)<2: return []
    vals=lambda field: sorted(nodes,key=lambda j:G.nodes[j][field])
    xs,ys,zs=vals('x'),vals('y'),vals('yukseklik_m')
    q=lambda a,t: a[min(len(a)-1,round(t*(len(a)-1)))]
    raw=[('Batı → Doğu',q(xs,.12),q(xs,.88)),
         ('Doğu → Batı',q(xs,.88),q(xs,.12)),
         ('Güney → Kuzey',q(ys,.12),q(ys,.88)),
         ('Kuzey → Güney',q(ys,.88),q(ys,.12)),
         ('Alçak → Yüksek',q(zs,.12),q(zs,.88)),
         ('Yüksek → Alçak',q(zs,.88),q(zs,.12))]
    return [(label,u,v) for label,u,v in raw if u!=v][:n]


def geometri_yolu(G, yol, indeks=None):
    """Folium için [[enlem, boylam],...] yönlü polyline.

    idx verilmezse düz doğru; orijinal OSM index'i varsa WKT geometri kullanılır.
    """
    if not yol: return []
    coords=[]
    sayac=GeometriSayaci()
    for u,v in zip(yol[:-1],yol[1:]):
        segment=(_koordinatlar(u,v,G,indeks,sayac) if indeks is not None else
                 [(G.nodes[u]['boylam'],G.nodes[u]['enlem']),
                  (G.nodes[v]['boylam'],G.nodes[v]['enlem'])])
        ll=[[float(lat),float(lon)] for lon,lat in segment]
        coords.extend(ll if not coords else ll[1:])
    return coords or [[float(G.nodes[yol[0]]['enlem']),float(G.nodes[yol[0]]['boylam'])]]


def yol_profilleri(G,yol):
    dist=[0.0]; elev=[float(G.nodes[yol[0]]['yukseklik_m'])]
    cumul=[0.0]
    asc=desc=0.0
    max_grade=0.0
    for u,v in zip(yol[:-1],yol[1:]):
        d=G[u][v]
        L=float(d['uzunluk_m']); dh=float(d['dh_m']); E=float(d['batarya_j'])
        dist.append(dist[-1]+L / 1000.)
        elev.append(float(G.nodes[v]['yukseklik_m']))
        cumul.append(cumul[-1]+E/3600.)
        asc+=max(0.,dh);desc+=max(0.,-dh)
        if L>0:max_grade=max(max_grade,abs(dh/L)*100)
    return {'mesafe_km':dist,'yukseklik_m':elev,'kumulatif_wh':cumul,
            'cikis_m':asc,'inis_m':desc,'max_mutlak_egim_yuzde':max_grade}


def rota_hesapla(G,s,t,idx=None,*,motor=None):
    if s==t: raise ValueError('Başlangıç ve hedef farklı olmalı')
    if s not in G or t not in G: raise ValueError('Düğüm ağda bulunmuyor')
    if motor is None:
        motor=RotaMotoru(G)
    elif motor.G is not G:
        raise ValueError('Rota motoru başka grafa ait')
    raw={'hizli':motor.en_hizli(s,t),'kisa':motor.en_kisa(s,t),'eko':motor.en_ekonomik(s,t)}
    if any(v is None for v in raw.values()):
        raise ValueError('Seçilen düğümler arasında yönlü yol yok')
    results={}
    for name,result in raw.items():
        path=result.yol
        data=rota_ozeti(G,path)
        prof=yol_profilleri(G,path)
        results[name]={**data,**prof,'yol':path,'geometri':geometri_yolu(G,path,idx),
                       'enerji_wh':data['batarya_j']/3600.,
                       'enerji_kwh':data['batarya_j']/3600000.,
                       'ziyaret_edilen':result.ziyaret_edilen}
    savings=tasarruf_olcutleri(G,raw['hizli'].yol,raw['eko'].yol,REFERANS_ARAC)
    return {'rotalar':results,'tasarruf':savings,
            'baslangic':s,'hedef':t,'optimizasyon':'TOPLAMSAL'}


def oracle_dogrula(G,s,t,enerji_rota_yolu):
    """Yalnızca kullanıcı isteğiyle çalıştırılır; büyük graf maliyetli olabilir."""
    from evroute.rota_motoru import yol_maliyeti
    b=bellman_ford(G,s,t,'batarya_j')
    if b is None:raise ValueError('Bellman-Ford hedefe erişemedi')
    path_cost=yol_maliyeti(G,enerji_rota_yolu,'batarya_j')
    return {'bellman_ford_j':b.maliyet,'astar_j':path_cost,
            'esit':math.isclose(b.maliyet,path_cost,rel_tol=1e-9,abs_tol=1e-5),
            'bf_ziyaret':b.ziyaret_edilen}
