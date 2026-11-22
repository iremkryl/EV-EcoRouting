import argparse
import json
import pickle

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evroute.dem_karolari import KOK
from evroute.dizinler import REPORTS
from evroute.kalite_analizi import (dh_uzunluk_bagintisi, kure_elipsoid_uc_oranlari,
                                    negatif_enerji_payi, ozgul_varyasyon_m_km,
                                    uc_egim_anatomisi, uzunluk_oran_analizi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True)
    a = ap.parse_args()
    with open(KOK / "data" / "processed" / f"{a.ad}_yuksek.pkl", "rb") as f:
        G = pickle.load(f)

    ort_enlem = float(np.mean([d["enlem"] for _, d in G.nodes(data=True)]))
    r_n, r_m = kure_elipsoid_uc_oranlari(ort_enlem)
    rep = {
        "ort_enlem": ort_enlem,
        "beklenen_oran_dogu_bati": r_n, "beklenen_oran_kuzey_guney": r_m,
        "uzunluk_oran": uzunluk_oran_analizi(G),
        "uc_egim_gt_25": uc_egim_anatomisi(G, 0.25, 20),
        "uc_egim_gt_35": uc_egim_anatomisi(G, 0.35, 0),
        "dh_uzunluk": dh_uzunluk_bagintisi(G),
        "ozgul_varyasyon_m_km": ozgul_varyasyon_m_km(G),
        "negatif_50": negatif_enerji_payi(G, hiz_kmh=50.0),
        "negatif_30": negatif_enerji_payi(G, hiz_kmh=30.0),
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"d4a_kalite_{a.ad}.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    L = np.array([d["uzunluk_m"] for _, _, d in G.edges(data=True)])
    dh = np.abs([d["dh_m"] for _, _, d in G.edges(data=True)])
    eg = np.abs([d["egim"] for _, _, d in G.edges(data=True)]) * 100
    oran = np.array([d["uzunluk_m"] / d["oklid_m"] for _, _, d in G.edges(data=True)
                     if d["oklid_m"] > 0])
    fig, ax = plt.subplots(1, 3, figsize=(17, 5))
    rng = np.random.default_rng(0)
    idx = rng.choice(len(L), size=min(5000, len(L)), replace=False)
    ax[0].scatter(L[idx], dh[idx], s=3, alpha=0.3)
    tablo = rep["dh_uzunluk"]["bin_tablosu"]
    orta = [(t["L_alt"] + (t["L_ust"] or 800.0)) / 2 for t in tablo]
    ax[0].plot(orta, [t["dh_medyan_m"] for t in tablo], "r-o", label="bin medyanı")
    ax[0].set_xscale("log")
    ax[0].set_xlabel("Kenar uzunluğu L (m)")
    ax[0].set_ylabel("|dh| (m)")
    ax[0].set_title("|dh| - L bağıntısı (gürültü tabanı yatay kalır)")
    ax[0].legend()
    ax[1].hist(np.clip(oran, 0.95, 1.15), bins=100)
    for xv, c in ((r_n, "r"), (r_m, "g"), (1.0, "k")):
        ax[1].axvline(xv, color=c, linestyle="--")
    ax[1].set_title("L / UTM düz mesafe (kırmızı: D-B, yeşil: K-G beklentisi)")
    kisa = eg[L < 30]
    uzun = eg[L >= 30]
    ax[2].hist([np.clip(kisa, 0, 60), np.clip(uzun, 0, 60)], bins=np.arange(0, 61, 2),
               stacked=True, label=["L < 30 m", "L >= 30 m"])
    ax[2].set_xlabel("|eğim| (%)")
    ax[2].set_title("Mutlak eğim, kenar uzunluğu sınıfına göre")
    ax[2].legend()
    fig.tight_layout()
    fig.savefig(REPORTS / f"d4a_kalite_{a.ad}.png", dpi=150)
    plt.close(fig)
    print(a.ad, "| kisa/uzun egim orani:", rep["dh_uzunluk"]["egim_orani_kisa_uzun"],
          "| oran_min:", rep["uzunluk_oran"]["oran_min"],
          "| uc>25 n:", rep["uc_egim_gt_25"]["n"], "| uc>35 n:", rep["uc_egim_gt_35"]["n"])


if __name__ == "__main__":
    main()
