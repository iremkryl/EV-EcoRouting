"""P3.0: SoC kısıtlı gerçek (doyumlu) süre-varış SoC Pareto ön yüzü.

Çıktı yalnız TAMAMLANDI ise tam Pareto olarak yorumlanabilir. Etiket/arama
bütçesi dolduğunda hiçbir kısmi küme sunulmaz. Amaçlar pozitif yolculuk süresi
ve varışta kalan batarya enerjisidir (ham toplam kenar enerjisi değildir).

Ön koşullar: pozitif kenar süreleri, yönlü DiGraph, şarjsız düğüm-sonu SoC,
monoton batarya geçişi. Gerçek trafik/gerçek araç veya SoC kenar-içi garanti yok.
"""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
from typing import Any

from evroute.p2_8_zaman_soc import _parametreler
from evroute.p2_9_zaman_astar import zaman_hazirligi
from evroute.soc_simulasyon import yol_soc_kontrolu


@dataclass(slots=True)
class _Label:
    node: Any
    elapsed: float
    remaining: float
    parent: int | None
    active: bool = True


def _route(labels, j):
    result=[]
    while j is not None:
        result.append(labels[j].node)
        j=labels[j].parent
    return tuple(reversed(result))


def _score(item, *, tmin, tmax, qmin, qmax, zaman_onceligi):
    tn=(item['sure_dk']-tmin)/(tmax-tmin) if tmax>tmin+1e-12 else 0.0
    qn=(qmax-item['varis_soc_yuzde'])/(qmax-qmin) if qmax>qmin+1e-12 else 0.0
    # Ağırlıklı minimax pişmanlık, eşit skor halinde toplam pişmanlık.
    a=zaman_onceligi
    return (max(a*tn,(1.-a)*qn),a*tn+(1.-a)*qn,item['sure_dk'], -item['varis_soc_yuzde'])


def dengeli_soc_sec(rotalar, *, zaman_onceligi=0.5):
    """Tam SoC-Pareto kümesinden dengeli rotayı seç; küme eksikse çağrılmamalı."""
    if not isinstance(zaman_onceligi,(float,int)) or isinstance(zaman_onceligi,bool) or not math.isfinite(zaman_onceligi) or not 0<=zaman_onceligi<=1:
        raise ValueError('Zaman önceliği [0,1] aralığında sonlu sayı olmalı')
    if not rotalar:return None
    t=[r['sure_dk'] for r in rotalar];q=[r['varis_soc_yuzde'] for r in rotalar]
    return min(rotalar,key=lambda x:_score(x,tmin=min(t),tmax=max(t),
        qmin=min(q),qmax=max(q),zaman_onceligi=zaman_onceligi))


def soc_pareto_rotalari(G,s,t,*,kapasite_kwh=50.,baslangic_soc_yuzde=25.,
                       rezerv_soc_yuzde=20.,max_labels=50000,
                       max_expansions=40000,zaman_onceligi=0.5):
    """Pozitif süre ve SoC-monoton geçiş altında tam süre/varış SoC Pareto.

    `LIMIT_ASILDI` durumunda rota/sonuç sayısı döndürülmez. Amaçlar yolculuk
    süresi ile *fizik modeline göre* varış SoC'dir; şarj istasyonu yoktur.
    """
    _parametreler(G,s,t,kapasite_kwh,baslangic_soc_yuzde,rezerv_soc_yuzde,
                  max_labels,max_expansions)
    if not 0<=zaman_onceligi<=1 or not math.isfinite(zaman_onceligi):
        raise ValueError('Zaman önceliği geçersiz')
    cap=kapasite_kwh*1000.
    q0=cap*baslangic_soc_yuzde/100.
    floor=cap*rezerv_soc_yuzde/100.
    h=zaman_hazirligi(G,t)
    if s not in h:
        return dict(durum='TAMAMLANDI',rotalar=[],secim=None,
                    en_hizli=None,en_ekonomik=None,uretilen_etiket=0,
                    genisleyen_etiket=0,pareto_adet=0,
                    kanit='YONLU_ERISILEMEZ')
    labels=[_Label(s,0.,q0,None)]
    fronts={s:[0]}
    heap=[(h[s],0.,-q0,0)]
    pops=0
    while heap:
        _,_,_,j=heapq.heappop(heap)
        lab=labels[j]
        if not lab.active:continue
        if pops>=max_expansions:
            return dict(durum='LIMIT_ASILDI',rotalar=None,secim=None,
                en_hizli=None,en_ekonomik=None,pareto_adet=None,
                uretilen_etiket=len(labels),genisleyen_etiket=pops,
                kanit='GENISLEME_BUTCESI')
        pops+=1
        if lab.node==t:continue
        for v,d in G[lab.node].items():
            if v not in h:continue
            et=lab.elapsed+float(d['sure_s'])
            q=min(cap,lab.remaining-float(d['batarya_j'])/3600.)
            if q<floor-1e-8:continue
            front=fronts.get(v,[])
            if any(labels[i].active and labels[i].elapsed<=et+1e-9
                    and labels[i].remaining>=q-1e-8 for i in front):
                continue
            if len(labels)>=max_labels:
                return dict(durum='LIMIT_ASILDI',rotalar=None,secim=None,
                    en_hizli=None,en_ekonomik=None,pareto_adet=None,
                    uretilen_etiket=len(labels),genisleyen_etiket=pops,
                    kanit='ETIKET_BUTCESI')
            for i in front:
                old=labels[i]
                if old.active and et<=old.elapsed+1e-9 and q>=old.remaining-1e-8:
                    old.active=False
            if len(front)>50:front=[i for i in front if labels[i].active]
            k=len(labels)
            labels.append(_Label(v,et,q,j))
            fronts[v]=front+[k]
            heapq.heappush(heap,(et+h[v],et,-q,k))
    result=[]
    for i in fronts.get(t,[]):
        lab=labels[i]
        if not lab.active:continue
        path=_route(labels,i)
        check=yol_soc_kontrolu(G,path,kullanilabilir_kapasite_kwh=kapasite_kwh,
            baslangic_soc_yuzde=baslangic_soc_yuzde,rezerv_soc_yuzde=rezerv_soc_yuzde)
        if check.durum!='UYGUN' or abs(check.varis_soc_yuzde-lab.remaining/cap*100.)>1e-7:
            raise AssertionError('SoC-Pareto etiketi bağımsız batarya denetimini geçmedi')
        duration=sum(float(G[a][b]['sure_s']) for a,b in zip(path,path[1:]))
        if abs(duration-lab.elapsed)>1e-6:
            raise AssertionError('SoC-Pareto süre tutarsızlığı')
        result.append({'yol':path,'sure_dk':lab.elapsed/60.,
                       'varis_soc_yuzde':check.varis_soc_yuzde,
                       'en_dusuk_soc_yuzde':check.en_dusuk_soc_yuzde,
                       'batarya_kaybi_wh':q0-lab.remaining,
                       'depolanamayan_rejen_wh':check.toplam_depolanan_rejen_kaybi_wh})
    result.sort(key=lambda x:(x['sure_dk'],-x['varis_soc_yuzde']))
    en_hizli=result[0] if result else None
    en_ekonomik=max(result,key=lambda x:(x['varis_soc_yuzde'],-x['sure_dk'])) if result else None
    secim=dengeli_soc_sec(result,zaman_onceligi=zaman_onceligi)
    return dict(durum='TAMAMLANDI',rotalar=result,secim=secim,
        en_hizli=en_hizli,en_ekonomik=en_ekonomik,
        pareto_adet=len(result),uretilen_etiket=len(labels),
        genisleyen_etiket=pops,kanit='TAM_ETIKET_KUMESI')
