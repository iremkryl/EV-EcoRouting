"""D5b: 5 tohumun sonuçlarını birleştirir, tam parametre ızgarasını doğrular.

Bu aşamada sigma SEÇİLMEZ; D5d'deki gerçek veri gürültü kalibrasyonu beklenir.
"""
import argparse
import csv
from collections import defaultdict

import numpy as np

from evroute.dizinler import REPORTS

GURULTU = (1.0, 3.0, 6.0)
KORELASYON = (15.0, 30.0, 90.0)
SIGMA = (0.0, 20.0, 30.0, 45.0, 60.0, 80.0)
TOHUMLAR = tuple(range(5))


def oku_ve_kontrol(dosyalar, tohumlar=TOHUMLAR,
                   gurultu=GURULTU, korelasyon=KORELASYON, sigma=SIGMA):
    """Kaybolan, yinelenen, yanlış parametreli, eksik OD'li senaryoyu reddeder."""
    satirlar = {}
    for dosya in dosyalar:
        with dosya.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                key = (int(row["tohum"]), float(row["gurultu_m"]),
                       float(row["korelasyon_m"]), float(row["sigma_m"]))
                if key in satirlar:
                    raise ValueError(f"Yinelenen deney: {key}")
                if row["referans"] != "analitik_sentetik_arazi":
                    raise ValueError(f"Beklenmeyen veri referansı: {row['referans']}")
                if int(row["n_od"]) != int(row["n_istenen_od"]):
                    raise ValueError(f"Eksik OD: {key}")
                satirlar[key] = row
    beklenen = {(t, g, k, s) for t in tohumlar for g in gurultu for k in korelasyon for s in sigma}
    if set(satirlar) != beklenen:
        eksik = sorted(beklenen - set(satirlar))
        fazla = sorted(set(satirlar) - beklenen)
        raise ValueError(f"Deney matrisi eksik/fazla: eksik={eksik[:8]} ({len(eksik)}), "
                         f"fazla={fazla[:8]} ({len(fazla)})")
    return satirlar


def tohumlari_ozetle(satirlar, tohumlar=TOHUMLAR,
                      gurultu=GURULTU, korelasyon=KORELASYON, sigma=SIGMA):
    ozet = []
    alanlar = ("pisman_norm_medyan", "pisman_norm_p90", "pisman_wh_p90",
              "tasarruf_hata_norm_mutlak_p90", "tasarruf_hata_pp_mutlak_p90",
              "dugum_yogunlugu_farki_medyan")
    for g in gurultu:
        for k in korelasyon:
            for s in sigma:
                rows = [satirlar[(t, g, k, s)] for t in tohumlar]
                z = {"gurultu_m": g, "korelasyon_m": k, "sigma_m": s,
                     "n_tohum": len(tohumlar),
                     "n_od_toplam": sum(int(r["n_od"]) for r in rows),
                     "n_tasarruf_yuzde_gecerli_toplam": sum(int(r["n_tasarruf_yuzde_gecerli"]) for r in rows)}
                for alan in alanlar:
                    vals = [float(r[alan]) for r in rows if r[alan] not in ("", "None")]
                    z[alan + "_tohum_medyan"] = float(np.median(vals)) if vals else None
                    z[alan + "_tohum_min"] = float(min(vals)) if vals else None
                    z[alan + "_tohum_max"] = float(max(vals)) if vals else None
                ozet.append(z)
    return ozet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", choices=("uskudar", "kadikoy"), required=True)
    a = ap.parse_args()
    dosyalar = [REPORTS / f"d5b_{a.ad}_tam_tohum{t}_ozet.csv" for t in TOHUMLAR]
    olmayan = [str(p) for p in dosyalar if not p.exists()]
    if olmayan:
        raise SystemExit(f"Eksik tohum dosyaları: {olmayan}")
    satirlar = oku_ve_kontrol(dosyalar)
    ozet = tohumlari_ozetle(satirlar)
    out = REPORTS / f"d5b_{a.ad}_bes_tohum_ozeti.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(ozet[0]))
        w.writeheader()
        w.writerows(ozet)
    print(f"{a.ad}: {len(satirlar)} deney satırı, {len(ozet)} parametre hücresi, "
          f"{len(TOHUMLAR)} tohum; yazıldı: {out}")
    print("NOT: Burada sigma seçimi yapılmadı. D5d kalibrasyonu beklenecek.")


if __name__ == "__main__":
    main()
