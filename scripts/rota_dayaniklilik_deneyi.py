"""D5b: gerçek İstanbul GRAF GEOMETRİSİ üzerinde sentetik arazi rota dayanıklılığı.

Çalıştırma örnekleri:
  python -u scripts/rota_dayaniklilik_deneyi.py --ad uskudar --tohum 0 --etiket pilot --n-cift 8 --gurultu 3 --korelasyon 30 --sigma 0 30 45
  python -u scripts/rota_dayaniklilik_deneyi.py --ad uskudar --tohum 0

Tam deney 1 tohum x 3 gürültü x 3 korelasyon x 6 sigma = 54 varyanttır.
Çıktılar yalnızca BİLİNEN sentetik arazi içindir; gerçek enerji tasarrufu değildir.
"""
import argparse
import csv
import pickle
import time
from pathlib import Path

from evroute.dem_karolari import KOK
from evroute.dizinler import REPORTS
from evroute.rota_dayanikliligi import (referanslari_hazirla, tek_senaryo,
                                        yeryuzu_hatasi_uret)


def _csv_yaz(yol, satirlar):
    if not satirlar:
        raise ValueError("Boş CSV yazılamaz")
    yol.parent.mkdir(parents=True, exist_ok=True)
    # Her varyant sonunda dosyayı güncelleriz: yarıda kesilse de bitenler kaybolmaz.
    gecici = yol.with_suffix(yol.suffix + ".tmp")
    with gecici.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)
    gecici.replace(yol)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ad", required=True, choices=("uskudar", "kadikoy"))
    ap.add_argument("--tohum", type=int, required=True)
    ap.add_argument("--etiket", default="tam", help="pilot/tam gibi benzersiz çıktı etiketi")
    ap.add_argument("--gurultu", type=float, nargs="+", default=[1.0, 3.0, 6.0])
    ap.add_argument("--korelasyon", type=float, nargs="+", default=[15.0, 30.0, 90.0])
    ap.add_argument("--sigma", type=float, nargs="+", default=[0.0, 20.0, 30.0, 45.0, 60.0, 80.0])
    ap.add_argument("--n-cift", type=int, default=20)
    ap.add_argument("--bina-orani", type=float, default=0.03)
    ap.add_argument("--uzerine-yaz", action="store_true")
    a = ap.parse_args()
    if a.tohum < 0 or a.n_cift < 2 or not a.etiket.replace("_", "").isalnum():
        ap.error("tohum>=0, n-cift>=2 ve etiket yalnızca harf/rakam/altçizgi olmalı")
    if (not a.gurultu or any(x < 0 for x in a.gurultu)
            or any(x <= 0 for x in a.korelasyon)
            or any(x < 0 for x in a.sigma)
            or not 0 <= a.bina_orani <= 1):
        ap.error("Geçersiz gürültü/korelasyon/sigma/bina oranı")
    if len(a.gurultu) != len(set(a.gurultu)) or len(a.korelasyon) != len(set(a.korelasyon)) or len(a.sigma) != len(set(a.sigma)):
        ap.error("Tekrarlı deney parametresi bulunuyor")
    REPORTS.mkdir(parents=True, exist_ok=True)
    kok = f"d5b_{a.ad}_{a.etiket}_tohum{a.tohum}"
    ozet_yol = REPORTS / f"{kok}_ozet.csv"
    detay_yol = REPORTS / f"{kok}_detay.csv"
    if not a.uzerine_yaz and (ozet_yol.exists() or detay_yol.exists()):
        raise SystemExit("Önceki çıktı mevcut; yanlışlıkla üzerine yazılmıyor. "
                         "Yeni --etiket kullan veya açıkça --uzerine-yaz ver.")
    with (KOK / "data" / "processed" / f"{a.ad}_yuksek.pkl").open("rb") as f:
        G = pickle.load(f)
    t0 = time.perf_counter()
    G_dogru, sinir, lon0, lat0, odler = referanslari_hazirla(G, a.tohum, a.n_cift)
    print(f"{a.ad}: tohum {a.tohum}, OD sayısı={len(odler)}, "
          f"varyant={len(a.gurultu)*len(a.korelasyon)*len(a.sigma)}", flush=True)
    ozetler, detaylar = [], []
    for g in a.gurultu:
        for k in a.korelasyon:
            dem = yeryuzu_hatasi_uret(sinir, lon0, lat0, g, k, a.tohum, a.bina_orani)
            for s in a.sigma:
                z0 = time.perf_counter()
                ozet, satirlar = tek_senaryo(G, G_dogru, odler, dem, s, lat0)
                meta = {"ilce": a.ad, "tohum": a.tohum, "gurultu_m": g,
                        "korelasyon_m": k, "sigma_m": s,
                        "bina_orani": (a.bina_orani if g > 0 else 0.0),
                        "n_istenen_od": a.n_cift, "referans": "analitik_sentetik_arazi",
                        "hiz_referansi": "sentetik_dogru_graftaki_en_hizli"}
                ozetler.append({**meta, **ozet})
                detaylar.extend({**meta, **r} for r in satirlar)
                _csv_yaz(ozet_yol, ozetler)
                _csv_yaz(detay_yol, detaylar)
                print(f"g={g:g}m k={k:g}m sigma={s:g}m | "
                      f"pisman P90={100*ozet['pisman_norm_p90']:.3f}% "
                      f"tasarruf hata |P90|={100*ozet['tasarruf_hata_norm_mutlak_p90']:.3f}% "
                      f"OD={ozet['n_od']} süre={time.perf_counter()-z0:.1f}s", flush=True)
    print("TAMAMLANDI:", ozet_yol, "|", detay_yol, flush=True)
    print(f"Toplam süre: {time.perf_counter()-t0:.1f} s", flush=True)


if __name__ == "__main__":
    main()
