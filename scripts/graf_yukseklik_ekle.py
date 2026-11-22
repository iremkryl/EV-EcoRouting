"""D3: tek bir ilçe grafına DEM yüksekliği ve eğim ekler, kalite raporu üretir."""
import argparse
import json
import pickle
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import osmnx as ox

from evroute.dem_karolari import DEM_DIZINI, KOK, gerekli_karolar, karo_adi, karo_dosyasi_bul
from evroute.dem_ornekleme import dem_oku
from evroute.dizinler import REPORTS
from evroute.graf_hazirlama import (cokluyu_tekle, egim_ekle, egim_raporu, teorem_kontrolu,
                                    utm_ekle, yukseklik_ekle)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graf", required=True, help="OSMnx graphml yolu")
    ap.add_argument("--ad", required=True, help="çıktı öneki, ör. uskudar")
    a = ap.parse_args()

    M = ox.load_graphml(a.graf)
    G = cokluyu_tekle(M)
    lon = np.array([d["boylam"] for _, d in G.nodes(data=True)])
    lat = np.array([d["enlem"] for _, d in G.nodes(data=True)])
    sinir = (float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max()))

    yollar = []
    for la, lo in gerekli_karolar(*sinir):
        p = karo_dosyasi_bul(la, lo)
        if p is None:
            raise SystemExit(f"DEM karosu yok: {karo_adi(la, lo)} -> önce dem_indir.py")
        yollar.append(p)
    dem = dem_oku(yollar, sinir)

    utm_ekle(G)
    yukseklik_ekle(G, dem)
    egim_ekle(G)
    rep = egim_raporu(G)
    rep["teorem_kontrolu"] = teorem_kontrolu(G)
    rep["meta"] = {
        "graf": a.graf, "dem_karolari": [p.name for p in yollar],
        "dem": "Copernicus GLO-30 (DSM, EGM2008)",
        "zaman_utc": datetime.now(timezone.utc).isoformat(),
        "not": "DSM: bina/bitki içerir; köprü/tünel düzeltmesi yapılmadı (D4).",
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"d3_egim_{a.ad}.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    islenmis = KOK / "data" / "processed"
    islenmis.mkdir(parents=True, exist_ok=True)
    with open(islenmis / f"{a.ad}_yuksek.pkl", "wb") as f:
        pickle.dump(G, f)

    xs = [d["x"] for _, d in G.nodes(data=True)]
    ys = [d["y"] for _, d in G.nodes(data=True)]
    hs = [d["yukseklik_m"] for _, d in G.nodes(data=True)]
    egim_yuzde = np.clip([abs(d["egim"]) * 100 for _, _, d in G.edges(data=True)], 0, 30)
    fig, ax = plt.subplots(1, 2, figsize=(13, 5.5))
    sc = ax[0].scatter(xs, ys, c=hs, s=3, cmap="terrain")
    ax[0].set_aspect("equal")
    ax[0].set_title(f"{a.ad}: düğüm yükseklikleri (Copernicus GLO-30 DSM)")
    ax[0].set_xlabel("x (m, UTM 35N)")
    ax[0].set_ylabel("y (m)")
    fig.colorbar(sc, ax=ax[0], label="Yükseklik (m)")
    ax[1].hist(egim_yuzde, bins=np.arange(0, 31, 1))
    ax[1].set_title("Mutlak kenar eğimi (%); 30 üstü 30'a kırpıldı")
    ax[1].set_xlabel("|eğim| (%)")
    ax[1].set_ylabel("Kenar sayısı")
    fig.tight_layout()
    fig.savefig(REPORTS / f"d3_egim_{a.ad}.png", dpi=150)
    plt.close(fig)

    ozet = ("n_dugum", "n_kenar", "yukseklik_min_m", "yukseklik_max_m", "mutlak_egim_medyan",
            "mutlak_egim_p90", "mutlak_egim_max", "pay_egim_gt_10", "pay_kenar_lt_30m",
            "n_tunel_kenar", "n_kopru_kenar", "pay_uzunluk_lt_oklid")
    print({k: rep[k] for k in ozet})
    print("teorem_kontrolu:", rep["teorem_kontrolu"])


if __name__ == "__main__":
    main()
