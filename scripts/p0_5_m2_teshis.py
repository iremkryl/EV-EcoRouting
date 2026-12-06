"""M2: Gerçek Copernicus grafında profilden gelen imzalı enerji farkı.

Mevcut P0.4 JSON'larında signed length stratification bulunmuyor.
Bu betik o özetlerden rakam uydurmak yerine kenar profillerini yeniden
hesaplar, tünel/köprü kenarlarını nihai profil uygulamasında maskeler.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pickle
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from evroute.dem_ornekleme import dem_gauss_yumusat
from evroute.dizinler import DATA_PROCESSED, DATA_RAW, PROJECT_ROOT, REPORTS
from evroute.gercek_dem import dem_yukle_graf_icin
from evroute.kenar_profili import ham_geometri_indeksi, profili_ekle
from evroute.p0_5_profil import ozel_kenar


def _hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _stats(x):
    if len(x) == 0:
        return None
    x = np.asarray(x, dtype=float)
    return {"n":int(len(x)), "medyan_imzali_j":float(np.median(x)),
            "p90_mutlak_j":float(np.percentile(np.abs(x), 90)),
            "pozitif_oran":float(np.mean(x>0))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ad", required=True, choices=("uskudar", "kadikoy", "besiktas", "kartal"))
    ap.add_argument("--sigma", type=int, required=True, choices=(0,30))
    ap.add_argument("--aralik", type=float, default=20.0)
    a = ap.parse_args()
    if a.aralik <= 0:
        ap.error("--aralik pozitif olmalı")
    energy_path = DATA_PROCESSED / f"{a.ad}_enerji_dem{a.sigma}.pkl"
    raw_path = DATA_RAW / f"{a.ad}_yol_agi.graphml"
    for p in (energy_path,raw_path):
        if not p.exists():
            raise SystemExit(f"Dosya yok: {p}")
    with energy_path.open("rb") as f:
        G=pickle.load(f)
    dem = dem_yukle_graf_icin(G)
    if a.sigma:
        lat0=np.mean([d["enlem"] for _,d in G.nodes(data=True)])
        dem=dem_gauss_yumusat(dem,a.sigma,float(lat0))
    idx=ham_geometri_indeksi(raw_path)
    diag=profili_ekle(G,idx,dem,aralik_m=a.aralik)
    bins=[(0,30,"0_30"),(30,100,"30_100"),(100,200,"100_200"),
          (200,500,"200_500"),(500,float("inf"),"500_plus")]
    groups={}
    special_m=0
    for _,_,d in G.edges(data=True):
        special=ozel_kenar(d)
        label=next(name for lo,hi,name in bins if lo<=d["uzunluk_m"]<hi)
        group=("tunel_kopru" if special else "diger", label)
        groups.setdefault(group,[]).append(float(d["profil_fark_j"]))
        if special:
            special_m+=1
            d["profil_batarya_j"] = d["batarya_j"]
    result={"asama":"M2", "ilce":a.ad, "sigma_m":a.sigma,
            "olusturuldu_utc":datetime.now(timezone.utc).isoformat(),
            "ozel_kenar_politikasi":"tünel/köprüde profil yerine uç-nokta enerjisi",
            "ozel_kenar_adedi":special_m,
            "yuzey_dem_profil_hesabi_tani":diag,
            "gruplar":[{"grup":group,"uzunluk_sinifi_m":label,
                        "profil_eksi_uc_nokta_ham_dem_j":_stats(xs),
                        "maske_sonrasi_kullanilan_fark_j":_stats([0.0]*len(xs) if group=="tunel_kopru" else xs)}
                       for (group,label),xs in sorted(groups.items())],
            "girdiler_sha256":{str(p.relative_to(PROJECT_ROOT)):_hash(p) for p in (energy_path, raw_path)},
            "uyari":"Bu, model farkıdır; gerçek ölçüm hatası değildir. Tünel/köprü profil farkı maskelendi."}
    REPORTS.mkdir(parents=True,exist_ok=True)
    out=REPORTS / f"p0_5_m2_{a.ad}_sigma{a.sigma}.json"
    if out.exists():
        raise SystemExit(f"Önceden çıktı var: {out}")
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"M2 TAMAMLANDI: {a.ad} sigma={a.sigma}; tünel/köprü {special_m}; dosya: {out}")

if __name__ == "__main__":
    main()
