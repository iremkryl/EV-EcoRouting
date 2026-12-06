"""P0.5 beş tohumun özet tablosu (graf gerektirmez).

python scripts/p0_5_ozet.py --ad kadikoy --etiket tam
"""
from __future__ import annotations
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from evroute.dizinler import REPORTS
from evroute.p0_5_profil import kosullu_karar

PARAMS=("puruz_m","gurultu_m","korelasyon_m","sigma_m","aralik_m")
METRICS=("medyan_abs_hata_norm","p90_abs_hata_norm","medyan_imzali_hata_norm",
         "p90_pisman_norm","medyan_pisman_norm","rota_tam_eslesme_pay")


def birlestir(rows, tohum_sayisi):
    groups=defaultdict(list)
    for row in rows:
        k=tuple(float(row[x]) for x in PARAMS)
        groups[k, row["model"]].append(row)
    keys=sorted({k for k,_ in groups})
    result=[]
    for k in keys:
        model_rows=[]
        for model in ("A","B","C"):
            group=groups[k, model]
            if len(group)!=tohum_sayisi or {int(r["tohum"]) for r in group}!=set(range(tohum_sayisi)):
                raise ValueError(f"Tohum eksik/tekrarlı: {k} {model} {len(group)}")
            stat={m:float(np.median([float(x[m]) for x in group])) for m in METRICS}
            model_rows.append({"model":model,**stat})
        decision=kosullu_karar(model_rows)
        for r in model_rows:
            result.append(dict(zip(PARAMS,k),**r,hucre_karari=decision,n_tohum=tohum_sayisi))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ad",choices=("uskudar","kadikoy"),required=True)
    p.add_argument("--etiket",default="tam")
    p.add_argument("--n-tohum",type=int,default=5)
    a=p.parse_args()
    if a.n_tohum<=0:
        p.error("n-tohum pozitif olmalı")
    rows=[]
    base=None
    for seed in range(a.n_tohum):
        prefix=f"p0_5_{a.ad}_{a.etiket}_tohum{seed}"
        manifest=REPORTS/f"{prefix}_manifest.json"
        data=REPORTS/f"{prefix}_sonuc.csv"
        if not manifest.exists() or not data.exists():
            raise SystemExit(f"Eksik tohum dosyası: {prefix}")
        m=json.loads(manifest.read_text(encoding="utf-8"))
        if m.get("durum")!="TAMAMLANDI":
            raise SystemExit(f"Tohum tamamlanmamış: {prefix}")
        compare={k:v for k,v in m.items() if k in
                 ("asama","ilce","etiket","puruz_m","gurultu_m","korelasyon_m",
                  "sigma_m","aralik_m","epsilon_m","n_cift","min_yol_m",
                  "dogru_profil_adimi_m","optimizasyon","kaynak_sha256","kod_sha256")}
        if base is None: base=compare
        elif base!=compare: raise SystemExit(f"Manifest uyumsuz: {prefix}")
        with data.open(encoding="utf-8-sig",newline="") as f:
            loaded=list(csv.DictReader(f))
        if len(loaded)!=int(m["tamamlanan"])*3:
            raise SystemExit(f"Eksik CSV satırı: {prefix}")
        rows.extend(loaded)
    combined=birlestir(rows,a.n_tohum)
    output=REPORTS/f"p0_5_{a.ad}_{a.etiket}_{a.n_tohum}tohum_ozet.csv"
    if output.exists():
        raise SystemExit(f"Özet zaten var: {output}")
    with output.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(combined[0]))
        writer.writeheader()
        writer.writerows(combined)
    counts={choice:len({tuple(x[p] for p in PARAMS) for x in combined if x["hucre_karari"]==choice})
            for choice in sorted({x["hucre_karari"] for x in combined})}
    print(f"TAMAMLANDI: {len(combined)//3} koşul x3 model | kararlar: {counts}\n{output}")

if __name__=="__main__":
    main()
