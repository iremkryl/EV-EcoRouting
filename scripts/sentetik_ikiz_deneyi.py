"""D4d: sentetik ikiz deneyi. Gerçek ağ geometrisi + bilinen sentetik arazi.
--gurultu 0 : yalnızca FİLTRE BOZULMASI (DSM hatası yok, bina yok).
Sonuçlar varsayılan hata modeline koşulludur; gerçek DEM hatası hakkında değildir."""
import argparse
import csv
import pickle

import numpy as np

from evroute.dem_karolari import KOK
from evroute.dizinler import REPORTS
from evroute.sentetik_ikiz import (degerlendir, gercek_grafi, rastgele_yollar,
                                   sentetik_dem, varyant_grafi)

VARYANTLAR = ([("ham", 0.0)]
              + [("graf", s) for s in (5.0, 10.0, 15.0, 30.0, 50.0)]
              + [("graf_kutle", s) for s in (10.0, 15.0, 30.0)]
              + [("dem", s) for s in (15.0, 30.0, 45.0)])
GOSTER = ("rmse_yukseklik_m", "egim_rmse_kisa", "egim_rmse_uzun", "medyan_mutlak_egim_kisa",
          "gercek_medyan_mutlak_egim_kisa", "enerji_hata_medyan", "enerji_hata_mutlak_p90",
          "n_enerji_yolu")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True)
    ap.add_argument("--gurultu", type=float, nargs="+", default=[0.0, 1.0, 3.0, 6.0])
    ap.add_argument("--bina", type=float, default=0.03)
    ap.add_argument("--n-cift", type=int, default=100)
    ap.add_argument("--tohum", type=int, default=0)
    a = ap.parse_args()

    with open(KOK / "data" / "processed" / f"{a.ad}_yuksek.pkl", "rb") as f:
        G = pickle.load(f)
    lon = np.array([d["boylam"] for _, d in G.nodes(data=True)])
    lat = np.array([d["enlem"] for _, d in G.nodes(data=True)])
    lon0, lat0 = float(lon.mean()), float(lat.mean())
    sinir = (float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max()))
    Gg = gercek_grafi(G, lon0, lat0)
    yollar = rastgele_yollar(G, a.n_cift, a.tohum)
    print(a.ad, "| sabit yol sayisi:", len(yollar))

    satirlar = []
    for gm in a.gurultu:
        bina = 0.0 if gm == 0.0 else a.bina
        dem = sentetik_dem(sinir, lon0, lat0, gm, bina_orani=bina, tohum=a.tohum)
        for tur, s in VARYANTLAR:
            Gv = varyant_grafi(G, dem, tur, s, lat0)
            r = degerlendir(Gv, Gg, yollar)
            satirlar.append({"gurultu_m": gm, "bina_orani": bina, "varyant": tur,
                             "sigma_m": s, **r})
            print(gm, tur, s, {k: (round(v, 4) if isinstance(v, float) else v)
                               for k, v in r.items() if k in GOSTER})
    REPORTS.mkdir(parents=True, exist_ok=True)
    yol = REPORTS / f"d4d_sentetik_ikiz_{a.ad}.csv"
    with open(yol, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0].keys()))
        w.writeheader()
        w.writerows(satirlar)
    print("yazildi:", yol)


if __name__ == "__main__":
    main()
