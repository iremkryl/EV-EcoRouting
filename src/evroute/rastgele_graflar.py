"""Doğrulama için tohumlu (tekrarlanabilir) rastgele graflar. İstanbul verisi DEĞİLDİR."""
from __future__ import annotations

import math
import random

import networkx as nx

from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi


def rastgele_potansiyel_grafi(n: int, kenar_olasiligi: float, tohum: int):
    """Negatif kenarlı ama negatif çevrimsiz DiGraph. w(u,v) = w'(u,v) + pi(v) - pi(u),
    w' >= 0. Döndürür: (G, pi). Kenar özniteliği: 'w'. 0 -> n-1 yolu garantilidir."""
    rng = random.Random(tohum)
    pi = {i: rng.uniform(-10.0, 10.0) for i in range(n)}
    G = nx.DiGraph()
    G.add_nodes_from(range(n))

    def ekle(u, v):
        G.add_edge(u, v, w=rng.uniform(0.0, 5.0) + pi[v] - pi[u])

    for i in range(n - 1):
        ekle(i, i + 1)
    for u in range(n):
        for v in range(n):
            if u != v and not G.has_edge(u, v) and rng.random() < kenar_olasiligi:
                ekle(u, v)
    return G, pi


def _oklid(G, a, b):
    return math.hypot(G.nodes[a]["x"] - G.nodes[b]["x"], G.nodes[a]["y"] - G.nodes[b]["y"])


def rastgele_enerji_grafi(n: int, tohum: int, arac=REFERANS_ARAC,
                          alan_m: float = 3000.0, komsu_sayisi: int = 3):
    """Düzlemde rastgele geometrik graf; yükseklik düğüm özniteliği (yumuşak tepe + gürültü);
    kenarlar iki yönlü; enerji L1 modelinden. Güçlü bağlıdır."""
    rng = random.Random(tohum)
    G = nx.DiGraph()
    for i in range(n):
        x = rng.uniform(0.0, alan_m)
        y = rng.uniform(0.0, alan_m)
        h = 100.0 + 60.0 * math.sin(x / 800.0) * math.cos(y / 1000.0) + rng.uniform(-3.0, 3.0)
        G.add_node(i, x=x, y=y, yukseklik_m=h)
    cift = set()
    sirali = sorted(range(n), key=lambda i: G.nodes[i]["x"])
    for a, b in zip(sirali[:-1], sirali[1:]):
        cift.add((min(a, b), max(a, b)))
    for i in range(n):
        yakinlar = sorted((j for j in range(n) if j != i), key=lambda j: _oklid(G, i, j))
        for j in yakinlar[:komsu_sayisi]:
            cift.add((min(i, j), max(i, j)))
    for a, b in sorted(cift):
        d = _oklid(G, a, b)
        L = d * rng.uniform(1.0, 1.3)
        hiz_kmh = rng.choice((30.0, 50.0, 70.0))
        for u, v in ((a, b), (b, a)):
            dh = G.nodes[v]["yukseklik_m"] - G.nodes[u]["yukseklik_m"]
            e = kenar_enerjisi(L, dh, hiz_kmh / 3.6, arac)
            G.add_edge(u, v, oklid_m=d, uzunluk_m=L, hiz_kmh=hiz_kmh, dh_m=dh,
                       sure_s=e.sure_s, batarya_j=e.batarya_j)
    return G
