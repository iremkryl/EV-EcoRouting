"""Gerçek ağda rota motorunu bağımsız referanslarla (Bellman-Ford, NetworkX Dijkstra) doğrular.
Yalnızca maliyet eşitliği değil: yol geçerliliği, yeniden hesaplanan maliyet tutarlılığı,
negatif çevrim, negatif kenarlı optimal yollar, eşit maliyetli farklı yollar ve (ayrıca,
POSTERIORI) SoC uygulanabilirliği kontrol edilir. SoC kontrolü OPTİMİZASYONU DEĞİŞTİRMEZ."""
from __future__ import annotations

import math
import random
import time
from collections import Counter

import networkx as nx

from evroute.rota_motoru import RotaMotoru, yol_gecerli_mi, yol_maliyeti
from evroute.soc_simulasyonu import yol_soc_simulasyonu
from evroute.yol_algoritmalari import NegatifCevrimHatasi, bellman_ford_mesafeleri, dijkstra


def _esit(a, b, tol_j):
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=tol_j)


def oracle_dogrulama(G, motor: RotaMotoru, n_kaynak=5, n_hedef=20, tohum=0,
                     soc_baslangic=1.0, soc_rezerv=0.15, tolerans_j=1e-6) -> dict:
    rng = random.Random(tohum)
    scc = max(nx.strongly_connected_components(G), key=len)
    adaylar = sorted(scc, key=str)
    n_kaynak = min(n_kaynak, len(adaylar))
    kaynaklar = rng.sample(adaylar, n_kaynak)
    s_ = Counter()
    ms = {"astar": 0.0, "dij": 0.0, "plain": 0.0}
    ziyaret = {"astar": 0, "dij": 0, "plain": 0}
    fazla_j = []
    soc_kayip_j = 0.0
    for s in kaynaklar:
        try:
            bf, _ = bellman_ford_mesafeleri(G, s, "batarya_j")
        except NegatifCevrimHatasi:
            s_["negatif_cevrim_kaynak"] += 1
            continue
        sure_ref = nx.single_source_dijkstra_path_length(G, s, weight="sure_s")
        uz_ref = nx.single_source_dijkstra_path_length(G, s, weight="uzunluk_m")
        hedefler = rng.sample([x for x in adaylar if x != s], min(n_hedef, len(adaylar) - 1))
        for t in hedefler:
            s_["n_cift"] += 1
            ref = bf[t]
            t0 = time.perf_counter(); ra = motor.en_ekonomik(s, t); ms["astar"] += (time.perf_counter() - t0) * 1e3
            t0 = time.perf_counter(); rd = motor.en_ekonomik_dijkstra(s, t); ms["dij"] += (time.perf_counter() - t0) * 1e3
            t0 = time.perf_counter(); rp = dijkstra(G, s, t, "batarya_j", negatif_kontrolu=False); ms["plain"] += (time.perf_counter() - t0) * 1e3
            ziyaret["astar"] += ra.ziyaret_edilen
            ziyaret["dij"] += rd.ziyaret_edilen
            ziyaret["plain"] += rp.ziyaret_edilen
            for ad, r in (("astar", ra), ("dij", rd)):
                s_[f"enerji_{ad}_maliyet_esit"] += _esit(r.maliyet, ref, tolerans_j)
                s_[f"enerji_{ad}_yol_gecerli"] += yol_gecerli_mi(G, r.yol, s, t)
                s_[f"enerji_{ad}_maliyet_tutarli"] += _esit(yol_maliyeti(G, r.yol, "batarya_j"),
                                                            r.maliyet, tolerans_j)
            if ra.yol != rd.yol and _esit(ra.maliyet, rd.maliyet, tolerans_j):
                s_["esit_maliyetli_farkli_yol"] += 1
            gercek_plain = yol_maliyeti(G, rp.yol, "batarya_j")
            if gercek_plain > ref + max(tolerans_j, 1e-9 * abs(ref)):
                s_["duz_dijkstra_yanlis"] += 1
                fazla_j.append(gercek_plain - ref)
            enj = [G[u][v]["batarya_j"] for u, v in zip(rd.yol[:-1], rd.yol[1:])]
            n_neg = sum(1 for e in enj if e < 0)
            s_["optimal_yol_negatif_kenarli"] += n_neg > 0
            s_["optimal_yol_negatif_kenar_toplam"] += n_neg
            sim = yol_soc_simulasyonu(enj, soc_baslangic, motor.arac.kullanilabilir_kapasite_kwh,
                                      soc_rezerv)
            s_["soc_aposteriori_ihlal"] += not sim.uygulanabilir
            s_["soc_aposteriori_doyma_kayipli"] += sim.doyma_kaybi_j > 0
            soc_kayip_j += sim.doyma_kaybi_j
            for ad, r, ref_d in (("hizli", motor.en_hizli(s, t), sure_ref[t]),
                                 ("kisa", motor.en_kisa(s, t), uz_ref[t])):
                oz = "sure_s" if ad == "hizli" else "uzunluk_m"
                s_[f"{ad}_maliyet_esit"] += _esit(r.maliyet, ref_d, tolerans_j)
                s_[f"{ad}_yol_gecerli"] += yol_gecerli_mi(G, r.yol, s, t)
                s_[f"{ad}_maliyet_tutarli"] += _esit(yol_maliyeti(G, r.yol, oz), r.maliyet,
                                                     tolerans_j)
    n = s_["n_cift"]
    sonuc = dict(s_)
    sonuc.update({
        "optimizasyon_turu": "TOPLAMSAL (doyma/rezerv yok); SoC yalnizca aposteriori kontrol",
        "n_kaynak": n_kaynak, "n_hedef_basina": n_hedef, "tohum": tohum,
        "scc_dugum_payi": len(scc) / G.number_of_nodes(),
        "ort_ziyaret_astar": ziyaret["astar"] / n if n else None,
        "ort_ziyaret_potansiyelli_dijkstra": ziyaret["dij"] / n if n else None,
        "ort_ziyaret_duz_dijkstra": ziyaret["plain"] / n if n else None,
        "ort_ms_astar": ms["astar"] / n if n else None,
        "ort_ms_potansiyelli_dijkstra": ms["dij"] / n if n else None,
        "duz_dijkstra_ort_fazla_j": (sum(fazla_j) / len(fazla_j)) if fazla_j else 0.0,
        "soc_aposteriori_toplam_doyma_kaybi_j": soc_kayip_j,
        "soc_baslangic": soc_baslangic, "soc_rezerv": soc_rezerv,
    })
    zorunlu = ["enerji_astar_maliyet_esit", "enerji_astar_yol_gecerli", "enerji_astar_maliyet_tutarli",
               "enerji_dij_maliyet_esit", "enerji_dij_yol_gecerli", "enerji_dij_maliyet_tutarli",
               "hizli_maliyet_esit", "hizli_yol_gecerli", "hizli_maliyet_tutarli",
               "kisa_maliyet_esit", "kisa_yol_gecerli", "kisa_maliyet_tutarli"]
    sonuc["kabul"] = bool(n > 0 and s_["negatif_cevrim_kaynak"] == 0
                          and all(s_[k] == n for k in zorunlu))
    return sonuc
