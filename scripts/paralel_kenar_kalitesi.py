"""D5a-2: cokluyu_tekle'nin attığı paralel kenarların etkisini ÖLÇER. Grafı DEĞİŞTİRMEZ."""
import argparse
import json

import osmnx as ox

from evroute.dizinler import REPORTS
from evroute.paralel_kenar_analizi import paralel_kenar_analizi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graf", required=True, help="OSMnx graphml yolu (data\\raw altında)")
    ap.add_argument("--ad", required=True)
    a = ap.parse_args()
    r = paralel_kenar_analizi(ox.load_graphml(a.graf))
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"d5a_paralel_{a.ad}.json").write_text(
        json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(a.ad, {k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main()
