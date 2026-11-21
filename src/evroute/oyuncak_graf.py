"""Mekanizma gösterimi için küçük sentetik graf (İstanbul verisi DEĞİL)."""
from __future__ import annotations

import networkx as nx

from evroute.enerji_modeli import (REFERANS_ARAC, YERCEKIMI, indirgenmis_maliyet_j,
                                   kenar_enerjisi)


def _yol_ekle(G, u, v, uzunluk_m, hiz_kmh, arac):
    hiz = hiz_kmh / 3.6
    for a, b in ((u, v), (v, u)):
        dh = G.nodes[b]["yukseklik_m"] - G.nodes[a]["yukseklik_m"]
        e = kenar_enerjisi(uzunluk_m, dh, hiz, arac)
        G.add_edge(a, b, uzunluk_m=uzunluk_m, hiz_kmh=hiz_kmh, dh_m=dh,
                   sure_s=e.sure_s, batarya_j=e.batarya_j,
                   indirgenmis_j=indirgenmis_maliyet_j(e, dh, arac))


def oyuncak_graf_olustur(tepe_dh_m: float = 90.0, arac=REFERANS_ARAC) -> nx.DiGraph:
    """S ile T arasında üç ayrık koridor: tepe (kısa, dik), düz (uzun, hızlı), orta."""
    G = nx.DiGraph()
    yukseklikler = {"S": 20.0, "T": 20.0, "TEPE": 20.0 + tepe_dh_m,
                    "D1": 20.0, "D2": 20.0, "ORTA": 50.0}
    for ad, h in yukseklikler.items():
        G.add_node(ad, yukseklik_m=h)
    _yol_ekle(G, "S", "TEPE", 800.0, 35.0, arac)
    _yol_ekle(G, "TEPE", "T", 800.0, 35.0, arac)
    _yol_ekle(G, "S", "D1", 1000.0, 60.0, arac)
    _yol_ekle(G, "D1", "D2", 1000.0, 60.0, arac)
    _yol_ekle(G, "D2", "T", 1000.0, 60.0, arac)
    _yol_ekle(G, "S", "ORTA", 1200.0, 40.0, arac)
    _yol_ekle(G, "ORTA", "T", 1200.0, 40.0, arac)
    return G


def yol_ozeti(G: nx.DiGraph, yol: list) -> dict:
    kenarlar = [G[u][v] for u, v in zip(yol[:-1], yol[1:])]
    return {
        "yol": list(yol),
        "mesafe_m": sum(k["uzunluk_m"] for k in kenarlar),
        "sure_s": sum(k["sure_s"] for k in kenarlar),
        "batarya_j": sum(k["batarya_j"] for k in kenarlar),
        "kenar_enerjileri_j": [k["batarya_j"] for k in kenarlar],
    }
