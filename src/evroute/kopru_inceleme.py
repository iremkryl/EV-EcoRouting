"""Tünel/köprü bileşenlerinin konumsal incelemesi (grafı değiştirmez)."""
from __future__ import annotations

import networkx as nx
import numpy as np

from evroute.yukseklik_duzeltme import _isaretli


def isaretli_bilesenler(G, tunel: bool = True, kopru: bool = True) -> list:
    H = nx.Graph()
    for u, v, d in G.edges(data=True):
        if _isaretli(d, tunel, kopru):
            H.add_edge(u, v)
    return [sorted(c, key=str) for c in nx.connected_components(H)]


def capa_dugumleri(G, dugumler, tunel: bool = True, kopru: bool = True) -> list:
    capalar = []
    for x in dugumler:
        if (any(not _isaretli(G[x][y], tunel, kopru) for y in G.successors(x))
                or any(not _isaretli(G[y][x], tunel, kopru) for y in G.predecessors(x))):
            capalar.append(x)
    return capalar


def akor_sapmasi(G, u, v, dem, n: int = 7):
    """u->v DÜZ DOĞRUSU (geometri yok) boyunca n iç noktada DEM yüksekliği ile uç yüksekliklerinin
    doğrusal interpolasyonu arasındaki fark (m). En büyük MUTLAK farkı işaretiyle döndürür.
    Negatif: DEM, doğrusal interpolasyonun ALTINDA (vadi/tabliye yok); pozitif: ÜSTÜNDE (tepe)."""
    t = np.linspace(0.0, 1.0, n + 2)[1:-1]
    lu, au = G.nodes[u]["boylam"], G.nodes[u]["enlem"]
    lv, av = G.nodes[v]["boylam"], G.nodes[v]["enlem"]
    z = dem.ornekle(lu + t * (lv - lu), au + t * (av - au))
    hu, hv = G.nodes[u]["yukseklik_m"], G.nodes[v]["yukseklik_m"]
    fark = z - (hu + t * (hv - hu))
    ok = np.isfinite(fark)
    if not ok.any():
        return None
    f = fark[ok]
    return float(f[int(np.argmax(np.abs(f)))])


def osm_baglantisi(enlem: float, boylam: float) -> str:
    return (f"https://www.openstreetmap.org/?mlat={enlem:.6f}&mlon={boylam:.6f}"
            f"#map=18/{enlem:.6f}/{boylam:.6f}")


def bilesen_raporu(G, dugumler, dem, tunel: bool = True, kopru: bool = True) -> dict:
    ds = set(dugumler)
    kenarlar = [(u, v, d) for u, v, d in G.edges(data=True)
                if u in ds and v in ds and _isaretli(d, tunel, kopru)]
    tekil = {}                      # yönsüz çift başına bir kenar (iki yön tekrar sayılmaz)
    for u, v, d in kenarlar:
        tekil.setdefault(frozenset((u, v)), (u, v, d))
    sapmalar = []
    for u, v, _ in tekil.values():
        s = akor_sapmasi(G, u, v, dem)
        if s is not None:
            sapmalar.append(s)
    enlem = float(np.mean([G.nodes[x]["enlem"] for x in ds]))
    boylam = float(np.mean([G.nodes[x]["boylam"] for x in ds]))
    ham = {str(x): G.nodes[x].get("yukseklik_ham_m", G.nodes[x]["yukseklik_m"]) for x in dugumler}
    return {
        "n_dugum": len(ds), "n_kenar": len(tekil), "n_yonlu_kenar": len(kenarlar),
        "toplam_uzunluk_m": float(sum(d["uzunluk_m"] for _, _, d in tekil.values())),
        "tunel": any(d.get("tunnel") for _, _, d in tekil.values()),
        "kopru": any(d.get("bridge") for _, _, d in tekil.values()),
        "capalar": [int(x) if isinstance(x, (int, np.integer)) else str(x)
                    for x in capa_dugumleri(G, dugumler, tunel, kopru)],
        "akor_sapma_max_m": (max(sapmalar, key=abs) if sapmalar else None),
        "ham_yukseklikler_m": ham,
        "enlem": enlem, "boylam": boylam, "osm": osm_baglantisi(enlem, boylam),
    }
