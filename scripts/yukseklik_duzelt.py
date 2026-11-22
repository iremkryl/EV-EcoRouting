import argparse
import copy
import json
import pickle

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from evroute.dem_karolari import KOK
from evroute.dizinler import REPORTS
from evroute.graf_hazirlama import egim_ekle, teorem_kontrolu
from evroute.kalite_analizi import (dh_uzunluk_bagintisi, negatif_enerji_payi,
                                    ozgul_varyasyon_m_km)
from evroute.yukseklik_duzeltme import agda_gauss_yumusat, capa_interpolasyonu


def ozet(G):
    eg = np.abs([d["egim"] for _, _, d in G.edges(data=True)])
    h = [d["yukseklik_m"] for _, d in G.nodes(data=True)]
    return {
        "ozgul_varyasyon_m_km": ozgul_varyasyon_m_km(G),
        "egim_medyan": float(np.median(eg)), "egim_p90": float(np.percentile(eg, 90)),
        "egim_max": float(eg.max()),
        "pay_egim_gt_10": float((eg > 0.10).mean()), "pay_egim_gt_25": float((eg > 0.25).mean()),
        "pay_egim_gt_35": float((eg > 0.35).mean()),
        "egim_orani_kisa_uzun": dh_uzunluk_bagintisi(G)["egim_orani_kisa_uzun"],
        "pay_negatif_enerjili_50": negatif_enerji_payi(G)["pay_negatif_enerjili"],
        "teorem_min_ind_j": teorem_kontrolu(G)["min_indirgenmis_j"],
        "yukseklik_min_m": float(min(h)), "yukseklik_max_m": float(max(h)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True)
    ap.add_argument("--sigma", type=float, nargs="+", default=[0.0, 15.0, 30.0, 50.0])
    ap.add_argument("--kopru", action="store_true", help="köprüleri de interpole et")
    a = ap.parse_args()
    etiket = "tunel_kopru" if a.kopru else "tunel"

    with open(KOK / "data" / "processed" / f"{a.ad}_yuksek.pkl", "rb") as f:
        G0 = pickle.load(f)
    egim_ekle(G0)
    sonuc = {"ham": ozet(G0), "sigma": {}}

    G1 = copy.deepcopy(G0)
    bilesenler = capa_interpolasyonu(G1, tunel=True, kopru=a.kopru)
    islenen = [b for b in bilesenler if b["durum"] == "islendi"]
    sonuc["bilesen_ozeti"] = {
        "n_bilesen": len(bilesenler), "n_islendi": len(islenen),
        "n_atlandi": len(bilesenler) - len(islenen),
        "en_buyuk_sapmalar": sorted(
            [{"n_dugum": b["n_dugum"], "uzunluk_m": round(b["uzunluk_m"], 1),
              "max_sapma_m": round(b["max_sapma_m"], 1)} for b in islenen],
            key=lambda x: -x["max_sapma_m"])[:10],
    }

    egimler = {"ham": np.abs([d["egim"] for _, _, d in G0.edges(data=True)]) * 100}
    islenmis = KOK / "data" / "processed"
    for s in a.sigma:
        G = copy.deepcopy(G1)
        agda_gauss_yumusat(G, s)
        egim_ekle(G)
        sonuc["sigma"][str(s)] = ozet(G)
        egimler[f"sigma={s:g}"] = np.abs([d["egim"] for _, _, d in G.edges(data=True)]) * 100
        with open(islenmis / f"{a.ad}_duz_{etiket}_s{int(s)}.pkl", "wb") as f:
            pickle.dump(G, f)

    (REPORTS / f"d4b_duzeltme_{a.ad}_{etiket}.json").write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(8, 5))
    for ad, e in egimler.items():
        ax.hist(np.clip(e, 0, 40), bins=np.arange(0, 41, 1), histtype="step", label=ad)
    ax.set_xlabel("|eğim| (%)")
    ax.set_ylabel("Kenar sayısı")
    ax.set_title(f"{a.ad} ({etiket}): ham ve yumuşatılmış eğim dağılımı")
    ax.legend()
    fig.tight_layout()
    fig.savefig(REPORTS / f"d4b_duzeltme_{a.ad}_{etiket}.png", dpi=150)
    plt.close(fig)

    print(a.ad, etiket, "| bilesen:", sonuc["bilesen_ozeti"]["n_bilesen"],
          "islendi:", sonuc["bilesen_ozeti"]["n_islendi"])
    print("ham:", {k: round(v, 4) if isinstance(v, float) else v
                   for k, v in sonuc["ham"].items()})
    for s, r in sonuc["sigma"].items():
        print("sigma", s, ":", {k: round(v, 4) if isinstance(v, float) else v
                                for k, v in r.items()})


if __name__ == "__main__":
    main()
