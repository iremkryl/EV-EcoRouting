"""Tek amaçlı en kısa yol algoritmaları: Bellman-Ford, Dijkstra, A*, potansiyel (Johnson)
yeniden ağırlıklandırma.

Çizge: networkx.DiGraph (çoklu olmayan). Ağırlık: kenar öznitelik adı (str) ya da
w(u, v, d) -> float. Doğruluk koşulları tests/ altında sınanır:
  Bellman-Ford : erişilebilir negatif çevrim yok (varsa tespit edilir)
  Dijkstra     : tüm ağırlıklar >= 0
  A*           : ağırlıklar >= 0 ve sezgisel tutarlı (kapalı küme ile)
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, replace

import networkx as nx

from evroute.enerji_modeli import YERCEKIMI

TOLERANS = 1e-6


class NegatifKenarHatasi(ValueError):
    """Negatif olmayan ağırlık gerektiren algoritmaya negatif kenar verildi."""


class NegatifCevrimHatasi(ValueError):
    """Erişilebilir negatif çevrim var: en kısa yol tanımsız."""


@dataclass(frozen=True)
class YolSonucu:
    maliyet: float
    yol: tuple
    ziyaret_edilen: int   # kesinleştirilen düğüm sayısı (Bellman-Ford: erişilen düğüm sayısı)
    gevsetme_sayisi: int  # başarılı gevşetme sayısı (Bellman-Ford için tutulmaz: 0)


def _digraph_kontrol(G):
    if not isinstance(G, nx.DiGraph) or G.is_multigraph():
        raise ValueError("networkx.DiGraph (çoklu olmayan) bekleniyor")


def _agirlik_fonksiyonu(agirlik):
    if callable(agirlik):
        return agirlik
    return lambda u, v, d: d[agirlik]


def _yol_kur(onceki, kaynak, hedef):
    yol = [hedef]
    while yol[-1] != kaynak:
        yol.append(onceki[yol[-1]])
    yol.reverse()
    return tuple(yol)


# ---------------------------------------------------------------- Bellman-Ford
def _bf_cekirdek(G, w, mesafe, onceki):
    for _ in range(max(G.number_of_nodes() - 1, 0)):
        degisti = False
        for u, v, d in G.edges(data=True):
            if u in mesafe:
                aday = mesafe[u] + w(u, v, d)
                if aday < mesafe.get(v, math.inf):
                    mesafe[v] = aday
                    onceki[v] = u
                    degisti = True
        if not degisti:
            break
    for u, v, d in G.edges(data=True):
        if u in mesafe and mesafe[u] + w(u, v, d) < mesafe.get(v, math.inf) - TOLERANS:
            raise NegatifCevrimHatasi("Erişilebilir negatif çevrim var")


def bellman_ford_mesafeleri(G, kaynak, agirlik):
    _digraph_kontrol(G)
    w = _agirlik_fonksiyonu(agirlik)
    mesafe = {kaynak: 0.0}
    onceki = {}
    _bf_cekirdek(G, w, mesafe, onceki)
    return mesafe, onceki


def bellman_ford(G, kaynak, hedef, agirlik):
    mesafe, onceki = bellman_ford_mesafeleri(G, kaynak, agirlik)
    if hedef not in mesafe:
        return None
    return YolSonucu(mesafe[hedef], _yol_kur(onceki, kaynak, hedef), len(mesafe), 0)


def johnson_potansiyeli(G, agirlik):
    """Sanal kaynaktan Bellman-Ford mesafeleri: pi(v). w + pi(u) - pi(v) >= 0 olur.
    Negatif çevrim varsa NegatifCevrimHatasi."""
    _digraph_kontrol(G)
    w = _agirlik_fonksiyonu(agirlik)
    mesafe = {v: 0.0 for v in G.nodes}
    _bf_cekirdek(G, w, mesafe, {})
    return mesafe


# --------------------------------------------------------------------- Dijkstra
def dijkstra(G, kaynak, hedef, agirlik, negatif_kontrolu=True):
    """Klasik Dijkstra. negatif_kontrolu=False yalnızca YANLIŞLIĞI GÖSTERMEK içindir."""
    _digraph_kontrol(G)
    w = _agirlik_fonksiyonu(agirlik)
    mesafe = {kaynak: 0.0}
    onceki = {}
    kesin = set()
    kuyruk = [(0.0, 0, kaynak)]
    sayac = 1
    gevsetme = 0
    while kuyruk:
        d_u, _, u = heapq.heappop(kuyruk)
        if u in kesin:
            continue
        kesin.add(u)
        if u == hedef:
            break
        for v, d in G.adj[u].items():
            agr = w(u, v, d)
            if negatif_kontrolu and agr < -TOLERANS:
                raise NegatifKenarHatasi(f"Negatif kenar: {u}->{v} ({agr})")
            if v in kesin:
                continue
            aday = d_u + agr
            if aday < mesafe.get(v, math.inf):
                mesafe[v] = aday
                onceki[v] = u
                gevsetme += 1
                heapq.heappush(kuyruk, (aday, sayac, v))
                sayac += 1
    if hedef not in kesin:
        return None
    return YolSonucu(mesafe[hedef], _yol_kur(onceki, kaynak, hedef), len(kesin), gevsetme)


# -------------------------------------------------------------------------- A*
def astar(G, kaynak, hedef, agirlik, sezgisel):
    """Kapalı kümeli A*. Doğruluk: ağırlıklar >= 0 ve sezgisel TUTARLI olmalı."""
    _digraph_kontrol(G)
    w = _agirlik_fonksiyonu(agirlik)
    g = {kaynak: 0.0}
    onceki = {}
    kesin = set()
    kuyruk = [(sezgisel(kaynak), 0, kaynak)]
    sayac = 1
    gevsetme = 0
    while kuyruk:
        _, _, u = heapq.heappop(kuyruk)
        if u in kesin:
            continue
        kesin.add(u)
        if u == hedef:
            break
        for v, d in G.adj[u].items():
            agr = w(u, v, d)
            if agr < -TOLERANS:
                raise NegatifKenarHatasi(f"Negatif kenar: {u}->{v} ({agr})")
            if v in kesin:
                continue
            aday = g[u] + agr
            if aday < g.get(v, math.inf):
                g[v] = aday
                onceki[v] = u
                gevsetme += 1
                heapq.heappush(kuyruk, (aday + sezgisel(v), sayac, v))
                sayac += 1
    if hedef not in kesin:
        return None
    return YolSonucu(g[hedef], _yol_kur(onceki, kaynak, hedef), len(kesin), gevsetme)


# ------------------------------------------------------- potansiyel (yeniden ağırlık)
def yukseklik_potansiyeli(G, kutle_kg, yukseklik="yukseklik_m"):
    """pi(v) = m*g*h(v)  (Aşama B'deki indirgenmiş maliyetle aynı)."""
    return {v: kutle_kg * YERCEKIMI * d[yukseklik] for v, d in G.nodes(data=True)}


def indirgenmis_agirlik(agirlik, potansiyel):
    """w'(u,v) = w(u,v) + pi(u) - pi(v)."""
    w = _agirlik_fonksiyonu(agirlik)
    return lambda u, v, d: w(u, v, d) + potansiyel[u] - potansiyel[v]


def potansiyelle_dijkstra(G, kaynak, hedef, agirlik, potansiyel):
    sonuc = dijkstra(G, kaynak, hedef, indirgenmis_agirlik(agirlik, potansiyel))
    if sonuc is None:
        return None
    gercek = sonuc.maliyet + potansiyel[hedef] - potansiyel[kaynak]
    return replace(sonuc, maliyet=gercek)


def potansiyelle_astar(G, kaynak, hedef, agirlik, potansiyel, sezgisel):
    """sezgisel, İNDİRGENMİŞ ağırlıklara göre tutarlı olmalı."""
    sonuc = astar(G, kaynak, hedef, indirgenmis_agirlik(agirlik, potansiyel), sezgisel)
    if sonuc is None:
        return None
    gercek = sonuc.maliyet + potansiyel[hedef] - potansiyel[kaynak]
    return replace(sonuc, maliyet=gercek)


# ------------------------------------------------------------------- sezgisel
def en_kucuk_oran(G, agirlik, mesafe="oklid_m"):
    """lambda = min over kenarlar (w / uç noktalar arası kuş uçuşu mesafe)."""
    w = _agirlik_fonksiyonu(agirlik)
    oranlar = [w(u, v, d) / d[mesafe] for u, v, d in G.edges(data=True) if d[mesafe] > 0]
    return min(oranlar)


def oklid_sezgisel(G, hedef, oran):
    """h(v) = oran * düzlemde (x, y metre) kuş uçuşu mesafe(v, hedef)."""
    hx, hy = G.nodes[hedef]["x"], G.nodes[hedef]["y"]

    def h(v):
        return oran * math.hypot(G.nodes[v]["x"] - hx, G.nodes[v]["y"] - hy)

    return h


def tutarli_mi(G, agirlik, sezgisel, hedef):
    """h(hedef)=0 ve her kenarda h(u) <= w(u,v) + h(v) mi?"""
    w = _agirlik_fonksiyonu(agirlik)
    if abs(sezgisel(hedef)) > TOLERANS:
        return False
    return all(sezgisel(u) <= w(u, v, d) + sezgisel(v) + TOLERANS
               for u, v, d in G.edges(data=True))
