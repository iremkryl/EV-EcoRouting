import argparse

import osmnx as ox

from evroute.dem_karolari import gerekli_karolar, indir, kaynak_kaydi_yaz


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graf", nargs="+", required=True, help="graphml dosya yolları")
    ap.add_argument("--sadece-listele", action="store_true")
    a = ap.parse_args()

    xs, ys = [], []
    for yol in a.graf:
        G = ox.load_graphml(yol)
        for _, d in G.nodes(data=True):
            xs.append(float(d["x"]))
            ys.append(float(d["y"]))
    sinir = (min(xs), min(ys), max(xs), max(ys))
    print("Birleşik sınır (minx, miny, maxx, maxy):", sinir)
    karolar = gerekli_karolar(*sinir)
    print("Gerekli karolar (enlem_gb, boylam_gb):", karolar)
    if a.sadece_listele:
        return
    for la, lo in karolar:
        yol, url = indir(la, lo)
        kayit = kaynak_kaydi_yaz(yol, url)
        print(yol.name, "|", kayit["satir"], "x", kayit["sutun"],
              "| dx =", kayit["dx_derece"], "dy =", kayit["dy_derece"],
              "| min/max =", kayit["min"], kayit["max"], "| nodata =", kayit["nodata"])


if __name__ == "__main__":
    main()
