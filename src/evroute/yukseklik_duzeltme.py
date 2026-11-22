"""D4b: tünel/köprü çapa interpolasyonu. D4c: ağ boyunca Gauss yumuşatma.
İkisi de YALNIZCA DÜĞÜM YÜKSEKLİKLERİNİ değiştirir; böylece potansiyel yapısı
(pi = m*g*h) ve c' >= 0 teoremi korunur. Ham yükseklik 'yukseklik_ham_m' olarak saklanır."""
from __future__ import annotations

import math
from collections import Counter

import networkx as nx


def ham_yuksekligi_sakla(G):
    for _, d in G.nodes(data=True):
        d.setdefault("yukseklik_ham_m", d["yukseklik_m"])


def _isaretli(d, tunel, kopru) -> bool:
    return bool((tunel and d.get("tunnel")) or (kopru and d.get("bridge")))


def capa_interpolasyonu(G, tunel: bool = True, kopru: bool = False) -> list:
    """İşaretli kenar bileşenlerinin İÇ düğümlerinin yüksekliğini, çapalar arasında yol
    uzunluğuna göre doğrusal interpolasyonla değiştirir. Durumlar:
      'islendi'                     : en az bir iç düğüm vardı ve işlendi
      'ic_dugum_yok'                : yol biçimli ama iç düğüm yok (HİÇBİR ŞEY DEĞİŞMEDİ)
      'atlandi: yol bicimli degil'  : dallanmış bileşen
      'atlandi: uclar capa degil'
    Değişen iç düğümler 'kilitli' işaretlenir (yumuşatmada değişmez)."""
    ham_yuksekligi_sakla(G)
    H = nx.Graph()
    for u, v, d in G.edges(data=True):
        if _isaretli(d, tunel, kopru):
            L = d["uzunluk_m"]
            if H.has_edge(u, v):
                H[u][v]["l"] = min(H[u][v]["l"], L)
            else:
                H.add_edge(u, v, l=L)

    def capa_mi(x):
        return (any(not _isaretli(G[x][y], tunel, kopru) for y in G.successors(x))
                or any(not _isaretli(G[y][x], tunel, kopru) for y in G.predecessors(x)))

    rapor = []
    for bilesen in nx.connected_components(H):
        sub = H.subgraph(bilesen)
        n = len(bilesen)
        kayit = {"n_dugum": n, "n_kenar": sub.number_of_edges(), "n_ic_dugum": 0,
                 "n_degisen_dugum": 0, "max_sapma_m": 0.0}
        uclar = [x for x in bilesen if sub.degree(x) == 1]
        yol_mu = (n >= 2 and sub.number_of_edges() == n - 1 and len(uclar) == 2
                  and all(sub.degree(x) <= 2 for x in bilesen))
        if not yol_mu:
            kayit["durum"] = "atlandi: yol bicimli degil"
            rapor.append(kayit)
            continue
        yol = nx.shortest_path(sub, uclar[0], uclar[1])
        if not (capa_mi(yol[0]) and capa_mi(yol[-1])):
            kayit["durum"] = "atlandi: uclar capa degil"
            rapor.append(kayit)
            continue
        cum = [0.0]
        for a, b in zip(yol[:-1], yol[1:]):
            cum.append(cum[-1] + sub[a][b]["l"])
        capa_idx = [i for i, x in enumerate(yol) if capa_mi(x)]
        kayit["n_ic_dugum"] = len(yol) - len(capa_idx)
        kayit["uzunluk_m"] = cum[-1]
        if kayit["n_ic_dugum"] == 0:
            kayit["durum"] = "ic_dugum_yok"
            rapor.append(kayit)
            continue
        for i0, i1 in zip(capa_idx[:-1], capa_idx[1:]):
            if i1 - i0 < 2:
                continue
            span = cum[i1] - cum[i0]
            if span <= 0:
                continue
            ha = G.nodes[yol[i0]]["yukseklik_m"]
            hb = G.nodes[yol[i1]]["yukseklik_m"]
            for k in range(i0 + 1, i1):
                t = (cum[k] - cum[i0]) / span
                yeni = ha + t * (hb - ha)
                eski = G.nodes[yol[k]]["yukseklik_m"]
                fark = abs(eski - yeni)
                if fark > 1e-9:
                    kayit["n_degisen_dugum"] += 1
                kayit["max_sapma_m"] = max(kayit["max_sapma_m"], fark)
                G.nodes[yol[k]]["yukseklik_m"] = yeni
                G.nodes[yol[k]]["kilitli"] = True
        kayit["durum"] = "islendi"
        kayit["h_bas"] = G.nodes[yol[0]]["yukseklik_m"]
        kayit["h_son"] = G.nodes[yol[-1]]["yukseklik_m"]
        rapor.append(kayit)
    return rapor


def agda_gauss_yumusat(G, sigma_m: float, kutle_agirlikli: bool = False):
    """Her düğümün yeni yüksekliği, AĞ MESAFESİ (yönsüz, uzunluk_m) 3*sigma içindeki düğümlerin
    Gauss ağırlıklı ortalamasıdır. 'kilitli' düğümler değişmez. Yeni değerler eski değerlerden
    hesaplanır (sıra bağımsız). kutle_agirlikli=True: her düğümün ağırlığı ayrıca 'kütlesi' ile
    (bitişik kenar uzunluklarının yarısı) çarpılır; düğüm yoğunluğu yanlılığını azaltır.
    sigma_m <= 0: hiçbir şey yapmaz."""
    if sigma_m <= 0:
        return G
    U = G.to_undirected()
    h0 = {n: d["yukseklik_m"] for n, d in G.nodes(data=True)}
    kutle = {}
    if kutle_agirlikli:
        for n in U.nodes:
            kutle[n] = max(0.5 * sum(d["uzunluk_m"] for _, _, d in U.edges(n, data=True)), 1e-9)
    yeni = {}
    for n, d in G.nodes(data=True):
        if d.get("kilitli"):
            yeni[n] = h0[n]
            continue
        mesafe = nx.single_source_dijkstra_path_length(U, n, cutoff=3.0 * sigma_m,
                                                       weight="uzunluk_m")
        w = {m: math.exp(-0.5 * (dist / sigma_m) ** 2) * (kutle[m] if kutle_agirlikli else 1.0)
             for m, dist in mesafe.items()}
        yeni[n] = sum(w[m] * h0[m] for m in w) / sum(w.values())
    for n, h in yeni.items():
        G.nodes[n]["yukseklik_m"] = h
    return G


def capa_ozeti(rapor: list) -> dict:
    sayac = Counter()
    for k in rapor:
        sayac[k["durum"].split(":")[0]] += 1
    return {
        "n_bilesen": len(rapor),
        "durumlar": dict(sayac),
        "n_ic_dugum_toplam": int(sum(k.get("n_ic_dugum", 0) for k in rapor)),
        "n_degisen_dugum_toplam": int(sum(k.get("n_degisen_dugum", 0) for k in rapor)),
        "max_sapma_m": float(max([k.get("max_sapma_m", 0.0) for k in rapor], default=0.0)),
        "kenar_sayisi_dagilimi": dict(Counter(k.get("n_kenar", 0) for k in rapor)),
    }
