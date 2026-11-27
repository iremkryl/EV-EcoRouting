"""D5a-4: gerçek enerji grafında rota motorunun Bellman-Ford / NetworkX oracle doğrulaması.
Optimizasyon: TOPLAMSAL kenar maliyeti. SoC yalnızca aposteriori kontrol edilir."""
import argparse
import json
import pickle
import time

from evroute.dem_karolari import KOK
from evroute.dizinler import REPORTS
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.oracle_dogrulama import oracle_dogrulama
from evroute.rota_motoru import RotaMotoru


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True)
    ap.add_argument("--sigma", type=float, default=0.0)
    ap.add_argument("--n-kaynak", type=int, default=5)
    ap.add_argument("--n-hedef", type=int, default=20)
    ap.add_argument("--tohum", type=int, default=0)
    a = ap.parse_args()
    yol = KOK / "data" / "processed" / f"{a.ad}_enerji_dem{int(a.sigma)}.pkl"
    with open(yol, "rb") as f:
        G = pickle.load(f)
    if G.graph.get("arac") != REFERANS_ARAC.ad:
        raise SystemExit(f"Graf araci {G.graph.get('arac')!r}; REFERANS_ARAC ile uyumsuz")
    motor = RotaMotoru(G, REFERANS_ARAC)
    t0 = time.perf_counter()
    r = oracle_dogrulama(G, motor, a.n_kaynak, a.n_hedef, a.tohum)
    r["toplam_sure_s"] = time.perf_counter() - t0
    r["graf"] = yol.name
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"d5a_dogrulama_{a.ad}_dem{int(a.sigma)}.json").write_text(
        json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in r.items():
        print(f"{k}: {round(v, 5) if isinstance(v, float) else v}")
    print("KABUL:", r["kabul"])


if __name__ == "__main__":
    main()
