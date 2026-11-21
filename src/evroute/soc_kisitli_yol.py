"""SoC kısıtlı en iyi yol: doyma (üst sınır) + rezerv (alt sınır) altında VARIŞ ŞARJINI
maksimize eden yol. Tek amaç, sabit başlangıç şarjı.

Yöntem: potansiyel alanda (b~ = b + pi(v), pi = m*g*h) "en büyük etiket önce" Dijkstra.
Geçiş:  b~' = min(b~ - c', B + pi(v)),  c' = c + pi(u) - pi(v) >= 0
Uygunluk: b' >= b_min  <=>  b~' >= b_min + pi(v)
Doğruluk ön koşulu: tüm c' >= 0 (L1 modelinde yükseklik düğüm özniteliği ise sağlanır).
Rezerv yalnızca DÜĞÜMLERDE denetlenir (kenar içi ihlal modellenmiyor).
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

import networkx as nx

from evroute.enerji_modeli import YERCEKIMI, kwh_den_j
from evroute.soc_simulasyonu import yol_soc_simulasyonu
from evroute.yol_algoritmalari import TOLERANS, NegatifKenarHatasi


@dataclass(frozen=True)
class SocYolSonucu:
    yol: tuple
    varis_soc: float
    ziyaret_edilen: int


def soc_kisitli_en_iyi_yol(G, kaynak, hedef, *, kutle_kg, kapasite_kwh, soc_baslangic,
                           soc_rezerv=0.0, enerji="batarya_j", yukseklik="yukseklik_m"):
    kap_j = kwh_den_j(kapasite_kwh)
    b0 = soc_baslangic * kap_j
    b_min = soc_rezerv * kap_j
    if b0 < b_min - TOLERANS:
        return None
    pi = {v: kutle_kg * YERCEKIMI * d[yukseklik] for v, d in G.nodes(data=True)}
    etiket = {kaynak: b0 + pi[kaynak]}
    onceki = {}
    kesin = set()
    kuyruk = [(-etiket[kaynak], 0, kaynak)]
    sayac = 1
    while kuyruk:
        _, _, u = heapq.heappop(kuyruk)
        if u in kesin:
            continue
        kesin.add(u)
        if u == hedef:
            break
        for v, d in G.adj[u].items():
            c_ind = d[enerji] + pi[u] - pi[v]
            if c_ind < -TOLERANS:
                raise NegatifKenarHatasi(
                    f"Ön koşul ihlali (c' < 0): {u}->{v} ({c_ind}). "
                    "Yükseklikler düğüm özniteliği olmalı ve enerji L1 modelinden gelmeli.")
            if v in kesin:
                continue
            aday = min(etiket[u] - c_ind, kap_j + pi[v])
            if aday < b_min + pi[v] - TOLERANS:
                continue
            if aday > etiket.get(v, -math.inf):
                etiket[v] = aday
                onceki[v] = u
                heapq.heappush(kuyruk, (-aday, sayac, v))
                sayac += 1
    if hedef not in kesin:
        return None
    yol = [hedef]
    while yol[-1] != kaynak:
        yol.append(onceki[yol[-1]])
    yol.reverse()
    varis_b = etiket[hedef] - pi[hedef]
    return SocYolSonucu(tuple(yol), varis_b / kap_j, len(kesin))


def kaba_kuvvet_soc_yolu(G, kaynak, hedef, *, kapasite_kwh, soc_baslangic,
                         soc_rezerv=0.0, enerji="batarya_j"):
    """REFERANS (yalnızca küçük graflar): tüm basit yolları dener, her birini
    yol_soc_simulasyonu ile simüle eder, en yüksek varış SoC'li uygulanabilir yolu seçer.
    kaynak != hedef varsayılır."""
    en_iyi = None
    for yol in nx.all_simple_paths(G, kaynak, hedef):
        enj = [G[u][v][enerji] for u, v in zip(yol[:-1], yol[1:])]
        s = yol_soc_simulasyonu(enj, soc_baslangic, kapasite_kwh, soc_rezerv)
        if s.uygulanabilir and (en_iyi is None or s.son_soc > en_iyi.varis_soc):
            en_iyi = SocYolSonucu(tuple(yol), s.son_soc, 0)
    return en_iyi
