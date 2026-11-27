"""D5a-3: gerçek DEM varyantlarıyla (ham / DEM-yumuşatılmış) hız ve enerji öznitelikli graf.
Hiz tablosu VARSAYIMDIR (hiz_tablosu.py). Hiçbir sigma 'seçilmiş' değildir."""
import argparse
import json
import pickle
from collections import Counter

import numpy as np

from evroute.dem_karolari import KOK
from evroute.dizinler import REPORTS
from evroute.enerji_grafi import enerji_grafi_ozeti, enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.gercek_dem import dem_yukle_graf_icin
from evroute.sentetik_ikiz import varyant_grafi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True)
    ap.add_argument("--sigma", type=float, nargs="+", default=[0.0, 30.0, 45.0])
    ap.add_argument("--hiz-carpani", type=float, default=1.0)
    a = ap.parse_args()
    islenmis = KOK / "data" / "processed"
    with open(islenmis / f"{a.ad}_yuksek.pkl", "rb") as f:
        G = pickle.load(f)
    dem = dem_yukle_graf_icin(G)
    lat0 = float(np.mean([d["enlem"] for _, d in G.nodes(data=True)]))
    hw = Counter(str(d["highway"]) for _, _, d in G.edges(data=True))
    print(a.ad, "| highway ilk 12:", hw.most_common(12))
    ozetler = {}
    for s in a.sigma:
        tur = "ham" if s <= 0 else "dem"
        Gv = varyant_grafi(G, dem, tur, s, lat0)
        enerji_ozniteliklerini_ekle(Gv, REFERANS_ARAC, a.hiz_carpani)
        yol = islenmis / f"{a.ad}_enerji_dem{int(s)}.pkl"
        with open(yol, "wb") as f:
            pickle.dump(Gv, f)
        oz = enerji_grafi_ozeti(Gv)
        oz["tur"] = tur
        oz["sigma_m"] = s
        ozetler[str(s)] = oz
        print("sigma", s, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in oz.items()})
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"d5a_enerji_grafi_{a.ad}.json").write_text(
        json.dumps({"highway_ilk_20": hw.most_common(20), "ozetler": ozetler},
                   ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
