"""Şehir ölçeğinde yönlü, seyrek CSR üzerinde derlenmiş Dijkstra.
Ham enerji yerine doğrulanmış potansiyel ağırlıkları; aynı uç çiftinde
optimum yol değişmez. Araştırma amaçlı Python A* ayrı tutulur.
"""
from __future__ import annotations
import math
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.yol_algoritmalari import YolSonucu, yukseklik_potansiyeli, NegatifKenarHatasi

class HizliRotaMotoru:
    def __init__(self,G,arac=REFERANS_ARAC):
        if not G.is_directed() or G.is_multigraph(): raise ValueError('DiGraph gerekli')
        self.G=G; self.arac=arac
        self.nodes=tuple(G);self.ids={n:i for i,n in enumerate(self.nodes)}
        pi=yukseklik_potansiyeli(G,arac.kutle_kg)
        self.pi=np.array([pi[n] for n in self.nodes])
        m=G.number_of_edges()
        rows=np.empty(m,dtype=np.int32);cols=np.empty(m,dtype=np.int32)
        time=np.empty(m);length=np.empty(m);energy=np.empty(m)
        for i,(u,v,a) in enumerate(G.edges(data=True)):
            rows[i]=self.ids[u];cols[i]=self.ids[v]
            time[i]=a['sure_s'];length[i]=a['uzunluk_m']
            energy[i]=float(a['batarya_j'])+pi[u]-pi[v]
        if not all(np.isfinite(a).all() for a in (time,length,energy,self.pi)):
            raise ValueError('Sonlu kenar ağırlıkları gerekli')
        if np.any(energy < -1e-7):raise NegatifKenarHatasi('Negatif indirgenmiş enerji')
        if np.any(time<=0) or np.any(length<=0):raise ValueError('Pozitif süre ve uzunluk gerekli')
        shape=(len(self.nodes),)*2
        self.time=csr_matrix((time,(rows,cols)),shape=shape)
        self.length=csr_matrix((length,(rows,cols)),shape=shape)
        self.energy=csr_matrix((np.maximum(energy,0.),(rows,cols)),shape=shape)
        # CSR sırası ortak; açık sıfır kenarları silme (geçerli enerji sıfır olabilir).
        assert np.array_equal(self.time.indices,self.energy.indices)
        assert np.array_equal(self.time.indptr,self.energy.indptr)

    def _solve(self,matrix,s,t,raw=None):
        si,ti=self.ids[s],self.ids[t]
        dist,pred=dijkstra(matrix,directed=True,indices=si,return_predecessors=True)
        if not np.isfinite(dist[ti]):return None
        p=[ti]
        while p[-1]!=si:
            v=int(pred[p[-1]])
            if v<0 or len(p)>len(self.nodes):raise AssertionError('CSR yol zinciri geçersiz')
            p.append(v)
        path=tuple(self.nodes[i] for i in reversed(p))
        cost=float(dist[ti]) if raw is None else sum(float(self.G[u][v][raw]) for u,v in zip(path,path[1:]))
        if raw=='batarya_j' and not math.isclose(cost,float(dist[ti])+self.pi[ti]-self.pi[si],rel_tol=1e-9,abs_tol=1e-5):
            raise AssertionError('CSR enerji maliyeti uyuşmuyor')
        return YolSonucu(cost,path,int(np.isfinite(dist).sum()),0)

    def en_hizli(self,s,t):return self._solve(self.time,s,t,'sure_s')
    def en_kisa(self,s,t):return self._solve(self.length,s,t,'uzunluk_m')
    def en_ekonomik(self,s,t):return self._solve(self.energy,s,t,'batarya_j')
    def agirlikli(self,s,t,alpha,dt,de):
        if not 0<alpha<1 or dt<=0 or de<=0:raise ValueError('Geçersiz denge katsayısı')
        data=alpha*self.time.data/dt+(1-alpha)*self.energy.data/de
        mat=csr_matrix((data,self.time.indices,self.time.indptr),shape=self.time.shape)
        return self._solve(mat,s,t)
