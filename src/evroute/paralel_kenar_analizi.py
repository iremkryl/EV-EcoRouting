"""cokluyu_tekle() paralel kenarlarda EN KISA uzunluklu kenarı tutar. Bu analiz, atılan
alternatiflerin yol sınıfı, hız ve süre açısından ne kaybettirdiğini ÖLÇER (grafı değiştirmez)."""
from __future__ import annotations

import numpy as np

from evroute.hiz_tablosu import etiket_var_mi, hiz_belirle, ilk_highway


def paralel_kenar_analizi(M, zaman_esigi: float = 0.10) -> dict:
    gruplar = {}
    n_toplam = 0
    toplam_m = 0.0
    for u, v, d in M.edges(data=True):
        if u == v:
            continue
        L = float(d["length"])
        if L <= 0:
            continue
        gruplar.setdefault((u, v), []).append(d)
        n_toplam += 1
        toplam_m += L
    paralel = [g for g in gruplar.values() if len(g) > 1]
    sonuc = {"n_kenar_toplam": n_toplam, "n_ayri_cift": len(gruplar),
             "n_paralel_cift": len(paralel),
             "pay_paralel_cift": (len(paralel) / len(gruplar)) if gruplar else 0.0,
             "zaman_esigi": zaman_esigi}
    atilan_m = 0.0
    oranlar, kayiplar, sinif_f, tk_f = [], [], 0, 0
    for g in paralel:
        L = np.array([float(d["length"]) for d in g])
        hiz = np.array([hiz_belirle(d)[0] for d in g])
        t = L / (hiz / 3.6)
        tut = int(np.argmin(L))
        atilan_m += float(L.sum() - L[tut])
        oranlar.append(float(L.max() / L.min()))
        kayiplar.append(float(t[tut] / t.min() - 1.0))
        sinif_f += len({ilk_highway(d) for d in g}) > 1
        tk_f += len({(etiket_var_mi(d.get("tunnel")), etiket_var_mi(d.get("bridge")))
                     for d in g}) > 1
    n_p = len(paralel)
    sonuc.update({
        "atilan_km": atilan_m / 1000.0,
        "atilan_km_payi": (atilan_m / toplam_m) if toplam_m else 0.0,
        "uzunluk_orani_max": max(oranlar) if oranlar else None,
        "uzunluk_orani_p90": float(np.percentile(oranlar, 90)) if oranlar else None,
        "zaman_kaybi_max": max(kayiplar) if kayiplar else None,
        "pay_tutulan_yavas": (float(np.mean(np.array(kayiplar) > zaman_esigi)) if kayiplar else None),
        "pay_sinif_farkli": (sinif_f / n_p) if n_p else None,
        "pay_tunel_kopru_farkli": (tk_f / n_p) if n_p else None,
    })
    return sonuc
