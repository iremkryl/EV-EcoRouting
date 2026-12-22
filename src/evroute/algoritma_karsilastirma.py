"""TOPLAMSAL enerji: bağımsız BF, yeniden ağırlıklandırılmış Dijkstra/A*/çift yönlü A*.

Çift yönlü A*: iki tutarlı Öklid sezgiselinden dengelenmiş potansiyel,
aynı dönüştürülmüş kenar maliyeti üzerinde ileri/geri arama.
SoC, kapasite/doyum ve şarj kısıtları bu karşılaştırmanın dışında.
"""
from __future__ import annotations

import heapq
from collections import deque
import networkx as nx
import itertools
import math
from time import perf_counter

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.yol_algoritmalari import (YolSonucu, bellman_ford, dijkstra, astar,
    yukseklik_potansiyeli, indirgenmis_agirlik, NegatifKenarHatasi, NegatifCevrimHatasi)


def cift_yonlu_astar(G, s, t, w, h_ileri, h_geri):
    """Yönlü graf, sonlu ve negatif olmayan ağırlık, dengelenebilir tutarlı sezgisel.

    w: callable(u,v,d). İleri/geri aramalar aynı indirgenmiş ağırlığı kullanır.
    Duruş: iki kuyruğun minimum etiketi toplamı en iyi tam yol üst sınırına
    ulaşır. İlk buluşmada durulmaz. Ziyaret sayısı iki yön toplamıdır.
    """
    if s not in G or t not in G:
        raise ValueError('Düğüm bulunamadı')
    if s == t:
        return YolSonucu(0., (s,), 1, 0)
    p = {v: (h_ileri(v)-h_geri(v))/2. for v in G}
    # c' = c + p(v) - p(u). Tutarlılık iki yönü de negatif olmayan yapar.
    def cost(u,v,d):
        x=float(w(u,v,d))+p[v]-p[u]
        if not math.isfinite(x) or x < -1e-7:
            raise NegatifKenarHatasi(f'Dengesiz sezgisel/ağırlık: {u}->{v}: {x}')
        return max(0.,x)
    # Tüm kenarlar denetlenir; erken duruşun gizleyeceği negatif kenar olmasın.
    for u,v,d in G.edges(data=True):
        cost(u,v,d)
    count=itertools.count()
    dist=[{s:0.},{t:0.}]
    parent=[{},{}]
    settled=[set(),set()]
    heaps=[[(0.,next(count),s)],[(0.,next(count),t)]]
    mu=math.inf; meet=None; relax=0
    def clean(i):
        q=heaps[i]
        while q and (q[0][2] in settled[i] or q[0][0]!=dist[i].get(q[0][2])):
            heapq.heappop(q)
        return q[0][0] if q else math.inf
    def update(v):
        nonlocal mu,meet
        if v in dist[0] and v in dist[1]:
            c=dist[0][v]+dist[1][v]
            if c<mu:
                mu,meet=c,v
    while True:
        a,b=clean(0),clean(1)
        if not math.isfinite(a) or not math.isfinite(b) or a+b>=mu:
            break
        i=0 if a<=b else 1
        du,_,u=heapq.heappop(heaps[i])
        settled[i].add(u); update(u)
        adj=G.succ[u] if i==0 else G.pred[u]
        for v,d in adj.items():
            if v in settled[i]:
                continue
            edge=cost(u,v,d) if i==0 else cost(v,u,d)
            nd=du+edge
            if nd<dist[i].get(v,math.inf):
                dist[i][v]=nd
                parent[i][v]=u
                heapq.heappush(heaps[i],(nd,next(count),v))
                relax+=1
                update(v)
    if meet is None:
        return None
    left=[meet]
    while left[-1]!=s:
        left.append(parent[0][left[-1]])
    right=[meet]
    while right[-1]!=t:
        right.append(parent[1][right[-1]])
    path=tuple(left[::-1]+right[1:])
    value=sum(float(w(u,v,G[u][v])) for u,v in zip(path,path[1:]))
    if not math.isclose(value,mu+p[s]-p[t],rel_tol=1e-9,abs_tol=1e-5):
        raise AssertionError('Çift yönlü aramanın yol/maliyet tutarsızlığı')
    return YolSonucu(value,path,len(settled[0])+len(settled[1]),relax)


def bellman_ford_kuyruk(G,s,t):
    """Ham negatif maliyetlerle kuyruklu Bellman-Ford (NetworkX SPFA).
    Tüm erişilen mesafeler hesaplanır; her hedef için yol listesi üretilmez.
    Eşit maliyetli sıfır çevrimlerinde predecessor BFS tek basit yol kurar.
    """
    try:
        pred, dist=nx.bellman_ford_predecessor_and_distance(G,s,weight='batarya_j')
    except nx.NetworkXUnbounded as exc:
        raise NegatifCevrimHatasi('Erişilebilir negatif çevrim var') from exc
    if t not in dist:
        return None
    q=deque([t]); ileri={}; gorulen={t}
    while q and s not in gorulen:
        v=q.popleft()
        for u in pred.get(v,()):
            if u not in gorulen:
                gorulen.add(u); ileri[u]=v; q.append(u)
    if s not in gorulen:
        raise AssertionError('Bellman-Ford öncüllerinden yol kurulamadı')
    yol=[s]
    while yol[-1]!=t: yol.append(ileri[yol[-1]])
    return YolSonucu(dist[t],tuple(yol),len(dist),0)


def enerji_algoritmalarini_karsilastir(G,s,t,*,kutle_kg=REFERANS_ARAC.kutle_kg,
                                      ekrandaki_yol=None, bellman_ford_dahil=True):
    """Her algoritmayı ayrı çalıştır; gerçek kenar toplamını bağımsız doğrula."""
    if s not in G or t not in G:
        raise ValueError('Düğüm bulunamadı')
    start=perf_counter()
    pi=yukseklik_potansiyeli(G,kutle_kg)
    raw=indirgenmis_agirlik('batarya_j',pi)
    weights={}
    ratios=[]
    for u,v,d in G.edges(data=True):
        val=float(raw(u,v,d))
        if not math.isfinite(val) or val < -1e-7:
            raise NegatifKenarHatasi(f'Potansiyel negatif kenarı gideremedi: {u}->{v}')
        weights[u,v]=max(0.,val)
        a,b=G.nodes[u],G.nodes[v]
        distance=math.hypot(float(a['x'])-float(b['x']),float(a['y'])-float(b['y']))
        if not math.isfinite(distance):
            raise ValueError('Sonlu koordinat gerekli')
        if distance>0:
            ratios.append(weights[u,v]/distance)
    lam=min(ratios,default=0.)
    # Küçük bir sayısal güven payı; gerçek koordinatlardan tutarlılık.
    lam=max(0.,lam*(1.-1e-12))
    def w(u,v,d): return weights[u,v]
    def heuristic(goal):
        a=G.nodes[goal]
        return lambda v: lam*math.hypot(float(G.nodes[v]['x'])-float(a['x']),
                                      float(G.nodes[v]['y'])-float(a['y']))
    ht,hs=heuristic(t),heuristic(s)
    setup=(perf_counter()-start)*1000
    methods=(
        ('Bellman-Ford',lambda:bellman_ford_kuyruk(G,s,t),False),
        ('Dijkstra',lambda:dijkstra(G,s,t,w),True),
        ('A*',lambda:astar(G,s,t,w,ht),True),
        ('Çift yönlü A*',lambda:cift_yonlu_astar(G,s,t,w,ht,hs),True))
    if not bellman_ford_dahil:
        methods=methods[1:]
    rows=[]; costs=[]
    for name,fn,reduced in methods:
        start=perf_counter(); result=fn(); ms=(perf_counter()-start)*1000
        if result is None:
            costs.append(None)
            rows.append({'algoritma':name,'enerji_wh':None,'sure_ms':ms,'dugum':None,
                         'dugum_turu':'Erişilen' if name=='Bellman-Ford' else 'Genişletilen',
                         'yol':None})
            continue
        path=result.yol
        if not path or path[0]!=s or path[-1]!=t or not all(G.has_edge(u,v) for u,v in zip(path,path[1:])):
            raise AssertionError(f'{name}: geçersiz yönlü yol')
        energy=sum(float(G[u][v]['batarya_j']) for u,v in zip(path,path[1:]))
        reported=result.maliyet+(pi[t]-pi[s] if reduced else 0.)
        if not math.isclose(energy,reported,rel_tol=1e-9,abs_tol=1e-5):
            raise AssertionError(f'{name}: maliyet ile gerçek yol toplamı farklı')
        costs.append(energy)
        rows.append({'algoritma':name,'enerji_wh':energy/3600,'sure_ms':ms,
                     'dugum':result.ziyaret_edilen,
                     'dugum_turu':('Erişilen' if name=='Bellman-Ford' else
                                   'İki yön toplamı' if name=='Çift yönlü A*' else 'Genişletilen'),
                     'yol':path})
    ref=costs[0]
    equal=all((x is None and ref is None) or (x is not None and ref is not None
                    and math.isclose(ref,x,rel_tol=1e-9,abs_tol=1e-5)) for x in costs)
    screen_equal=None
    if ekrandaki_yol is not None:
        path=tuple(ekrandaki_yol)
        if not path or path[0]!=s or path[-1]!=t or not all(G.has_edge(u,v) for u,v in zip(path,path[1:])):
            raise ValueError('Ekrandaki yol geçersiz')
        screen=sum(float(G[u][v]['batarya_j']) for u,v in zip(path,path[1:]))
        screen_equal=ref is not None and math.isclose(screen,ref,rel_tol=1e-9,abs_tol=1e-5)
    return {'satirlar':rows,'esit':equal,'ekrandaki_esit':screen_equal,'hazirlik_ms':setup,
            'bellman_ford_dahil':bellman_ford_dahil,'sezgisel_katsayi':lam,'durum':'ROTA_YOK' if ref is None and equal else
            ('DOGRULANDI' if bellman_ford_dahil else 'UC_ALGORITMA_ESIT') if equal and screen_equal is not False else 'UYUSMAZLIK'}
