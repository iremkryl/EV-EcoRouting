"""Gerçek (DiGraph) ağa hız, süre ve L1 batarya enerjisi özniteliklerini ekler.
Ön koşul: kenarlarda 'uzunluk_m', 'dh_m', 'highway', 'maxspeed'; düğümlerde yükseklik."""
from __future__ import annotations

from collections import Counter

import numpy as np

from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi
from evroute.hiz_tablosu import hiz_belirle


def enerji_ozniteliklerini_ekle(G, arac=REFERANS_ARAC, hiz_carpani: float = 1.0):
    if hiz_carpani <= 0:
        raise ValueError("hiz_carpani > 0 olmalı")
    sayac = Counter()
    for _, _, d in G.edges(data=True):
        hiz, kaynak = hiz_belirle(d)
        hiz *= hiz_carpani
        e = kenar_enerjisi(d["uzunluk_m"], d["dh_m"], hiz / 3.6, arac)
        d["hiz_kmh"] = hiz
        d["hiz_kaynagi"] = kaynak
        d["sure_s"] = e.sure_s
        d["batarya_j"] = e.batarya_j
        sayac[kaynak] += 1
    G.graph["hiz_kaynagi_sayilari"] = dict(sayac)
    G.graph["arac"] = arac.ad
    G.graph["hiz_carpani"] = hiz_carpani
    return G


def enerji_grafi_ozeti(G) -> dict:
    n = G.number_of_edges()
    hiz = np.array([d["hiz_kmh"] for _, _, d in G.edges(data=True)])
    bat = np.array([d["batarya_j"] for _, _, d in G.edges(data=True)])
    L = np.array([d["uzunluk_m"] for _, _, d in G.edges(data=True)])
    sayac = G.graph.get("hiz_kaynagi_sayilari", {})
    return {
        "n_kenar": n,
        "toplam_km": float(L.sum() / 1000.0),
        "hiz_kaynagi_payi": {k: v / n for k, v in sayac.items()},
        "hiz_medyan_kmh": float(np.median(hiz)),
        "pay_negatif_enerjili": float((bat < 0).mean()),
        "arac": G.graph.get("arac"),
        "hiz_carpani": G.graph.get("hiz_carpani"),
    }
