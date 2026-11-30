"""D5d: Aynı OSM düğümlerinde iki yükseklik ürününün karşılaştırılması.

Sonuçlar DEM UYUŞMAZLIĞINI ölçer; tek tek ürünlerin gerçeğe göre hatası,
standart sapması veya doğru sigma değeri olarak yorumlanmamalıdır.
Copernicus (EGM2008) ve SRTM (EGM96) düşey datumları henüz dönüşmüş değildir.
"""
from __future__ import annotations

import math
import numpy as np


def _istat(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if not len(x):
        return {"n": 0, "medyan": None, "rmse": None, "p90_mutlak": None}
    return {"n": int(len(x)), "medyan": float(np.median(x)),
            "rmse": float(np.sqrt(np.mean(x**2))),
            "p90_mutlak": float(np.percentile(np.abs(x), 90))}


def _egim_orani(g, L, kisa, uzun):
    k = np.asarray(kisa(L), bool) & np.isfinite(g)
    u = np.asarray(uzun(L), bool) & np.isfinite(g)
    if not k.any() or not u.any():
        return None
    payda = float(np.median(np.abs(g[u])))
    return (float(np.median(np.abs(g[k])) / payda) if payda > 1e-12 else None)


def dem_karsilastir(G, cop_dem, srtm_dem, en_az_gecerli_pay=0.95) -> dict:
    """Yüksekliği iki DEM'den aynı noktalarda örnekler; karşılaştırır, grafı DEĞİŞTİRMEZ."""
    dugumler = list(G.nodes)
    if not dugumler:
        raise ValueError('Grafın düğümü yok')
    lon = np.asarray([G.nodes[n]['boylam'] for n in dugumler], dtype=float)
    lat = np.asarray([G.nodes[n]['enlem'] for n in dugumler], dtype=float)
    hc = np.asarray(cop_dem.ornekle(lon, lat), dtype=float)
    hs = np.asarray(srtm_dem.ornekle(lon, lat), dtype=float)
    ok = np.isfinite(hc) & np.isfinite(hs)
    pay = float(ok.mean())
    if pay < en_az_gecerli_pay:
        raise ValueError(f'Geçerli ortak yükseklik payı yetersiz: {pay:.2%} '
                         f'(minimum {en_az_gecerli_pay:.2%}); sınır/nodata/datum kontrolü gerekli')
    delta = hc[ok] - hs[ok]  # Copernicus eksi SRTM
    median = float(np.median(delta))
    # Denklem yalnızca bir ofset ayıklama TANISI; EGM96 -> EGM2008 dönüşümü değildir.
    merkez = delta - median
    lat0 = float(lat[ok].mean())
    x = (lon[ok] - float(lon[ok].mean())) * 111320.0 * math.cos(math.radians(lat0))
    y = (lat[ok] - lat0) * 111132.0
    A = np.stack((np.ones_like(x), x, y), axis=1)
    b, *_ = np.linalg.lstsq(A, delta, rcond=None)
    duzlem_artigi = delta - A @ b

    idx = {n: i for i, n in enumerate(dugumler)}
    kenarlar = [(u, v, d) for u, v, d in G.edges(data=True)
               if ok[idx[u]] and ok[idx[v]] and float(d['uzunluk_m']) > 0]
    uzunluk = np.array([float(d['uzunluk_m']) for _, _, d in kenarlar], dtype=float)
    gc = np.array([(hc[idx[v]] - hc[idx[u]]) / L for (u, v, _), L in zip(kenarlar, uzunluk)])
    gs = np.array([(hs[idx[v]] - hs[idx[u]]) / L for (u, v, _), L in zip(kenarlar, uzunluk)])
    tk = np.array([bool(d.get('tunnel') or d.get('bridge')) for _, _, d in kenarlar])
    fark = gc - gs

    def oranlar(g):
        return {
            'd4a_kisa_lt20_uzun_90_200': _egim_orani(g, uzunluk, lambda L: L < 20, lambda L: (L >= 90) & (L < 200)),
            'd5b_kisa_lt30_uzun_ge90': _egim_orani(g, uzunluk, lambda L: L < 30, lambda L: L >= 90),
        }

    def fark_istat(m):
        return _istat(fark[m])

    return {
        'urunler': {'copernicus': 'Copernicus GLO-30 (EGM2008)', 'srtm': 'NASA SRTMGL1 V003 (EGM96)'},
        'uyari': 'Yatayda ortak örnekleme; düşey datum dönüşümü yok. Fark gerçek hata veya gerçek gürültü σ değildir.',
        'n_dugum': len(dugumler), 'n_ortak_dugum': int(ok.sum()), 'ortak_dugum_payi': pay,
        'yukseklik_farki_cop_eksi_srtm': {
            'ham': _istat(delta),
            'medyan_ofset_m': median,
            'medyan_ofset_cikarilmis': _istat(merkez),
            'duzlem_cikarilmis': _istat(duzlem_artigi),
            'duzlem_katsayilari': {'sabit_m': float(b[0]), 'dogu_metre_basina': float(b[1]),
                                   'kuzey_metre_basina': float(b[2])},
        },
        'kenar': {
            'n': len(kenarlar), 'n_tunel_kopru': int(tk.sum()),
            'egim_farki_tum': fark_istat(np.ones(len(kenarlar), dtype=bool)),
            'egim_farki_ozel_haric': fark_istat(~tk),
            'egim_farki_30m_ustu': fark_istat(uzunluk >= 30),
            'egim_farki_90m_ustu': fark_istat(uzunluk >= 90),
            'cop_mutlak_egim_p90': (float(np.percentile(np.abs(gc), 90)) if len(gc) else None),
            'srtm_mutlak_egim_p90': (float(np.percentile(np.abs(gs), 90)) if len(gs) else None),
            'cop_egim_oranlari': oranlar(gc), 'srtm_egim_oranlari': oranlar(gs),
            'cop_pay_mutlak_egim_gt25': (float((np.abs(gc) > 0.25).mean()) if len(gc) else None),
            'srtm_pay_mutlak_egim_gt25': (float((np.abs(gs) > 0.25).mean()) if len(gs) else None),
        },
    }
