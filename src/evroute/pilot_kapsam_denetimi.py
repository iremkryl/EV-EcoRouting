"""Dört pilot ilçe için graf varlığı ve model-içi kalite kontrolü.

Ölçülmüş enerji, gerçek trafik veya saha doğrulaması iddiası taşımaz.
"""
from __future__ import annotations

import math
from pathlib import Path

ILCELER = ('uskudar', 'kadikoy', 'besiktas', 'kartal')
ETIKETLER = {'uskudar': 'Üsküdar', 'kadikoy': 'Kadıköy',
             'besiktas': 'Beşiktaş', 'kartal': 'Kartal'}
SIGMALAR = (0, 30, 45)


def veri_durumu(root: Path, ilce: str) -> dict:
    if ilce not in ILCELER:
        raise ValueError('Bilinmeyen pilot ilçe')
    root = Path(root)
    gereken = [root / 'data' / 'raw' / f'{ilce}_yol_agi.graphml']
    gereken.extend(root / 'data' / 'processed' / f'{ilce}_enerji_dem{s}.pkl'
                   for s in SIGMALAR)
    eksik = [str(p.relative_to(root)).replace('\\', '/') for p in gereken if not p.is_file()]
    yuksek = root / 'data' / 'processed' / f'{ilce}_yuksek.pkl'
    komut = (f'python scripts\\gercek_enerji_grafi_olustur.py --ad {ilce}'
             if yuksek.is_file() else
             f'Önce data/processed/{ilce}_yuksek.pkl veri hazırlığı doğrulanmalı.')
    return {'ilce': ilce, 'dosya_hazir': not eksik, 'eksik': eksik,
            'veri_hazirlama': komut if eksik else None}


def graf_ozeti(G) -> dict:
    import networkx as nx
    if not isinstance(G, nx.DiGraph) or G.is_multigraph() or not G.number_of_nodes():
        raise ValueError('Yönlü, boş olmayan DiGraph gerekli')
    if not G.number_of_edges():
        raise ValueError('Graf kenarsız')
    scc = max(nx.strongly_connected_components(G), key=len)
    eksik = 0
    negatif = 0
    dik = 0
    en_dik = 0.0
    for _, _, d in G.edges(data=True):
        try:
            L = float(d['uzunluk_m'])
            dh = float(d['dh_m'])
            e = float(d['batarya_j'])
            time = float(d['sure_s'])
            speed = float(d['hiz_kmh'])
        except (KeyError, TypeError, ValueError):
            eksik += 1
            continue
        if not all(math.isfinite(x) for x in (L,dh,e,time,speed)) or min(L,time,speed) <= 0:
            eksik += 1
            continue
        negatif += e < 0
        grade = 100 * abs(dh) / L
        dik += grade >= 25
        en_dik = max(en_dik, grade)
    return {'dugum': G.number_of_nodes(), 'kenar': G.number_of_edges(),
            'en_buyuk_scc_dugum': len(scc),
            'scc_payi': round(len(scc)/G.number_of_nodes(), 6),
            'negatif_enerji_kenari': negatif, 'eksik_veya_gecersiz_kenar': eksik,
            'yuzde25_ustu_egim_kenari': dik,
            'en_buyuk_mutlak_egim_yuzde': round(en_dik, 3)}


def topoloji_ayni(G, H) -> bool:
    return G.number_of_nodes() == H.number_of_nodes() and set(G.nodes) == set(H.nodes) and set(G.edges) == set(H.edges)
