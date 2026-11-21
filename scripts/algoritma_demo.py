"""Aşama C demosu. MEKANİZMA gösterimidir; İstanbul verisi DEĞİLDİR.
Süre (ms) ölçümleri küçük sentetik graflarda anlamsızdır; gerçek karşılaştırma Aşama G'dedir."""
from __future__ import annotations

import csv
import random
import time

import networkx as nx
import pytest

from evroute.dizinler import REPORTS
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.rastgele_graflar import rastgele_enerji_grafi
from evroute.soc_kisitli_yol import soc_kisitli_en_iyi_yol
from evroute.soc_simulasyonu import yol_soc_simulasyonu
from evroute.yol_algoritmalari import (NegatifKenarHatasi, astar, bellman_ford, dijkstra,
                                       en_kucuk_oran, indirgenmis_agirlik, oklid_sezgisel,
                                       potansiyelle_astar, potansiyelle_dijkstra,
                                       yukseklik_potansiyeli)

KUTLE = REFERANS_ARAC.kutle_kg


def bolum_negatif_kenar():
    print("\n== 1) Negatif kenar örneği ==")
    G = nx.DiGraph()
    G.add_edge("S", "A", w=2.0)
    G.add_edge("S", "B", w=3.0)
    G.add_edge("B", "A", w=-2.0)
    G.add_edge("A", "T", w=1.5)
    print("Bellman-Ford      :", bellman_ford(G, "S", "T", "w").maliyet, "(doğru)")
    print("Dijkstra (kontrolsüz):", dijkstra(G, "S", "T", "w", negatif_kontrolu=False).maliyet,
          "(YANLIŞ)")
    try:
        dijkstra(G, "S", "T", "w")
    except NegatifKenarHatasi as e:
        print("Dijkstra (kontrollü) hata verdi:", e)
    pi = {"S": 0.0, "B": 0.0, "A": -2.0, "T": -0.5}
    print("Potansiyelli Dijkstra:", potansiyelle_dijkstra(G, "S", "T", "w", pi).maliyet)


def bolum_karsilastirma():
    print("\n== 2) Algoritma karşılaştırması (n=300 sentetik graf, 40 OD çifti) ==")
    G = rastgele_enerji_grafi(300, 7)
    pi = yukseklik_potansiyeli(G, KUTLE)
    lam_t = en_kucuk_oran(G, "sure_s")
    lam_e = en_kucuk_oran(G, indirgenmis_agirlik("batarya_j", pi))
    rng = random.Random(1)
    ciftler = [tuple(rng.sample(range(300), 2)) for _ in range(40)]
    adlar = ["dijkstra_sure", "astar_sure", "pot_dijkstra_enerji", "pot_astar_enerji"]
    ist = {a: {"ziyaret": [], "ms": []} for a in adlar}
    uyum = True
    for i, (s, t) in enumerate(ciftler):
        kosular = {
            "dijkstra_sure": lambda: dijkstra(G, s, t, "sure_s"),
            "astar_sure": lambda: astar(G, s, t, "sure_s", oklid_sezgisel(G, t, lam_t)),
            "pot_dijkstra_enerji": lambda: potansiyelle_dijkstra(G, s, t, "batarya_j", pi),
            "pot_astar_enerji": lambda: potansiyelle_astar(
                G, s, t, "batarya_j", pi, oklid_sezgisel(G, t, lam_e)),
        }
        sonuc = {}
        for ad, f in kosular.items():
            t0 = time.perf_counter()
            sonuc[ad] = f()
            ist[ad]["ms"].append((time.perf_counter() - t0) * 1000.0)
            ist[ad]["ziyaret"].append(sonuc[ad].ziyaret_edilen)
        uyum &= sonuc["dijkstra_sure"].maliyet == pytest.approx(sonuc["astar_sure"].maliyet, rel=1e-9)
        uyum &= sonuc["pot_dijkstra_enerji"].maliyet == pytest.approx(
            sonuc["pot_astar_enerji"].maliyet, rel=1e-9)
        if i < 6:   # Bellman-Ford yavaş: yalnızca ilk 6 çift
            bf = bellman_ford(G, s, t, "batarya_j")
            uyum &= bf.maliyet == pytest.approx(sonuc["pot_dijkstra_enerji"].maliyet, rel=1e-9)
    print("Maliyetler tüm algoritmalarda uyumlu mu:", bool(uyum))
    satirlar = []
    for ad in adlar:
        zo = sum(ist[ad]["ziyaret"]) / len(ciftler)
        ms = sum(ist[ad]["ms"]) / len(ciftler)
        print(f"{ad:<22} ortalama ziyaret = {zo:7.1f} düğüm   ortalama süre = {ms:7.2f} ms")
        satirlar.append([ad, round(zo, 2), round(ms, 3)])
    with open(REPORTS / "algoritma_karsilastirma.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["algoritma", "ort_ziyaret_dugum", "ort_sure_ms"])
        w.writerows(satirlar)


def bolum_sezgisel_carpani():
    print("\n== 3) Sezgisel çarpanı deneyi (süre ağırlığı, 200 graf, n=60) ==")
    for f in (1.0, 1.5, 3.0, 10.0):
        yanlis = 0
        ziyaret = 0
        for tohum in range(200):
            G = rastgele_enerji_grafi(60, tohum)
            lam = en_kucuk_oran(G, "sure_s")
            d = dijkstra(G, 0, 59, "sure_s")
            a = astar(G, 0, 59, "sure_s", oklid_sezgisel(G, 59, f * lam))
            ziyaret += a.ziyaret_edilen
            if a.maliyet > d.maliyet + 1e-6:
                yanlis += 1
        print(f"çarpan {f:>4}: optimal olmayan sonuç = {yanlis:3d}/200   "
              f"ortalama ziyaret = {ziyaret / 200:5.1f}")


def bolum_soc():
    print("\n== 4) SoC kısıtı rotayı değiştiriyor mu? (200 graf, n=40, 2 kWh, SoC 100%, rezerv 10%) ==")
    kap, rez = 2.0, 0.10
    n_uyg = n_plain_ihlal = n_plain_doyma = n_farkli = 0
    kazanc = []
    for tohum in range(200):
        G = rastgele_enerji_grafi(40, tohum)
        pi = yukseklik_potansiyeli(G, KUTLE)
        plain = potansiyelle_dijkstra(G, 0, 39, "batarya_j", pi)   # kısıtsız en düşük enerji
        soc = soc_kisitli_en_iyi_yol(G, 0, 39, kutle_kg=KUTLE, kapasite_kwh=kap,
                                     soc_baslangic=1.0, soc_rezerv=rez)
        if soc is None:
            continue
        n_uyg += 1
        enj = [G[u][v]["batarya_j"] for u, v in zip(plain.yol[:-1], plain.yol[1:])]
        sim = yol_soc_simulasyonu(enj, 1.0, kap, rez)
        if not sim.uygulanabilir:
            n_plain_ihlal += 1
        else:
            kazanc.append((soc.varis_soc - sim.son_soc) * 100.0)
        if sim.doyma_kaybi_j > 0:
            n_plain_doyma += 1
        if soc.yol != plain.yol:
            n_farkli += 1
    print("SoC kısıtlı uygulanabilir çözüm bulunan örnek:", n_uyg, "/ 200")
    print("Kısıtsız min-enerji yol REZERVİ İHLAL ediyor:", n_plain_ihlal)
    print("Kısıtsız min-enerji yolda DOYMA KAYBI var   :", n_plain_doyma)
    print("SoC-farkında yol, min-enerji yoldan FARKLI    :", n_farkli)
    if kazanc:
        print(f"Varış SoC kazancı (her ikisi uygulanabilirken): ortalama {sum(kazanc)/len(kazanc):.3f} "
              f"yüzde puan, en fazla {max(kazanc):.3f}  (n={len(kazanc)})")


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    bolum_negatif_kenar()
    bolum_karsilastirma()
    bolum_sezgisel_carpani()
    bolum_soc()


if __name__ == "__main__":
    main()
