"""D4a: DEM ve ağ verisi kalite tanılaması. Yalnızca okur; grafı değiştirmez."""
from __future__ import annotations

import math

import numpy as np

from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi, kirilma_egimi

WGS84_A = 6378137.0
WGS84_E2 = 0.00669437999014
KURE_YARICAPI_M = 6371009.0   # OSMnx küre yarıçapı olduğu VARSAYILIR (doğrulanmadı)
SINIRLAR = (0.0, 10.0, 20.0, 30.0, 45.0, 60.0, 90.0, 130.0, 200.0, 400.0, math.inf)


def kure_elipsoid_uc_oranlari(enlem_derece: float):
    """Küresel (haversine) uzunluğun elipsoidal uzunluğa oranı: (doğu-batı, kuzey-güney)."""
    s2 = math.sin(math.radians(enlem_derece)) ** 2
    w = 1.0 - WGS84_E2 * s2
    N = WGS84_A / math.sqrt(w)
    M = WGS84_A * (1.0 - WGS84_E2) / w ** 1.5
    return KURE_YARICAPI_M / N, KURE_YARICAPI_M / M


def uzunluk_oran_analizi(G) -> dict:
    oran, db = [], []
    for u, v, d in G.edges(data=True):
        if d["oklid_m"] <= 0:
            continue
        dx = G.nodes[v]["x"] - G.nodes[u]["x"]
        dy = G.nodes[v]["y"] - G.nodes[u]["y"]
        oran.append(d["uzunluk_m"] / d["oklid_m"])
        db.append(abs(dx) / math.hypot(dx, dy))
    oran = np.array(oran)
    db = np.array(db)
    isaret = oran < 0.999

    def ort(m):
        return float(oran[m].mean()) if m.any() else None

    return {
        "oran_min": float(oran.min()),
        "oran_p01": float(np.percentile(oran, 1)),
        "oran_p05": float(np.percentile(oran, 5)),
        "oran_medyan": float(np.median(oran)),
        "pay_lt_0_999": float(isaret.mean()),
        "pay_lt_0_997": float((oran < 0.997).mean()),
        "pay_lt_0_995": float((oran < 0.995).mean()),
        "pay_lt_0_99": float((oran < 0.99).mean()),
        "isaretlilerin_dogu_bati_payi_gt_0_7": (float((db[isaret] > 0.7).mean())
                                                 if isaret.any() else None),
        "ort_oran_dogu_bati_gt_0_8": ort(db > 0.8),
        "ort_oran_kuzey_guney_lt_0_3": ort(db < 0.3),
    }


def uc_egim_anatomisi(G, esik: float = 0.25, n_liste: int = 20) -> dict:
    secili = [(u, v, d) for u, v, d in G.edges(data=True) if abs(d["egim"]) > esik]
    if not secili:
        return {"esik": esik, "n": 0, "liste": []}
    L = np.array([d["uzunluk_m"] for _, _, d in secili])
    dh = np.array([abs(d["dh_m"]) for _, _, d in secili])
    hw = {}
    for _, _, d in secili:
        hw[d["highway"]] = hw.get(d["highway"], 0) + 1
    hw = dict(sorted(hw.items(), key=lambda kv: -kv[1])[:8])
    secili.sort(key=lambda t: -abs(t[2]["egim"]))
    liste = []
    for u, v, d in secili[:n_liste]:
        liste.append({
            "u": int(u), "v": int(v),
            "uzunluk_m": round(d["uzunluk_m"], 1), "dh_m": round(d["dh_m"], 2),
            "egim_yuzde": round(d["egim"] * 100, 1), "highway": d["highway"],
            "tunnel": bool(d["tunnel"]), "bridge": bool(d["bridge"]),
            "boylam_u": round(G.nodes[u]["boylam"], 6), "enlem_u": round(G.nodes[u]["enlem"], 6),
            "h_u": round(G.nodes[u]["yukseklik_m"], 1), "h_v": round(G.nodes[v]["yukseklik_m"], 1),
        })
    return {
        "esik": esik, "n": len(secili),
        "pay_tum_kenarlar": len(secili) / G.number_of_edges(),
        "pay_L_lt_30": float((L < 30).mean()), "pay_L_lt_60": float((L < 60).mean()),
        "L_medyan_m": float(np.median(L)), "dh_medyan_m": float(np.median(dh)),
        "pay_tunel_kopru": float(np.mean([bool(d["tunnel"] or d["bridge"])
                                          for _, _, d in secili])),
        "highway_sayilari": hw, "liste": liste,
    }


def dh_uzunluk_bagintisi(G) -> dict:
    L = np.array([d["uzunluk_m"] for _, _, d in G.edges(data=True)])
    dh = np.abs([d["dh_m"] for _, _, d in G.edges(data=True)])
    eg = np.abs([d["egim"] for _, _, d in G.edges(data=True)])
    satirlar = []
    for a, b in zip(SINIRLAR[:-1], SINIRLAR[1:]):
        m = (L >= a) & (L < b)
        if not m.any():
            continue
        satirlar.append({"L_alt": a, "L_ust": None if math.isinf(b) else b,
                         "n": int(m.sum()), "dh_medyan_m": float(np.median(dh[m])),
                         "dh_p90_m": float(np.percentile(dh[m], 90)),
                         "egim_medyan": float(np.median(eg[m]))})
    kisa = L < 20
    uzun = (L >= 90) & (L < 200)
    oran = None
    if kisa.any() and uzun.any() and np.median(eg[uzun]) > 0:
        oran = float(np.median(eg[kisa]) / np.median(eg[uzun]))
    return {"bin_tablosu": satirlar, "egim_orani_kisa_uzun": oran}


def negatif_enerji_payi(G, arac=REFERANS_ARAC, hiz_kmh: float = 50.0) -> dict:
    v = hiz_kmh / 3.6
    kirilma = kirilma_egimi(v, arac)
    n_enj = n_ana = 0
    for _, _, d in G.edges(data=True):
        e = kenar_enerjisi(d["uzunluk_m"], d["dh_m"], v, arac)
        n_enj += e.batarya_j < 0
        n_ana += d["egim"] < kirilma
    n = G.number_of_edges()
    return {"hiz_kmh": hiz_kmh, "kirilma_egimi": kirilma,
            "pay_negatif_enerjili": n_enj / n, "pay_egim_kirilma_alti": n_ana / n}


def ozgul_varyasyon_m_km(G) -> float:
    """Kenar başına toplam |dh| / toplam km (yükseklik profilinin 'pürüzlülüğü')."""
    toplam_dh = sum(abs(d["dh_m"]) for _, _, d in G.edges(data=True))
    toplam_km = sum(d["uzunluk_m"] for _, _, d in G.edges(data=True)) / 1000.0
    return toplam_dh / toplam_km
