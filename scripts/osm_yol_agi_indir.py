import argparse
import json
import platform
import re
from datetime import datetime, timezone

import osmnx as ox
ox.settings.log_console = True

from evroute.osm_analizi import graph_quality_report, largest_scc
from evroute.dizinler import DATA_RAW, REPORTS

_TR = str.maketrans("\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00c7\u011e\u0130\u00d6\u015e\u00dc", "cgiosuCGIOSU")


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.translate(_TR).lower()).strip("_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--place", required=True, help='Örnek: "Üsküdar, Istanbul, Turkey"')
    ap.add_argument("--refresh", action="store_true", help="Yerel graf dosyası bulunsa bile yeniden indir")
    a = ap.parse_args()

    DATA_RAW.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    slug = slugify(a.place.split(",")[0])
    gpath = DATA_RAW / f"{slug}_yol_agi.graphml"

    gdf = ox.geocode_to_gdf(a.place)
    print("Coğrafi sınırlar (minx, miny, maxx, maxy):", gdf.total_bounds.tolist())
    print("-> İstanbul için yaklaşık aralık: boylam 28.5–29.5, enlem 40.8–41.3")

    if gpath.exists() and not a.refresh:
        G = ox.load_graphml(gpath)
    else:
        G = ox.graph_from_place(a.place, network_type="drive")
        ox.save_graphml(G, gpath)

    S = largest_scc(G)
    rep = graph_quality_report(G, S)
    rep["meta"] = {
        "place": a.place,
        "network_type": "drive",
        "downloaded_or_loaded_utc": datetime.now(timezone.utc).isoformat(),
        "osmnx_version": ox.__version__,
        "python_version": platform.python_version(),
        "graphml": str(gpath),
        "geocode_bounds": gdf.total_bounds.tolist(),
    }
    out = REPORTS / f"osm_kalite_{slug}.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Kalite raporu oluşturuldu:", out)
    print({k: rep[k] for k in ("n_nodes", "n_edges", "total_length_km",
                               "share_missing_maxspeed", "scc_node_share")})


if __name__ == "__main__":
    main()
