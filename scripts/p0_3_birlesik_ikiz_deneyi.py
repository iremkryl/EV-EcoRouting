"""P0.3 birleşik ikiz: gerçek OSM topolojisi üzerinde yalnızca SENTETİK arazi.

Pilot:
 python -u scripts/p0_3_birlesik_ikiz_deneyi.py --ad uskudar --tohum 0 --etiket pilot --puruz 1.5 --gurultu 3 --korelasyon 65 --sigma 0 30 80 --n-cift 6
Tam (ilçe başına 5 tohum):
 python -u scripts/p0_3_birlesik_ikiz_deneyi.py --ad uskudar --tohum 0
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pickle
import time

import numpy as np
from datetime import datetime, timezone
from pathlib import Path

from evroute.birlesik_ikiz import (dogru_referanslar, graf_sinir,
                                  senaryo_olc, sentetik_gercek_dem,
                                  sentetik_gozlem_dem)
from evroute.dizinler import DATA_PROCESSED, PROJECT_ROOT, REPORTS


def _csv_yaz(yol: Path, satirlar: list[dict]):
    if not satirlar:
        raise ValueError("Boş rapor kaydedilemez")
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".csv.tmp")
    with gecici.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        writer.writeheader()
        writer.writerows(satirlar)
    gecici.replace(yol)


def _sha256(p: Path):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def _json_yaz(yol, d):
    gecici = yol.with_suffix(yol.suffix + ".tmp")
    gecici.write_text(json.dumps(d, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    gecici.replace(yol)


def parse():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ad", choices=("uskudar", "kadikoy"), required=True)
    ap.add_argument("--tohum", required=True, type=int)
    ap.add_argument("--etiket", default="tam")
    ap.add_argument("--puruz", nargs="+", type=float, default=[0.0, 1.5, 3.0],
                    help="Sentetik bilinen arazinin bant-sınırlı pürüz RMS genliği (m)")
    ap.add_argument("--gurultu", nargs="+", type=float, default=[1.0, 3.0, 6.0])
    ap.add_argument("--korelasyon", nargs="+", type=float, default=[15.0, 65.0, 90.0],
                    help="Sentetik gürültünün Gauss çekirdeği (m): P0.2 range95 DEĞİL")
    ap.add_argument("--sigma", nargs="+", type=float, default=[0.0, 15.0, 20.0, 30.0, 45.0, 60.0, 80.0])
    ap.add_argument("--n-cift", type=int, default=20)
    ap.add_argument("--bina-orani", type=float, default=0.03)
    ap.add_argument("--scr-tau", type=float, default=0.02)
    ap.add_argument("--min-yol-m", type=float, default=1000.0)
    ap.add_argument("--uzerine-yaz", action="store_true")
    a = ap.parse_args()
    for name in ("puruz", "gurultu", "korelasyon", "sigma"):
        vals = getattr(a, name)
        if not vals or any(not (x >= 0 and x < float("inf")) for x in vals) or len(set(vals)) != len(vals):
            ap.error(f"{name}: tekrarsız, sonlu, negatif olmayan değerler ver")
    if a.tohum < 0 or a.n_cift < 1 or a.min_yol_m <= 0 or a.scr_tau < 0:
        ap.error("Geçersiz tohum/OD/min-yol/SCR tau")
    if any(k <= 0 for k in a.korelasyon) or not 0 <= a.bina_orani <= 1:
        ap.error("korelasyon>0 ve bina-orani [0,1] olmalı")
    if not a.etiket.replace("_", "").isalnum():
        ap.error("Etiket yalnızca harf/rakam/altçizgi olmalı")
    return a


def main():
    a = parse()
    kok = f"p0_3_{a.ad}_{a.etiket}_tohum{a.tohum}"
    REPORTS.mkdir(parents=True, exist_ok=True)
    ozet_yol = REPORTS / f"{kok}_ozet.csv"
    detay_yol = REPORTS / f"{kok}_detay.csv"
    manifest_yol = REPORTS / f"{kok}_manifest.json"
    if not a.uzerine_yaz and any(p.exists() for p in (ozet_yol, detay_yol, manifest_yol)):
        raise SystemExit("Bu tohum/etiket için dosya zaten mevcut. Farklı --etiket veya --uzerine-yaz kullan.")

    gpath = DATA_PROCESSED / f"{a.ad}_yuksek.pkl"
    with gpath.open("rb") as f:
        G = pickle.load(f)
    sinir, lon0, lat0 = graf_sinir(G)
    code_path = PROJECT_ROOT / "src" / "evroute" / "birlesik_ikiz.py"
    config = {"asama": "P0.3", "optimizasyon": "TOPLAMSAL", "ilce": a.ad,
              "tohum": a.tohum, "etiket": a.etiket, "puruz_m": a.puruz,
              "gurultu_m": a.gurultu, "kernel_korelasyon_m": a.korelasyon,
              "sigma_dem_m": a.sigma, "n_cift": a.n_cift,
              "bina_orani": a.bina_orani, "scr_tau_kesifsel_posthoc": a.scr_tau,
              "min_yol_m": a.min_yol_m, "truth_pixel": "~10m",
              "observed_pixel": "~30m", "sinir": sinir,
              "baslangic_utc": datetime.now(timezone.utc).isoformat(),
              "kaynaklar_sha256": {str(gpath.relative_to(PROJECT_ROOT)): _sha256(gpath),
                                   str(code_path.relative_to(PROJECT_ROOT)): _sha256(code_path),
                                   "scripts/p0_3_birlesik_ikiz_deneyi.py": _sha256(Path(__file__))},
              "sinirlamalar": ["Yükseklik sentetik; OSM yalnızca yol topolojisidir.",
                               "DEM farkı, ayrı veri kaynaklarının gerçek hatası değildir.",
                               "Korelasyon metre parametresi, range95 metre değildir.",
                               "SoC rezerv/doyma optimizasyonda bulunmaz.",
                               "SCR, D5b sonuçlarından sonra eklenmiş keşifsel ölçüttür."]}
    _json_yaz(manifest_yol, {**config, "durum": "BASLADI", "bitmis_senaryo": 0})
    t0 = time.perf_counter()
    ozetler, detaylar = [], []
    n_senaryo = len(a.puruz)*len(a.gurultu)*len(a.korelasyon)*len(a.sigma)
    print(f"{a.ad}: tohum={a.tohum}, {n_senaryo} varyant, {a.n_cift} OD/varyant", flush=True)
    for puruz in a.puruz:
        dogru = sentetik_gercek_dem(sinir, lon0, lat0, a.tohum, puruz)
        G_dogru, referanslar = dogru_referanslar(G, dogru, a.tohum, a.n_cift,
                                                min_uzunluk_m=a.min_yol_m)
        mutlak_egimler = sorted(abs(d["egim"]) for _, _, d in G_dogru.edges(data=True))
        p99_egim = float(np.percentile(mutlak_egimler, 99))
        pay_25 = sum(v > 0.25 for v in mutlak_egimler) / len(mutlak_egimler)
        print(f"  bilinen arazi puruz={puruz:g} | |egim| P99={100*p99_egim:.2f}% "
              f"| >%25 kenar payi={100*pay_25:.2f}%", flush=True)
        for g in a.gurultu:
            for k in a.korelasyon:
                gozlem = sentetik_gozlem_dem(dogru, sinir, lat0, a.tohum,
                                            gurultu_m=g, korelasyon_m=k,
                                            bina_orani=a.bina_orani)
                for s in a.sigma:
                    sonuc, satirlar = senaryo_olc(G, G_dogru, referanslar, gozlem,
                                                  s, lat0, scr_tau=a.scr_tau)
                    meta = {"ilce": a.ad, "tohum": a.tohum, "puruz_m": puruz,
                            "gurultu_m": g, "korelasyon_m": k, "sigma_m": s,
                            "referans": "cok_olcekli_sentetik_arazi",
                            "optimizasyon": "TOPLAMSAL",
                            "gercek_egim_p99_mutlak": p99_egim,
                            "gercek_pay_mutlak_egim_gt25": pay_25}
                    ozetler.append({**meta, **sonuc})
                    detaylar.extend({**meta, **row} for row in satirlar)
                    _csv_yaz(ozet_yol, ozetler)
                    _csv_yaz(detay_yol, detaylar)
                print(f"  puruz={puruz:g} g={g:g} k={k:g} | "
                      f"{len(ozetler)}/{n_senaryo} varyant bitti", flush=True)
        del G_dogru, dogru
    _json_yaz(manifest_yol, {**config, "durum": "TAMAMLANDI",
                              "bitmis_senaryo": len(ozetler),
                              "beklenen_senaryo": n_senaryo,
                              "sure_s": round(time.perf_counter()-t0, 3),
                              "ciktilar_sha256": {ozet_yol.name: _sha256(ozet_yol),
                                                 detay_yol.name: _sha256(detay_yol)}})
    print(f"TAMAMLANDI: {len(ozetler)} varyant | {ozet_yol} | {detay_yol}", flush=True)
    print(f"MANIFEST: {manifest_yol}", flush=True)


if __name__ == "__main__":
    main()
