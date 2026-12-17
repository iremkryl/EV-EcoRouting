"""EV-EcoRouting P1: tam (epsilon'suz) iki amaçlı Pareto label-setting çekirdeği.

Amaçlar: yolculuk süresi (sure_s) ve batarya tarafı net enerji (batarya_j).
Negatif enerji maliyetleri için fiziksel yükselti potansiyeliyle yeniden
 ağırlıklandırılmış enerji aranır; sabit kaynak/hedef için Pareto sıralaması
 korunur. Herhangi bir SoC, şarj, trafik veya bütçe optimizasyonu içermez.

Önemli: Etiket patlamasında sessiz yaklaşık sonuç üretmez: kapasite hatası.
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import defaultdict
import heapq
import math
import time
from typing import Hashable, Mapping, MutableMapping, Sequence

import networkx as nx

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.yol_algoritmalari import yukseklik_potansiyeli


class ParetoKapasiteHatasi(RuntimeError):
    """Tam Pareto kümesini hesaplamak için ayrılan etiket bütçesi bitti."""


class ParetoZamanAsimi(RuntimeError):
    """Tam Pareto kümesini hesaplamak için ayrılan zaman bütçesi bitti."""


@dataclass(frozen=True)
class ParetoRota:
    yol: tuple
    sure_s: float
    enerji_j: float


@dataclass
class _Etiket:
    dugum: Hashable
    sure: float
    indirgenmis_enerji: float
    onceki: int | None
    aktif: bool = True


def _baskin(a_t: float, a_e: float, b_t: float, b_e: float,
            tol_t: float, tol_e: float) -> bool:
    # Sıkı baskınlık veya eşdeğerlik. Eşdeğer etiketleri tek temsilciye indirgeriz.
    return a_t <= b_t + tol_t and a_e <= b_e + tol_e


def pareto_rotalari(G: nx.DiGraph, kaynak, hedef, *,
                    potansiyel: Mapping | None = None,
                    kutle_kg: float = REFERANS_ARAC.kutle_kg,
                    en_fazla_etiket: int = 100_000,
                    tolerans_s: float = 1e-8,
                    tolerans_j: float = 1e-5,
                    zaman_siniri_s: float | None = None,
                    istatistik: MutableMapping | None = None,
                    hedef_budama: bool = False,
                    bilinen_rotalar: Sequence[ParetoRota] = ()) -> list[ParetoRota]:
    """Tam Pareto kümesini, iki negatif olmayan eklemeli maliyet üzerinde hesaplar.

    ``sure_s`` > 0; ``batarya_j + pi(u) - pi(v)`` >= 0 gerektirir.
    Opsiyonel hedef_budama gerçek yol ağlarında iki hedefe yönelik alt sınır
    kullanır. bilinen_rotalar yalnızca doğrulanmış tam kaynak-hedef yollarıdır.
    İkisi birlikte tam Pareto hedefini değiştirmez; sınırda kısmi küme yoktur.

    Verilen grafın orijinal batarya maliyeti negatif olabilir. Her durakta
    potansiyel orijinal yol maliyetini değiştirir, ancak sabit kaynak ve
    hedefte bütün yollar aynı sabit düzeltmeyi aldığı için Pareto korunur.
    Eşik/kapasite durumunda sonuç döndürmek yerine açık hata verir.
    """
    if not isinstance(G,nx.DiGraph) or G.is_multigraph():
        raise ValueError('DiGraph (çoklu kenar olmayan) bekleniyor')
    if kaynak not in G or hedef not in G:
        raise ValueError('Kaynak ve hedef düğümleri graf içinde bulunmalı')
    if en_fazla_etiket <= 0 or tolerans_s < 0 or tolerans_j < 0:
        raise ValueError('Geçersiz etiket bütçesi veya tolerans')
    if zaman_siniri_s is not None and (not math.isfinite(zaman_siniri_s) or zaman_siniri_s <= 0):
        raise ValueError('zaman_siniri_s pozitif ve sonlu olmalı')
    baslangic = time.perf_counter()
    genisleyen = 0
    kuyruk_tepe = 1
    hedef_budanan = 0
    hedeften_erisilemeyen = 0
    hedef_hazirlik_s = 0.0
    hedef_tam_rotalar: list[ParetoRota] = []
    def kaydet():
        if istatistik is not None:
            istatistik.update({'uretilen_etiket':len(etiketler),
                               'genisleyen_etiket':genisleyen, 'kuyruk_tepe':kuyruk_tepe,
                               'hedef_budanan':hedef_budanan,
                               'hedefe_erisilemeyen':hedeften_erisilemeyen,
                               'hedef_hazirlik_s':round(hedef_hazirlik_s,6),
                               'incumbent_rota_sayisi':len(hedef_tam_rotalar)})
    def sure_kontrol():
        if zaman_siniri_s is not None and time.perf_counter() - baslangic >= zaman_siniri_s:
            kaydet()
            raise ParetoZamanAsimi('Tam Pareto zaman bütçesi doldu; kısmi küme döndürülmedi.')
    pi = dict(potansiyel) if potansiyel is not None else yukseklik_potansiyeli(G, kutle_kg)
    if any(k not in pi or not math.isfinite(pi[k]) for k in G.nodes):
        raise ValueError('Her düğüm için sonlu potansiyel gerekir')
    # Ön kontrol: eksik maliyet/negatif reweight varsa hatalı graph üzerinde arama yok.
    for u,v,d in G.edges(data=True):
        t=float(d['sure_s']); e=float(d['batarya_j']) + pi[u] - pi[v]
        if not math.isfinite(t) or not math.isfinite(e) or t<=0:
            raise ValueError(f'Geçersiz kenar süresi/enerjisi: {u}->{v}')
        if e < -tolerans_j:
            raise ValueError(f'Negatif indirgenmiş enerji: {u}->{v}, {e:.7g} J')

    if bilinen_rotalar and not hedef_budama:
        raise ValueError('bilinen_rotalar yalnızca hedef_budama=True ile kullanılabilir')
    if hedef_budama and kaynak==hedef:
        if bilinen_rotalar:
            raise ValueError('Kaynak=hedef durumunda bilinen rota gereksizdir')
        if istatistik is not None:
            istatistik.update({'uretilen_etiket':1,'genisleyen_etiket':0,
                               'kuyruk_tepe':1,'hedef_budanan':0,
                               'hedefe_erisilemeyen':0,'hedef_hazirlik_s':0.0,
                               'incumbent_rota_sayisi':1})
        return [ParetoRota((kaynak,),0.0,0.0)]
    if hedef_budama:
        hazir_bas = time.perf_counter()
        ters = G.reverse(copy=False)
        # Ters yönde gezerken (u -> v), orijinal kenar (v -> u)'dur.
        alt_sure = nx.single_source_dijkstra_path_length(ters, hedef, weight='sure_s')
        alt_enerji = nx.single_source_dijkstra_path_length(
            ters, hedef,
            weight=lambda u,v,d: max(0.0, float(d['batarya_j']) + pi[v] - pi[u]))
        hedef_hazirlik_s = time.perf_counter() - hazir_bas
        sure_kontrol()

        def ekle_tam_rota(r: ParetoRota):
            # İndirgenmiş enerji düzlemindeki baskınlık, hedef sabitken aynıdır.
            red = r.enerji_j + pi[kaynak] - pi[hedef]
            if any(_baskin(x.sure_s, x.enerji_j + pi[kaynak] - pi[hedef],
                           r.sure_s, red, tolerans_s, tolerans_j)
                   for x in hedef_tam_rotalar):
                return
            hedef_tam_rotalar[:] = [x for x in hedef_tam_rotalar if not
                _baskin(r.sure_s, red, x.sure_s,
                        x.enerji_j + pi[kaynak] - pi[hedef], tolerans_s,tolerans_j)]
            hedef_tam_rotalar.append(r)

        for r in bilinen_rotalar:
            path=tuple(r.yol)
            if len(path)<2 or path[0]!=kaynak or path[-1]!=hedef or not all(
                G.has_edge(a,b) for a,b in zip(path[:-1],path[1:])):
                raise ValueError('Bilinen rota geçerli kaynak-hedef yolu olmalı')
            t=sum(float(G[a][b]['sure_s']) for a,b in zip(path[:-1],path[1:]))
            e=sum(float(G[a][b]['batarya_j']) for a,b in zip(path[:-1],path[1:]))
            if not math.isfinite(r.sure_s) or not math.isfinite(r.enerji_j) or not (
                 math.isclose(t,r.sure_s,rel_tol=1e-9,abs_tol=tolerans_s) and
                 math.isclose(e,r.enerji_j,rel_tol=1e-9,abs_tol=tolerans_j)):
                raise ValueError('Bilinen rota maliyetleri graf ile eşleşmiyor')
            ekle_tam_rota(ParetoRota(path,t,e))

        def hedefte_baskin(t:float, e:float, node) -> bool:
            if node not in alt_sure or node not in alt_enerji:
                return False
            olasi_t=t+alt_sure[node]
            olasi_e=e+alt_enerji[node]
            return any(_baskin(x.sure_s, x.enerji_j + pi[kaynak] - pi[hedef],
                               olasi_t, olasi_e, tolerans_s,tolerans_j)
                       for x in hedef_tam_rotalar)
    else:
        alt_sure = None
        alt_enerji = None

    etiketler=[_Etiket(kaynak,0.0,0.0,None)]
    sure_kontrol()
    cevre=defaultdict(list);cevre[kaynak].append(0)
    kuyruk=[(0.0,0.0,0)]
    while kuyruk:
        sure_kontrol()
        _,_,eid=heapq.heappop(kuyruk)
        et=etiketler[eid]
        if not et.aktif or et.dugum==hedef:
            continue
        if hedef_budama:
            if et.dugum not in alt_sure or et.dugum not in alt_enerji:
                hedeften_erisilemeyen += 1
                continue
            if hedefte_baskin(et.sure,et.indirgenmis_enerji,et.dugum):
                hedef_budanan += 1
                continue
        genisleyen += 1
        for v,d in G.adj[et.dugum].items():
            ad_t=et.sure+float(d['sure_s'])
            kenar_e=max(0.0,float(d['batarya_j'])+pi[et.dugum]-pi[v])
            ad_e=et.indirgenmis_enerji+kenar_e
            if hedef_budama:
                if v not in alt_sure or v not in alt_enerji:
                    hedeften_erisilemeyen += 1
                    continue
                if hedefte_baskin(ad_t,ad_e,v):
                    hedef_budanan += 1
                    continue
            mevcut=cevre[v]
            if any(etiketler[i].aktif and _baskin(etiketler[i].sure,etiketler[i].indirgenmis_enerji,
                      ad_t,ad_e,tolerans_s,tolerans_j) for i in mevcut):
                continue
            for i in mevcut:
                o=etiketler[i]
                if o.aktif and _baskin(ad_t,ad_e,o.sure,o.indirgenmis_enerji,tolerans_s,tolerans_j):
                    o.aktif=False
            if len(etiketler)>=en_fazla_etiket:
                kaydet()
                raise ParetoKapasiteHatasi('Tam Pareto etiketi bütçesi doldu; yaklaşık küme raporlanmadı.')
            idx=len(etiketler)
            etiketler.append(_Etiket(v,ad_t,ad_e,eid))
            cevre[v].append(idx)
            heapq.heappush(kuyruk,(ad_t,ad_e,idx))
            kuyruk_tepe=max(kuyruk_tepe,len(kuyruk))
            if hedef_budama and v==hedef:
                ids=[]; cur=idx
                while cur is not None:
                    x=etiketler[cur]; ids.append(x.dugum); cur=x.onceki
                ekle_tam_rota(ParetoRota(tuple(reversed(ids)), ad_t,
                                             ad_e+pi[hedef]-pi[kaynak]))
    kaydet()
    if hedef_budama:
        return sorted(hedef_tam_rotalar,key=lambda x:(x.sure_s,x.enerji_j))
    sonuc=[]
    for i in cevre[hedef]:
        et=etiketler[i]
        if not et.aktif:continue
        ids=[]; cur=i
        while cur is not None:
            x=etiketler[cur];ids.append(x.dugum);cur=x.onceki
        sonuc.append(ParetoRota(tuple(reversed(ids)),et.sure,
                                 et.indirgenmis_enerji+pi[hedef]-pi[kaynak]))
    return sorted(sonuc,key=lambda x:(x.sure_s,x.enerji_j))


def dengeli_rota_sec(rotalar: list[ParetoRota]) -> ParetoRota | None:
    """Önceden belirlenen uzlaşma: min-max normalize zaman/enerji pişmanlığı.

    İki tek amaçlı uç arasında zaman ve enerjideki göreli konumları eşit
    önemser. Pareto kümesi yoksa None; tek sonuç varsa onu döndürür.
    """
    if not rotalar:return None
    ts=[r.sure_s for r in rotalar]; es=[r.enerji_j for r in rotalar]
    tmin,tmax=min(ts),max(ts); emin,emax=min(es),max(es)
    def score(r):
        t=(r.sure_s-tmin)/(tmax-tmin) if tmax>tmin else 0.0
        e=(r.enerji_j-emin)/(emax-emin) if emax>emin else 0.0
        return max(t,e),t+e,r.sure_s,r.enerji_j
    return min(rotalar,key=score)
