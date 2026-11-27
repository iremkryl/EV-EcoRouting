"""D5a-1: tünel/köprü bileşenlerinin KONUMSAL incelemesi. Grafı DEĞİŞTİRMEZ."""
import argparse
import copy
import json
import pickle

import numpy as np

from evroute.dem_karolari import KOK
from evroute.dizinler import REPORTS
from evroute.gercek_dem import dem_yukle_graf_icin
from evroute.kopru_inceleme import akor_sapmasi, bilesen_raporu, isaretli_bilesenler
from evroute.yukseklik_duzeltme import capa_interpolasyonu


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True)
    ap.add_argument("--en-cok", type=int, default=12)
    a = ap.parse_args()
    with open(KOK / "data" / "processed" / f"{a.ad}_yuksek.pkl", "rb") as f:
        G = pickle.load(f)
    dem = dem_yukle_graf_icin(G)

    bilesenler = isaretli_bilesenler(G, tunel=True, kopru=True)
    raporlar = [bilesen_raporu(G, b, dem, True, True) for b in bilesenler]
    G2 = copy.deepcopy(G)
    capa_interpolasyonu(G2, tunel=True, kopru=True)
    for b, r in zip(bilesenler, raporlar):
        r["interpolasyon_max_degisim_m"] = float(max(
            abs(G2.nodes[x]["yukseklik_m"] - G.nodes[x]["yukseklik_m"]) for x in b))
        r["dugumler"] = [{"id": str(x), "boylam": G.nodes[x]["boylam"], "enlem": G.nodes[x]["enlem"],
                          "h_ham_m": G.nodes[x]["yukseklik_m"],
                          "h_interpolasyon_m": G2.nodes[x]["yukseklik_m"]} for x in b]
    raporlar.sort(key=lambda r: -max(abs(r["akor_sapma_max_m"] or 0.0),
                                     r["interpolasyon_max_degisim_m"]))

    # kenar düzeyinde akor sapması dağılımı (tünel ve köprü ayrı)
    dagilim = {}
    for tur in ("tunnel", "bridge"):
        s = []
        gorulen = set()
        for u, v, d in G.edges(data=True):
            if d.get(tur) and frozenset((u, v)) not in gorulen:
                gorulen.add(frozenset((u, v)))
                x = akor_sapmasi(G, u, v, dem)
                if x is not None:
                    s.append(x)
        if s:
            m = np.abs(s)
            dagilim[tur] = {"n": len(s), "medyan_mutlak_m": float(np.median(m)),
                            "p90_mutlak_m": float(np.percentile(m, 90)), "max_mutlak_m": float(m.max()),
                            "pay_gt_10m": float((m > 10).mean()),
                            "pay_negatif": float((np.array(s) < 0).mean())}
    print(a.ad, "| bilesen:", len(raporlar), "| akor sapmasi dagilimi:", dagilim)
    print(f"--- en buyuk {a.en_cok} bilesen (akor sapmasi veya interpolasyon degisimi) ---")
    for r in raporlar[:a.en_cok]:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()
               if k in ("n_dugum", "n_kenar", "tunel", "kopru", "toplam_uzunluk_m",
                        "akor_sapma_max_m", "interpolasyon_max_degisim_m", "osm")})
    for r in raporlar:
        if r["interpolasyon_max_degisim_m"] > 5.0:
            print("!! interpolasyon > 5 m:", r["osm"])
            for n in r["dugumler"]:
                print("   ", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in n.items()})
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"d5a_capa_inceleme_{a.ad}.json").write_text(
        json.dumps({"akor_sapma_dagilimi": dagilim, "bilesenler": raporlar},
                   ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
