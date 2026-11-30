import copy

import networkx as nx
import numpy as np
import pytest

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.rota_dayanikliligi import (deney_olcegi, referanslari_hazirla,
                                        secilen_ve_optimal_karsilastir,
                                        tek_senaryo, yeryuzu_hatasi_uret)


def _iki_rota():
    """Kısa yol doğru optimal, uzun yol tahmin sonucunda yanlış seçilmiş olsun."""
    G = nx.DiGraph()
    for n in range(4):
        G.add_node(n, yukseklik_m=30.0)
    for u, v, L in ((0, 1, 100.0), (1, 3, 100.0),
                    (0, 2, 150.0), (2, 3, 150.0)):
        G.add_edge(u, v, uzunluk_m=L, hiz_kmh=30.0,
                   batarya_j=L * 120.0, sure_s=L / (30 / 3.6))
    return G


def test_ozdes_yolun_pismanligi_sifir():
    G = _iki_rota()
    r = secilen_ve_optimal_karsilastir(G, G, [0, 1, 3], [0, 1, 3], [0, 1, 3])
    assert r["ayni_eko_yol"]
    assert r["pisman_j"] == 0
    assert r["pisman_norm"] == 0
    assert r["tasarruf_hata_norm"] == pytest.approx(0)
    assert r["tasarruf_hata_pp"] == pytest.approx(0)


def test_yanlis_yolun_pismanligi_pozitif():
    G = _iki_rota()
    H = copy.deepcopy(G)
    H[0][2]["batarya_j"] = 100.0
    H[2][3]["batarya_j"] = 100.0
    r = secilen_ve_optimal_karsilastir(H, G, [0, 2, 3], [0, 1, 3], [0, 1, 3])
    assert r["pisman_wh"] == pytest.approx(12000 / 3600)
    assert r["pisman_norm"] > 0
    assert r["dugum_yogunlugu_farki"] < 0
    assert r["tasarruf_hata_norm"] > 0


def test_kucuk_enerjide_yuzde_hata_tanimsiz_ama_norm_var():
    G = _iki_rota()
    H = copy.deepcopy(G)
    H[0][1]["batarya_j"] = -1e3
    H[1][3]["batarya_j"] = -1e3
    r = secilen_ve_optimal_karsilastir(H, G, [0, 1, 3], [0, 1, 3], [0, 1, 3])
    assert r["tasarruf_hata_pp"] is None
    assert r["tasarruf_hata_norm"] == pytest.approx(0)


def test_farkli_od_reddedilir():
    G = _iki_rota()
    with pytest.raises(ValueError, match="Aynı OD"):
        secilen_ve_optimal_karsilastir(G, G, [0, 2, 3], [0, 1], [0, 1, 3])


def test_senaryo_ozeti_eksik_yuzdeleri_sifir_saymaz():
    G = _iki_rota()
    r1 = secilen_ve_optimal_karsilastir(G, G, [0, 1, 3], [0, 1, 3], [0, 1, 3])
    r2 = dict(r1, tasarruf_hata_pp=None, pisman_norm=0.1)
    oz = deney_olcegi([r1, r2])
    assert oz["n_od"] == 2
    assert oz["n_tasarruf_yuzde_gecerli"] == 1
    assert oz["pisman_norm_medyan"] == pytest.approx(.05)
    assert oz["tasarruf_hata_pp_medyan"] == pytest.approx(0)
    with pytest.raises(ValueError):
        deney_olcegi([])


def _izgara(n=6):
    G = nx.DiGraph()
    lat0, lon0 = 41.0, 29.0
    for i in range(n):
        for j in range(n):
            x = 100.0 * j
            y = 100.0 * i
            G.add_node((i, j), boylam=lon0 + x / (111320.0 * np.cos(np.radians(lat0))),
                       enlem=lat0 + y / 111132.0, x=x, y=y)
    for i in range(n):
        for j in range(n):
            for di, dj in ((1, 0), (0, 1)):
                if (i + di, j + dj) not in G:
                    continue
                a, b = (i, j), (i + di, j + dj)
                for u, v in ((a, b), (b, a)):
                    G.add_edge(u, v, uzunluk_m=100.0, highway="residential",
                               maxspeed=None, oklid_m=100.0, tunnel=False, bridge=False)
    return G


def test_entegre_pilot_gurultusuz_ve_gurultulu():
    G = _izgara()
    G_dogru, sinir, lon0, lat0, od = referanslari_hazirla(G, tohum=3, n_cift=5,
                                                           min_uzunluk_m=200.0)
    assert len(od) == 5
    d0 = yeryuzu_hatasi_uret(sinir, lon0, lat0, 0, 30, tohum=3)
    o0, _ = tek_senaryo(G, G_dogru, od, d0, 0, lat0)
    assert o0["n_od"] == 5
    assert o0["pisman_norm_medyan"] >= 0
    assert o0["pisman_norm_p90"] < .02
    d3 = yeryuzu_hatasi_uret(sinir, lon0, lat0, 3, 30, tohum=3)
    o3, _ = tek_senaryo(G, G_dogru, od, d3, 30, lat0)
    assert o3["n_od"] == 5
    assert o3["pisman_norm_p90"] >= 0


def test_sifir_gurultude_bina_yok():
    G = _izgara()
    _, bounds, lon0, lat0, _ = referanslari_hazirla(G, 1, 2, 200)
    a = yeryuzu_hatasi_uret(bounds, lon0, lat0, 0, 15, 9, bina_orani=1)
    b = yeryuzu_hatasi_uret(bounds, lon0, lat0, 0, 15, 9, bina_orani=0)
    np.testing.assert_allclose(a.z, b.z)
