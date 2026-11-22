"""MultiDiGraph -> DiGraph, UTM koordinatları, düğüm yükseklikleri, kenar eğimi, rapor."""
from __future__ import annotations

import math

import networkx as nx
import numpy as np

from evroute.enerji_modeli import REFERANS_ARAC, indirgenmis_maliyet_j, kenar_enerjisi

_FALSY = {"no", "false", "0", ""}


def _ilk(v):
    if isinstance(v, (list, tuple)):
        return str(v[0]) if v else None
    return None if v is None else str(v)


def _var(v) -> bool:
    vals = v if isinstance(v, (list, tuple)) else [v]
    vals = [str(x).strip().lower() for x in vals if x is not None]
    return bool(vals) and not all(x in _FALSY for x in vals)


def cokluyu_tekle(M) -> nx.DiGraph:
    """OSMnx MultiDiGraph -> DiGraph. Paralel kenarlarda EN KISA uzunluklu tutulur;
    kendi kendine döngüler ve sıfır uzunluklu kenarlar atılır (sayaçlar G.graph'ta)."""
    G = nx.DiGraph()
    for n, d in M.nodes(data=True):
        G.add_node(n, boylam=float(d["x"]), enlem=float(d["y"]))
    paralel = dongu = sifir = 0
    for u, v, d in M.edges(data=True):
        if u == v:
            dongu += 1
            continue
        L = float(d["length"])
        if L <= 0:
            sifir += 1
            continue
        if G.has_edge(u, v):
            paralel += 1
            if G[u][v]["uzunluk_m"] <= L:
                continue
        G.add_edge(u, v, uzunluk_m=L, highway=_ilk(d.get("highway")),
                   tunnel=_var(d.get("tunnel")), bridge=_var(d.get("bridge")),
                   maxspeed=d.get("maxspeed"))
    G.graph.update(atilan_paralel_kenar=paralel, atilan_dongu=dongu,
                   atilan_sifir_uzunluk=sifir)
    return G


def utm_ekle(G: nx.DiGraph, epsg: int = 32635) -> nx.DiGraph:
    """Düğümlere metre cinsinden x, y (UTM 35N) ve kenarlara oklid_m ekler."""
    from pyproj import Transformer

    t = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    ids = list(G.nodes)
    lon = np.array([G.nodes[n]["boylam"] for n in ids])
    lat = np.array([G.nodes[n]["enlem"] for n in ids])
    x, y = t.transform(lon, lat)
    for n, xi, yi in zip(ids, x, y):
        G.nodes[n]["x"] = float(xi)
        G.nodes[n]["y"] = float(yi)
    for u, v, d in G.edges(data=True):
        d["oklid_m"] = math.hypot(G.nodes[u]["x"] - G.nodes[v]["x"],
                                  G.nodes[u]["y"] - G.nodes[v]["y"])
    return G


def yukseklik_ekle(G: nx.DiGraph, dem) -> nx.DiGraph:
    ids = list(G.nodes)
    lon = np.array([G.nodes[n]["boylam"] for n in ids])
    lat = np.array([G.nodes[n]["enlem"] for n in ids])
    h = dem.ornekle(lon, lat)
    n_nan = int(np.isnan(h).sum())
    if n_nan:
        raise ValueError(f"{n_nan} düğüm için DEM değeri yok (sınır dışı ya da nodata)")
    for n, hi in zip(ids, h):
        G.nodes[n]["yukseklik_m"] = float(hi)
    return G


def egim_ekle(G: nx.DiGraph) -> nx.DiGraph:
    for u, v, d in G.edges(data=True):
        dh = G.nodes[v]["yukseklik_m"] - G.nodes[u]["yukseklik_m"]
        d["dh_m"] = dh
        d["egim"] = dh / d["uzunluk_m"]
    return G


def egim_raporu(G: nx.DiGraph) -> dict:
    kenarlar = list(G.edges(data=True))
    egim = np.abs(np.array([d["egim"] for _, _, d in kenarlar]))
    L = np.array([d["uzunluk_m"] for _, _, d in kenarlar])
    okl = np.array([d["oklid_m"] for _, _, d in kenarlar])
    h = np.array([d["yukseklik_m"] for _, d in G.nodes(data=True)])
    ozel = np.array([d["tunnel"] or d["bridge"] for _, _, d in kenarlar])

    def pay(esik):
        return float((egim > esik).mean())

    return {
        "n_dugum": G.number_of_nodes(),
        "n_kenar": len(kenarlar),
        "yukseklik_min_m": float(h.min()),
        "yukseklik_max_m": float(h.max()),
        "yukseklik_ort_m": float(h.mean()),
        "mutlak_egim_medyan": float(np.median(egim)),
        "mutlak_egim_p90": float(np.percentile(egim, 90)),
        "mutlak_egim_p99": float(np.percentile(egim, 99)),
        "mutlak_egim_max": float(egim.max()),
        "pay_egim_gt_6": pay(0.06),
        "pay_egim_gt_10": pay(0.10),
        "pay_egim_gt_15": pay(0.15),
        "pay_egim_gt_25": pay(0.25),
        "kenar_uzunluk_medyan_m": float(np.median(L)),
        "kenar_uzunluk_p10_m": float(np.percentile(L, 10)),
        "pay_kenar_lt_30m": float((L < 30.0).mean()),
        "n_tunel_kenar": int(sum(d["tunnel"] for _, _, d in kenarlar)),
        "n_kopru_kenar": int(sum(d["bridge"] for _, _, d in kenarlar)),
        "pay_tunel_kopru_egim_gt_10": (float((egim[ozel] > 0.10).mean())
                                       if ozel.any() else None),
        "pay_uzunluk_lt_oklid": float((L < okl * (1 - 1e-3)).mean()),
        "atilan_paralel_kenar": G.graph.get("atilan_paralel_kenar"),
        "atilan_dongu": G.graph.get("atilan_dongu"),
        "atilan_sifir_uzunluk": G.graph.get("atilan_sifir_uzunluk"),
    }


def teorem_kontrolu(G: nx.DiGraph, arac=REFERANS_ARAC, hiz_kmh: float = 50.0) -> dict:
    """Aşama B teoremi gerçek veride: tüm kenarlarda c' = c - m*g*dh >= 0 olmalı."""
    hiz = hiz_kmh / 3.6
    min_c = math.inf
    n_neg = 0
    for _, _, d in G.edges(data=True):
        e = kenar_enerjisi(d["uzunluk_m"], d["dh_m"], hiz, arac)
        min_c = min(min_c, indirgenmis_maliyet_j(e, d["dh_m"], arac))
        n_neg += e.batarya_j < 0
    return {"hiz_kmh": hiz_kmh, "min_indirgenmis_j": min_c,
            "n_negatif_enerjili_kenar": int(n_neg),
            "pay_negatif_enerjili_kenar": n_neg / G.number_of_edges()}
