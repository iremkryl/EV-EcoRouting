"""P0.5: sentetik doğru profil vs A/B/C enerji modelleri.

Pilot:
python -u scripts/p0_5_ikiz_deneyi.py --ad kadikoy --tohum 0 --etiket pilot --puruz 1.5 --gurultu 3 --korelasyon 65 --sigma 0 30 --aralik 20 --n-cift 4

Tam deney tohumu: ... --ad kadikoy --tohum 0
Yalnızca SENTETIK arazi, TOPLAMSAL enerji; gerçek araç doğrulaması değildir.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pickle
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from evroute.birlesik_ikiz import (graf_sinir, sentetik_gercek_dem,
                                  sentetik_gozlem_dem)
from evroute.dem_ornekleme import dem_gauss_yumusat
from evroute.dizinler import DATA_PROCESSED, DATA_RAW, PROJECT_ROOT, REPORTS
from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.p0_5_profil import profil_model_graflari, karsilastir, kosullu_karar
from evroute.kenar_profili import ham_geometri_indeksi
from evroute.sentetik_ikiz import varyant_grafi, rastgele_yollar


def _hash(path):
    dig = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            dig.update(chunk)
    return dig.hexdigest()


def _validate_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ad", choices=("uskudar", "kadikoy"), required=True)
    p.add_argument("--tohum", type=int, required=True)
    p.add_argument("--etiket", default="tam")
    p.add_argument("--puruz", type=float, nargs="+", default=[0.0, 1.5])
    p.add_argument("--gurultu", type=float, nargs="+", default=[1.0, 3.0])
    p.add_argument("--korelasyon", type=float, nargs="+", default=[65.0, 90.0])
    p.add_argument("--sigma", type=float, nargs="+", default=[0.0, 30.0, 45.0])
    p.add_argument("--aralik", type=float, nargs="+", default=[20.0, 30.0])
    p.add_argument("--n-cift", type=int, default=10)
    p.add_argument("--min-yol-m", type=float, default=1000.0)
    p.add_argument("--epsilon", type=float, default=2.0)
    p.add_argument("--devam", action="store_true", help="Kesilmiş aynı tohumu tamamla")
    a = p.parse_args()
    if a.tohum < 0 or a.n_cift < 1 or a.min_yol_m <= 0 or a.epsilon < 0:
        p.error("Geçersiz genel parametreler")
    if not a.etiket.replace("_", "").isalnum():
        p.error("Etiket yalnızca harf, rakam, alt çizgi")
    for field in ("puruz", "gurultu", "korelasyon", "sigma", "aralik"):
        val = getattr(a, field)
        if not val or len(set(val)) != len(val) or any(not np.isfinite(x) or x < 0 for x in val):
            p.error(field + " tekrarsız, sonlu, negatif olmayan olmalı")
    if min(a.korelasyon) <= 0 or min(a.aralik) <= 0:
        p.error("Korelasyon ve örnekleme adımı pozitif olmalı")
    return a


def _key(p, g, k, s, step):
    return "|".join(f"{n:g}" for n in (p, g, k, s, step))


def _csv_read_keys(path):
    if not path.exists():
        return set()
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig", newline="")))
    groups = {}
    for r in rows:
        key = _key(*(float(r[k]) for k in ("puruz_m", "gurultu_m", "korelasyon_m", "sigma_m", "aralik_m")))
        groups.setdefault(key, []).append(r["model"])
    bad = {k: v for k, v in groups.items() if sorted(v) != ["A", "B", "C"]}
    if bad:
        raise RuntimeError(f"Kısmi/çift yazılmış senaryolar var; dosyayı koru, elle düzeltme: {bad}")
    return set(groups)


def _append_batch(path, rows):
    """Tek senaryo batch append: mevcut CSV'nin yerini DEĞİŞTİRMEZ (WinError 5 azaltımı)."""
    import time as _time
    fieldnames = list(rows[0])
    for i in range(15):
        try:
            with path.open("a", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames)
                if f.tell() == 0:
                    w.writeheader()
                w.writerows(rows)
                f.flush()
            return
        except PermissionError:
            if i == 14:
                raise
            _time.sleep(0.3*(i+1))


def main():
    a = _validate_args()
    REPORTS.mkdir(parents=True, exist_ok=True)
    prefix = f"p0_5_{a.ad}_{a.etiket}_tohum{a.tohum}"
    path = REPORTS / f"{prefix}_sonuc.csv"
    manifest = REPORTS / f"{prefix}_manifest.json"
    graph_path = DATA_PROCESSED / f"{a.ad}_yuksek.pkl"
    osm_path = DATA_RAW / f"{a.ad}_yol_agi.graphml"
    for f in (graph_path, osm_path):
        if not f.is_file():
            raise SystemExit(f"Eksik girdi: {f}")
    cfg = {"asama":"P0.5", "ilce":a.ad, "tohum":a.tohum, "etiket":a.etiket,
           "puruz_m":a.puruz, "gurultu_m":a.gurultu,
           "korelasyon_m":a.korelasyon, "sigma_m":a.sigma,
           "aralik_m":a.aralik, "epsilon_m":a.epsilon,
           "n_cift":a.n_cift, "min_yol_m":a.min_yol_m,
           "dogru_profil_adimi_m":10.0,
           "optimizasyon":"TOPLAMSAL",
           "uyari":"Ön yazılı eşikler geçici ve danışman onayı bekliyor. Gerçek araç tüketimi doğrulanmadı.",
           "kaynak_sha256": {str(f.relative_to(PROJECT_ROOT)):_hash(f) for f in (graph_path,osm_path)},
           "kod_sha256": {x:_hash(PROJECT_ROOT/x) for x in
                            ("src/evroute/p0_5_profil.py", "scripts/p0_5_ikiz_deneyi.py")}}
    if path.exists() or manifest.exists():
        if not a.devam or not manifest.exists():
            raise SystemExit(f"Dosya mevcut: {prefix}. Tamamlamak için --devam veya başka --etiket")
        old = json.loads(manifest.read_text(encoding="utf-8"))
        for k,v in cfg.items():
            if old.get(k) != v:
                raise SystemExit(f"--devam reddedildi: manifest uyumsuz anahtar {k}")
        completed = _csv_read_keys(path)
    else:
        completed = set()
    with graph_path.open("rb") as f:
        G0 = pickle.load(f)
    idx = ham_geometri_indeksi(osm_path)
    sinir, lon0, lat0 = graf_sinir(G0)
    yollar = rastgele_yollar(G0, n_cift=3*a.n_cift, tohum=a.tohum,
                            min_uzunluk_m=a.min_yol_m)
    odler = []
    for path_od in yollar:
        pair = (path_od[0], path_od[-1])
        if pair not in odler:
            odler.append(pair)
        if len(odler) == a.n_cift:
            break
    if len(odler) < a.n_cift:
        raise RuntimeError("Yeterli yol çifti bulunamadı")
    n_all = len(a.puruz)*len(a.gurultu)*len(a.korelasyon)*len(a.sigma)*len(a.aralik)
    start = time.monotonic()
    print(f"{a.ad} tohum={a.tohum}: {len(completed)}/{n_all} senaryo mevcut, OD={len(odler)}", flush=True)
    manifest.write_text(json.dumps({**cfg, "durum":"CALISIYOR", "tamamlanan":len(completed)},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    for p in a.puruz:
        truth_dem = sentetik_gercek_dem(sinir, lon0, lat0, a.tohum, p)
        truth_graph = varyant_grafi(G0, truth_dem, "ham", 0, lat0)
        enerji_ozniteliklerini_ekle(truth_graph)
        for g in a.gurultu:
            for k in a.korelasyon:
                obs_dem = sentetik_gozlem_dem(truth_dem, sinir, lat0, a.tohum, g, k)
                for s in a.sigma:
                    dem = dem_gauss_yumusat(obs_dem, s, lat0) if s else obs_dem
                    Gobs = varyant_grafi(G0, dem, "ham", 0, lat0)
                    enerji_ozniteliklerini_ekle(Gobs)
                    for step in a.aralik:
                        key = _key(p,g,k,s,step)
                        if key in completed:
                            continue
                        graphs, diag = profil_model_graflari(
                            Gobs, truth_graph, idx, dem, truth_dem,
                            aralik_m=step, epsilon_m=a.epsilon)
                        results, _ = karsilastir(graphs, odler)
                        choice = kosullu_karar(results)
                        common = {"ilce":a.ad, "tohum":a.tohum,
                                  "puruz_m":p, "gurultu_m":g,"korelasyon_m":k,
                                  "sigma_m":s, "aralik_m":step,
                                  "epsilon_m":a.epsilon, "n_ozel_kenar":diag["n_ozel_kenar"],
                                  "min_indirgenmis_j":diag["minimum_indirgenmis_j"],
                                  "hucre_karari":choice}
                        batch = [{**common, **r} for r in results]
                        _append_batch(path, batch)
                        completed.add(key)
                        print(f"  {len(completed)}/{n_all} puruz={p:g} gurultu={g:g} korelasyon={k:g} "
                              f"sigma={s:g} aralik={step:g} karar={choice}", flush=True)
    if len(completed) != n_all:
        raise AssertionError("Senaryolar eksik")
    manifest.write_text(json.dumps({**cfg, "durum":"TAMAMLANDI", "tamamlanan":len(completed),
                                    "sonuc_sha256":_hash(path),
                                    "toplam_sure_s":round(time.monotonic()-start,2),
                                    "bitis_utc":datetime.now(timezone.utc).isoformat()},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TAMAMLANDI: {len(completed)} senaryo (x3 model)\n{path}\n{manifest}", flush=True)

if __name__ == "__main__":
    main()
