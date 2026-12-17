"""P2.1: önceki üç rota ile gerçek SoC aramasının entegrasyon testi."""
import ast
from pathlib import Path

import networkx as nx
import pytest

from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi

ROOT = Path(__file__).resolve().parents[1]


def ornek_graf():
    G = nx.DiGraph()
    for n, x, y, h in (('s', 0, 0, 0), ('a', 1000, 100, 120),
                       ('b', 1000, -100, 0), ('t', 2000, 0, 0)):
        G.add_node(n, x=float(x), y=float(y), yukseklik_m=float(h),
                   boylam=29.0 + x * 1e-6, enlem=41.0 + y * 1e-6)
    for u, v in (('s', 'a'), ('a', 't'), ('s', 'b'), ('b', 't')):
        dh = G.nodes[v]['yukseklik_m'] - G.nodes[u]['yukseklik_m']
        e = kenar_enerjisi(1000., dh, 30 / 3.6, REFERANS_ARAC)
        G.add_edge(u, v, batarya_j=e.batarya_j, uzunluk_m=1000., sure_s=e.sure_s,
                   hiz_kmh=30., dh_m=dh,
                   oklid_m=1010.)
    return G


def test_uc_rota_ve_soc_en_iyi_karsilastirmasi():
    from scripts.p2_1_soc_rota_dogrula import calistir
    rapor = calistir(G=ornek_graf(), kaynak='s', hedef='t',
                     soc=25, rezerv=20, kapasite=50)
    assert set(rapor['temel_rotalar']) == {'hizli', 'kisa', 'eko'}
    assert rapor['soc_farkinda_rota']['durum'] == 'UYGUN'
    assert rapor['soc_farkinda_rota']['varis_soc_yuzde'] <= 25
    assert rapor['soc_farkinda_rota']['varis_soc_yuzde'] >= 20


def test_eski_soc_yuzde_ile_yeni_yuzde_kesin_ayri():
    from scripts.p2_1_soc_rota_dogrula import calistir
    rapor = calistir(G=ornek_graf(), kaynak='s', hedef='t',
                     soc=50, rezerv=20, kapasite=50)
    assert rapor['soc_farkinda_rota']['varis_soc_yuzde'] > 40
    assert rapor['soc_farkinda_rota']['varis_soc_yuzde'] < 50


def test_script_syntax_ve_argumani():
    p = ROOT / 'scripts' / 'p2_1_soc_rota_dogrula.py'
    text = p.read_text(encoding='utf-8')
    ast.parse(text)
    assert '--ornek' in text and '--etiket' in text
