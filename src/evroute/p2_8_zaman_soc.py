"""P2.8 — Şarjsız, SoC kısıtlı en kısa SÜRE araması.

Her etiket (düğüm, süre, kalan Wh) durumudur. Aynı düğümde daha erken
varan ve en az aynı enerjiye sahip etiket diğerini domine eder.

Pozitif süreli kenarlarda ilk hedef etiketi en kısa zamanlı uygun yoldur.
Batarya doyumu, negatif enerji kenarları ve her düğümde rezerv uygulanır.
Bir bütçe aşılırsa çözüm 'LIMIT_ASILDI' olur; yanlışlıkla 'ROTA_YOK' denmez.
Bu yöntem kenar içi SoC, şarj, gerçek trafik veya gerçek araç tüketimini içermez.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Any

import networkx as nx
from evroute.soc_simulasyon import yol_soc_kontrolu


@dataclass(slots=True)
class _Etiket:
    node: Any
    t: float
    q: float
    parent: int | None
    active: bool = True


def _parametreler(G, s, t, cap, soc, reserve, max_labels, max_expansions):
    if not isinstance(G,nx.DiGraph) or G.is_multigraph():
        raise ValueError('Yönlü, çoklu olmayan DiGraph gerekli')
    if s not in G or t not in G:raise ValueError('Kaynak/hedef düğüm graf üzerinde yok')
    for name,v in (('kapasite',cap),('baslangic_soc',soc),('rezerv_soc',reserve)):
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):
            raise ValueError(f'{name} sonlu sayı olmalı')
    if cap<=0 or not 0<=reserve<=soc<=100:raise ValueError('Kapasite/SoC sınırı geçersiz')
    if not isinstance(max_labels,int) or isinstance(max_labels,bool) or max_labels<2:
        raise ValueError('max_labels en az 2 tam sayı')
    if not isinstance(max_expansions,int) or isinstance(max_expansions,bool) or max_expansions<1:
        raise ValueError('max_expansions en az 1 tam sayı')
    for u,v,d in G.edges(data=True):
        try:e=float(d['batarya_j']);dt=float(d['sure_s'])
        except (KeyError,TypeError,ValueError) as exc:
            raise ValueError(f'{u}->{v}: enerji/süre eksik') from exc
        if not math.isfinite(e) or not math.isfinite(dt) or dt<=0:
            raise ValueError(f'{u}->{v}: pozitif/sonlu süre ve sonlu enerji gerekli')


def soc_en_hizli_rota(G,s,t,*,kapasite_kwh=50.,baslangic_soc_yuzde=25.,
                       rezerv_soc_yuzde=20.,max_labels=50000,max_expansions=40000):
    """En kısa süreli rezerv-uygun yol; limitte optimal/eksiksiz iddia yok.

    Çıktı durumları: UYGUN, ROTA_YOK, LIMIT_ASILDI.
    """
    _parametreler(G,s,t,kapasite_kwh,baslangic_soc_yuzde,rezerv_soc_yuzde,max_labels,max_expansions)
    cap=kapasite_kwh*1000.
    q0=cap*baslangic_soc_yuzde/100.
    floor=cap*rezerv_soc_yuzde/100.
    labels=[_Etiket(s,0.,q0,None)]
    fronts={s:[0]}
    pq=[(0.,-q0,0)]
    pops=0
    while pq:
        _,_,id=heapq.heappop(pq)
        lab=labels[id]
        if not lab.active:continue
        pops+=1
        if pops>max_expansions:
            return {'durum':'LIMIT_ASILDI','yol':None,'sure_dk':None,
                    'etiket_sayisi':len(labels),'ziyaret_edilen':pops-1,
                    'uyari':'Genişleme bütçesi doldu; uygun rota yok sonucu çıkarılamaz.'}
        if lab.node==t:
            seq=[];k=id
            while k is not None:
                seq.append(labels[k].node);k=labels[k].parent
            seq=tuple(reversed(seq))
            check=yol_soc_kontrolu(G,seq,kullanilabilir_kapasite_kwh=kapasite_kwh,
                baslangic_soc_yuzde=baslangic_soc_yuzde,rezerv_soc_yuzde=rezerv_soc_yuzde)
            if check.durum!='UYGUN':
                raise AssertionError('Zaman-optimum arama ve kenar SoC denetimi uyuşmuyor')
            if abs(check.varis_soc_yuzde - 100*lab.q/cap)>1e-7:
                raise AssertionError('SoC durum uyuşmazlığı')
            return {'durum':'UYGUN','yol':seq,'sure_dk':lab.t/60.,
                    'varis_soc_yuzde':check.varis_soc_yuzde,
                    'min_soc_yuzde':check.en_dusuk_soc_yuzde,
                    'model_net_enerji_wh':check.toplam_model_net_enerji_wh,
                    'depolanamayan_rejen_wh':check.toplam_depolanan_rejen_kaybi_wh,
                    'etiket_sayisi':len(labels),'ziyaret_edilen':pops,
                    'uyari':'Sadece düğüm sonu SoC; pozitif süreli yönlü graf, şarjsız.'}
        for nxt,data in G[lab.node].items():
            q2=min(cap,lab.q-float(data['batarya_j'])/3600.)
            if q2<floor-1e-8:continue
            dt=lab.t+float(data['sure_s'])
            ant=fronts.get(nxt,[])
            # Eşit sürede daha yüksek enerji hem mevcut hem gelecek kenarlar
            # için daha iyidir: enerji doyum fonksiyonu monotondur.
            if any(labels[j].active and labels[j].t<=dt+1e-9
                   and labels[j].q>=q2-1e-8 for j in ant):continue
            if len(labels)>=max_labels:
                return {'durum':'LIMIT_ASILDI','yol':None,'sure_dk':None,
                        'etiket_sayisi':len(labels),'ziyaret_edilen':pops,
                        'uyari':'Etiket bütçesi doldu; optimal rota veya yokluk ispatlanmadı.'}
            for j in ant:
                old=labels[j]
                if old.active and dt<=old.t+1e-9 and q2>=old.q-1e-8:
                    old.active=False
            # Çok sayıda eski etiket birikmesini sınırlamak için ara sıra temizle.
            if len(ant)>40:ant=[j for j in ant if labels[j].active]
            j=len(labels)
            labels.append(_Etiket(nxt,dt,q2,id))
            fronts[nxt]=ant+[j]
            heapq.heappush(pq,(dt,-q2,j))
    return {'durum':'ROTA_YOK','yol':None,'sure_dk':None,'etiket_sayisi':len(labels),
            'ziyaret_edilen':pops,'uyari':'Verilen yönlü graf ve düğüm-sonu SoC altında uygun yol yok.'}
