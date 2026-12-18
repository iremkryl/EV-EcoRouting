"""P2.9: SoC kısıtlı süre-optimum aramaya doğrulanabilir A* hızlandırması.

* Reverse Dijkstra ile hedefe minimum yol süresi alt sınırı (enerji yok sayılır).
* Kısıtsız en hızlı yol SoC-uygunsa küresel süre optimumu anında kanıtlanır.
* Uygun bilinen rota süre üst sınırıdır; etiket araması altında sınır kesmesi.
* A* + (süre,kalan-Wh) Pareto etiketleri; negatif enerji/doyum desteklenir.
* Limitte uygun aday bildirilse de süre-optimum iddia EDİLMEZ.

İşletim sınırı: L1, yönlü DiGraph, pozitif kenar süreleri, düğüm-sonu SoC,
şarjsız; gerçek trafik veya üretici doğrulaması yok.
"""
from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
from typing import Any

import networkx as nx

from evroute.p2_8_zaman_soc import _parametreler
from evroute.soc_simulasyon import yol_soc_kontrolu


@dataclass(slots=True)
class _Label:
    node: Any
    elapsed: float
    remaining: float
    parent: int | None
    active: bool = True


def zaman_hazirligi(G, hedef):
    """Enerji kısıtsız süre alt sınırı + deterministik bir en hızlı yol hazırlığı.

    Not: Kısıtsız en hızlı yol, SoC rezervini sağlamayabilir. Bu yalnızca
    güçlü bir alt sınır ve doğrudan uygunluk için adaydır.
    """
    if hedef not in G:
        raise ValueError('Hedef düğüm bulunamadı')
    h=nx.single_source_dijkstra_path_length(G.reverse(copy=False),hedef,weight='sure_s')
    return h


def _path_stats(G,path,*,capacity_kwh,soc,reserve):
    path=tuple(path)
    if not path or any(not G.has_edge(u,v) for u,v in zip(path,path[1:])):
        raise ValueError('Üst sınır rota yönlü graf üzerinde geçersiz')
    duration=sum(float(G[u][v]['sure_s']) for u,v in zip(path,path[1:]))
    ctrl=yol_soc_kontrolu(G,path,kullanilabilir_kapasite_kwh=capacity_kwh,
        baslangic_soc_yuzde=soc,rezerv_soc_yuzde=reserve)
    return duration,ctrl


def soc_en_hizli_astar(G,s,t,*,kapasite_kwh=50.,baslangic_soc_yuzde=25.,
                        rezerv_soc_yuzde=20.,max_labels=50000,
                        max_expansions=40000,uygun_referans_yol=None,
                        ):
    """Tamamlanan aramada süre-optimum SoC-uygun rota döndürür.

    Referans yol sadece üst sınırdır, önce aynı graf/SoC ile doğrulanır.
    Bütçe aşımında 'LIMIT_ASILDI'; aday varsa ayrı alanlarda tutulur.
    """
    _parametreler(G,s,t,kapasite_kwh,baslangic_soc_yuzde,rezerv_soc_yuzde,
                   max_labels,max_expansions)
    cap=kapasite_kwh*1000.
    floor=cap*rezerv_soc_yuzde/100.
    q0=cap*baslangic_soc_yuzde/100.
    h=zaman_hazirligi(G,t)

    nlabels=0
    npops=0
    def _result(status,path=None,elapsed=None,cert=None,candidate=None,nlabels=0,npops=0):
        out={'durum':status,'yol':None,'sure_dk':None,
             'etiket_sayisi':nlabels,'ziyaret_edilen':npops,
             'optimal_kanitli':status in ('UYGUN','ROTA_YOK'),
             'kanit':cert,
             'uyari':'L1, düğüm-sonu SoC; şarjsız, trafik senaryosu/ölçüm değil.'}
        if status=='LIMIT_ASILDI':
            out['optimal_kanitli']=False
            out['uyari']='Etiket/genişleme limiti; uygun aday varsa bile optimalite kanıtlanmadı.'
            out['aday_sure_dk']=candidate[0]/60 if candidate else None
            out['aday_yol']=candidate[1] if candidate else None
        if status=='UYGUN':
            duration,ctrl=_path_stats(G,path,capacity_kwh=kapasite_kwh,
                soc=baslangic_soc_yuzde,reserve=rezerv_soc_yuzde)
            if ctrl.durum!='UYGUN' or abs(duration-elapsed)>1e-6:
                raise AssertionError('A* çıkışı bağımsız SoC/süre denetiminden geçmedi')
            out.update({'yol':tuple(path),'sure_dk':duration/60.,
                'varis_soc_yuzde':ctrl.varis_soc_yuzde,
                'min_soc_yuzde':ctrl.en_dusuk_soc_yuzde,
                'model_net_enerji_wh':ctrl.toplam_model_net_enerji_wh,
                'depolanamayan_rejen_wh':ctrl.toplam_depolanan_rejen_kaybi_wh})
        return out

    if s not in h:
        return _result('ROTA_YOK',cert='YONLU_ERISILEMEZ')

    incumbent=None
    if uygun_referans_yol is not None:
        p=tuple(uygun_referans_yol)
        if not p or p[0]!=s or p[-1]!=t:
            raise ValueError('Referans yolun uçları kaynak/hedefle eşleşmiyor')
        dur,ctrl=_path_stats(G,p,capacity_kwh=kapasite_kwh,
            soc=baslangic_soc_yuzde,reserve=rezerv_soc_yuzde)
        if ctrl.durum!='UYGUN':
            raise ValueError('Üst sınır referansı verilen SoC koşulunda uygun değil')
        incumbent=(dur,p)

    # Kısıtsız süre-optimum yol SoC'ye uygunsa optimumluk zaten ispatlıdır.
    # Aynı sürede çoklu yollar olsa da herhangi bir uygun olanı yeterlidir.
    try:
        unconstrained=tuple(nx.shortest_path(G,s,t,weight='sure_s'))
    except nx.NetworkXNoPath:
        return _result('ROTA_YOK',cert='YONLU_ERISILEMEZ')
    shortest_t,check=_path_stats(G,unconstrained,capacity_kwh=kapasite_kwh,
        soc=baslangic_soc_yuzde,reserve=rezerv_soc_yuzde)
    if check.durum=='UYGUN':
        return _result('UYGUN',unconstrained,shortest_t,'KISITSIZ_EN_HIZLI_S0C_UYGUN')
    if incumbent is not None and incumbent[0] <= h[s]+1e-7:
        return _result('UYGUN',incumbent[1],incumbent[0],'REFERANS_ALT_SINIRA_ESIT')

    labels=[_Label(s,0.,q0,None)]
    fronts={s:[0]}
    heap=[(h[s],0.,-q0,0)]
    while heap:
        f,_,_,idx=heapq.heappop(heap)
        lab=labels[idx]
        if not lab.active:continue
        # A* alt sınırının en iyi bulunan adaydan düşük olması şart.
        if incumbent is not None and f >= incumbent[0]-1e-9:
            return _result('UYGUN',incumbent[1],incumbent[0],
                'A_STAR_ALT_SINIR',nlabels=len(labels),npops=npops)
        if npops>=max_expansions:
            return _result('LIMIT_ASILDI',candidate=incumbent,
                nlabels=len(labels),npops=npops)
        npops+=1
        if lab.node==t:
            path=[];k=idx
            while k is not None:
                path.append(labels[k].node);k=labels[k].parent
            path=tuple(reversed(path))
            return _result('UYGUN',path,lab.elapsed,'A_STAR_HEDEF_ILK',
                nlabels=len(labels),npops=npops)
        for v,data in G[lab.node].items():
            if v not in h:continue
            nxt_t=lab.elapsed+float(data['sure_s'])
            bound=nxt_t+h[v]
            if incumbent is not None and bound>=incumbent[0]-1e-9:
                continue
            nxt_q=min(cap,lab.remaining-float(data['batarya_j'])/3600.)
            if nxt_q<floor-1e-8:continue
            front=fronts.get(v,[])
            if any(labels[j].active and labels[j].elapsed<=nxt_t+1e-9
                   and labels[j].remaining>=nxt_q-1e-8 for j in front):
                continue
            if len(labels)>=max_labels:
                return _result('LIMIT_ASILDI',candidate=incumbent,
                    nlabels=len(labels),npops=npops)
            for j in front:
                old=labels[j]
                if old.active and nxt_t<=old.elapsed+1e-9 and nxt_q>=old.remaining-1e-8:
                    old.active=False
            if len(front)>40:
                front=[j for j in front if labels[j].active]
            j=len(labels)
            labels.append(_Label(v,nxt_t,nxt_q,idx))
            fronts[v]=front+[j]
            heapq.heappush(heap,(bound,nxt_t,-nxt_q,j))
    if incumbent is not None:
        return _result('UYGUN',incumbent[1],incumbent[0],
            'BUTUN_ALT_SINIRLAR_TUKENDI',nlabels=len(labels),npops=npops)
    return _result('ROTA_YOK',cert='ETIKET_ARAMASI_TUKENDI',nlabels=len(labels),npops=npops)
