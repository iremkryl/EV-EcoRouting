"""P0.3 beş tohum özetleri: eşik, U-eğrisi için keşifsel ipucu, SCR dışlanma payı.

 python scripts/p0_3_birlesik_ikiz_ozet.py --ad uskudar --etiket tam
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from evroute.dizinler import REPORTS


def tohumlari_birlestir(satirlar: list[dict], gereken_tohum=5):
    """Her tohum bağımsız tekrar, aynı OD'ler senaryo boyunca eşleştirilmiştir."""
    if not satirlar:
        raise ValueError("Boş sonuçlar")
    key_cols = ("puruz_m", "gurultu_m", "korelasyon_m", "sigma_m")
    groups = defaultdict(list)
    for r in satirlar:
        groups[tuple(float(r[k]) for k in key_cols)].append(r)
    keys = set(groups)
    all_seeds = {int(r["tohum"]) for r in satirlar}
    if len(all_seeds) != gereken_tohum:
        raise ValueError(f"Beklenen {gereken_tohum} tohum, bulunan {len(all_seeds)}: {all_seeds}")
    expected = {(p, g, k, s) for p in {x[0] for x in keys}
                for g in {x[1] for x in keys} for k in {x[2] for x in keys}
                for s in {x[3] for x in keys}}
    if keys != expected:
        raise ValueError("Eksik parametre kombinasyonları")
    summary = []
    for key in sorted(groups):
        a = groups[key]
        seeds = [int(x["tohum"]) for x in a]
        if sorted(seeds) != sorted(all_seeds):
            raise ValueError(f"Tohum eksik/tekrarlı: {key} {seeds}")

        def med(name):
            vals = [float(x[name]) for x in a if x[name] not in (None, "", "None")]
            return float(np.median(vals)) if vals else None

        def span(name):
            vals = [float(x[name]) for x in a if x[name] not in (None, "", "None")]
            return (float(np.min(vals)), float(np.max(vals))) if vals else (None, None)

        median_regret = med("pisman_norm_medyan")
        p90_regret = med("pisman_norm_p90")
        lo, hi = span("pisman_norm_p90")
        scr_gecerli = sum(int(x["n_scr_gecerli"]) for x in a)
        scr_toplam = sum(int(x["n_od"]) for x in a)
        summary.append({**dict(zip(key_cols, key)), "n_tohum": len(a),
                        "n_od_toplam": scr_toplam,
                        "pisman_norm_medyan_tohum_medyan": median_regret,
                        "pisman_norm_p90_tohum_medyan": p90_regret,
                        "pisman_norm_p90_tohum_min": lo,
                        "pisman_norm_p90_tohum_max": hi,
                        "tasarruf_hata_norm_mutlak_p90_tohum_medyan": med("tasarruf_hata_norm_mutlak_p90"),
                        "scr_medyan_tohum_medyan_kesifsel": med("scr_medyan"),
                        "scr_dislanan_pay": 1.0 - scr_gecerli / scr_toplam,
                        "kabul": median_regret <= 0.01 and p90_regret <= 0.05})
    # Her arazi/gürültü/korelasyon için önceden yazılmış EN KÜÇÜK sigma kuralı.
    groups2 = defaultdict(list)
    for r in summary:
        groups2[(r["puruz_m"], r["gurultu_m"], r["korelasyon_m"])].append(r)
    choices = []
    for (p, g, k), rs in sorted(groups2.items()):
        rs.sort(key=lambda x: x["sigma_m"])
        ok = [r for r in rs if r["kabul"]]
        # Post-hoc H6 göstergesi sadece keşifsel bir ipucu; kendi başına
        # doğrulama veya p-değeri sayılmaz. U yoksa da saklanır.
        errors = [r["tasarruf_hata_norm_mutlak_p90_tohum_medyan"] for r in rs]
        min_idx = int(np.argmin(errors))
        u_ipucu = (0 < min_idx < len(rs)-1 and errors[0] > errors[min_idx]
                   and errors[-1] > errors[min_idx])
        choices.append({"puruz_m": p, "gurultu_m": g, "korelasyon_m": k,
                        "secim_sigma_m": ok[0]["sigma_m"] if ok else None,
                        "karar": "ESIK_GECTI" if ok else "ARALIK_RAPORLA",
                        "n_gecen_sigma": len(ok),
                        "h6_u_ipucu_kesifsel": bool(u_ipucu),
                        "h6_en_kucuk_hata_sigma_m": rs[min_idx]["sigma_m"]})
    return summary, choices


def csv_yaz(path, rows):
    if not rows:
        raise ValueError("Boş rapor")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ad", required=True, choices=("uskudar", "kadikoy"))
    p.add_argument("--etiket", default="tam")
    p.add_argument("--tohum-sayisi", default=5, type=int)
    a = p.parse_args()
    rows = []
    kaynak_imza = None
    deney_ayar = None
    for seed in range(a.tohum_sayisi):
        prefix = f"p0_3_{a.ad}_{a.etiket}_tohum{seed}"
        report = REPORTS / f"{prefix}_ozet.csv"
        manifest = REPORTS / f"{prefix}_manifest.json"
        if not (report.exists() and manifest.exists()):
            raise SystemExit(f"Eksik rapor veya manifest: {prefix}")
        m = json.loads(manifest.read_text(encoding="utf-8"))
        if kaynak_imza is None:
            kaynak_imza = m["kaynaklar_sha256"]
            deney_ayar = {k: m[k] for k in ("puruz_m", "gurultu_m", "kernel_korelasyon_m",
                                            "sigma_dem_m", "n_cift", "bina_orani", "scr_tau_kesifsel_posthoc")}
        elif m["kaynaklar_sha256"] != kaynak_imza or any(m[k] != v for k, v in deney_ayar.items()):
            raise SystemExit(f"Farklı kod/graf veya deney ayarı: {prefix}")
        if m["durum"] != "TAMAMLANDI" or m["bitmis_senaryo"] != m["beklenen_senaryo"]:
            raise SystemExit(f"Tamamlanmamış deney: {prefix}")
        with report.open("r", encoding="utf-8-sig", newline="") as f:
            vals = list(csv.DictReader(f))
        if len(vals) != m["beklenen_senaryo"]:
            raise SystemExit(f"Eksik deney senaryosu: {prefix}")
        rows.extend(vals)
    summary, choices = tohumlari_birlestir(rows, gereken_tohum=a.tohum_sayisi)
    ek = "bes_tohum" if a.tohum_sayisi == 5 else f"{a.tohum_sayisi}_tohum"
    stem = f"p0_3_{a.ad}_{a.etiket}_{ek}"
    csv_yaz(REPORTS / f"{stem}_ozet.csv", summary)
    csv_yaz(REPORTS / f"{stem}_sigma_kararlari.csv", choices)
    print(f"{a.ad}: {len(summary)} kombinasyon; "
          f"{len(choices)} arazi/gürültü/korelasyon hücresi; "
          f"{sum(x['karar']=='ARALIK_RAPORLA' for x in choices)} hücrede sigma yok")
    print(f"KEŞİFSEL U ipucu: {sum(x['h6_u_ipucu_kesifsel'] for x in choices)}/{len(choices)}")
    print("YAZILDI:", REPORTS / f"{stem}_ozet.csv")
    print("YAZILDI:", REPORTS / f"{stem}_sigma_kararlari.csv")


if __name__ == "__main__":
    main()
