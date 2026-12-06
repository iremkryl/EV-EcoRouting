"""P0.2: Copernicus - SRTM fark alanının deneysel semivariogramı.

ÖNEMLİ: Fark alanı iki veri ürününün uyuşmazlığıdır. Onun standart sapması,
semivariogramı veya korelasyon ölçeği, tek başına herhangi bir DEM'in
GERÇEK hatası ya da gürültü parametresi olarak tanımlanamaz.

Yalnız İstanbul çevresi için yerel metre yaklaşımı kullanılır (~41 N).
"""
from __future__ import annotations

import math
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

MESAFE_SINIRLARI_M = (0.0, 15.0, 30.0, 45.0, 60.0, 90.0, 120.0, 160.0,
                      220.0, 300.0, 400.0)


def _metre_koordinat(lon: np.ndarray, lat: np.ndarray):
    """Küçük şehir ölçeğinde yaklaşık projeksiyon (kesin jeodezik mesafe değil)."""
    lat0 = float(np.mean(lat))
    return np.column_stack(((lon - np.mean(lon)) * 111320.0 * math.cos(math.radians(lat0)),
                            (lat - lat0) * 111132.0))


def fark_istatistikleri(h_cop, h_srtm):
    """Ham, ORTALAMA-merkezli ve MEDYAN-merkezli RMSE birbirinden ayrıdır."""
    hc, hs = np.asarray(h_cop, float), np.asarray(h_srtm, float)
    if hc.shape != hs.shape:
        raise ValueError('İki yükseklik dizisinin şekilleri aynı olmalı')
    ok = np.isfinite(hc) & np.isfinite(hs)
    if not np.any(ok):
        raise ValueError('Karşılaştırılacak geçerli ortak düğüm yok')
    f = hc[ok] - hs[ok]
    ort = float(np.mean(f))
    med = float(np.median(f))
    return {
        'n_toplam': int(hc.size), 'n_ortak': int(ok.sum()),
        'ortak_pay': float(np.mean(ok)),
        'ham_rmse_m': float(np.sqrt(np.mean(f*f))),
        'ortalama_ofset_m': ort, 'medyan_ofset_m': med,
        'ortalama_ofset_cikmis_rmse_m': float(np.sqrt(np.mean((f-ort)**2))),
        'medyan_ofset_cikmis_rmse_m': float(np.sqrt(np.mean((f-med)**2))),
        'p90_mutlak_ortalama_merkezli_m': float(np.percentile(np.abs(f-ort), 90)),
    }


def deneysel_semivariogram(lon, lat, fark, *, tohum=0, en_cok_dugum=1600,
                            en_cok_cift=250000, sinirlar_m=MESAFE_SINIRLARI_M,
                            en_az_cift=25):
    """Örneklenmiş OSM düğümlerinde γ(h)=0.5*E[(Δz(x)-Δz(x+h))²].

    Çiftler yönsüz ve tekrarsız seçilir. Aynı düğümün iki yöndeki yol kenarı
    iki gözlem sayılmaz. OSM düğüm yoğunluğu homojen değildir; sonuç yola
    yakın örnekleme dağılımıyla ağırlıklanır. Nokta koordinatlarını önce
    örneklemek, yoğun bölgelerdeki ağırlığı tümüyle ortadan kaldırmaz.
    """
    lon, lat, fark = (np.asarray(x, dtype=float).ravel() for x in (lon, lat, fark))
    if not (len(lon) == len(lat) == len(fark)):
        raise ValueError('lon, lat, fark aynı sayıda eleman içermeli')
    if en_cok_dugum < 2 or en_cok_cift < 1:
        raise ValueError('Örnekleme üst sınırları pozitif olmalı')
    bounds = np.asarray(sinirlar_m, float)
    if len(bounds) < 3 or not np.all(np.diff(bounds) > 0) or bounds[0] < 0:
        raise ValueError('Mesafe bantları artan ve pozitif olmalı')
    valid = np.isfinite(lon) & np.isfinite(lat) & np.isfinite(fark)
    lon, lat, fark = lon[valid], lat[valid], fark[valid]
    if len(fark) < 2:
        raise ValueError('En az iki geçerli düğüm gerekli')
    rng = np.random.default_rng(tohum)
    if len(fark) > en_cok_dugum:
        idx = np.sort(rng.choice(len(fark), size=en_cok_dugum, replace=False))
        lon, lat, fark = lon[idx], lat[idx], fark[idx]
    xy = _metre_koordinat(lon, lat)
    pairs = cKDTree(xy).query_pairs(float(bounds[-1]), output_type='ndarray')
    n_bulunan = len(pairs)
    if len(pairs) > en_cok_cift:
        pairs = pairs[rng.choice(len(pairs), size=en_cok_cift, replace=False)]
    if len(pairs):
        dx = xy[pairs[:, 0]] - xy[pairs[:, 1]]
        r = np.sqrt(np.sum(dx*dx, axis=1))
        gamma = 0.5 * (fark[pairs[:, 0]] - fark[pairs[:, 1]])**2
    else:
        r, gamma = np.empty(0), np.empty(0)
    satirlar = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        mask = (r >= a) & (r < b)
        n = int(mask.sum())
        satirlar.append({
            'alt_m': float(a), 'ust_m': float(b), 'merkez_m': float((a+b)/2),
            'n_cift': n, 'ortalama_uzaklik_m': float(np.mean(r[mask])) if n else None,
            'semivaryans_m2': float(np.mean(gamma[mask])) if n >= en_az_cift else None,
        })
    return {
        'tohum': int(tohum), 'ornek_dugum': int(len(fark)),
        'toplam_uygun_cift': int(n_bulunan), 'secilen_cift': int(len(pairs)),
        'min_cift_esigi': int(en_az_cift), 'bantlar': satirlar,
    }


def _gamma_modeli(h, nugget, partial, scale):
    return nugget + partial * (1.0 - np.exp(-h / scale))


def semivariogram_modeli_uydur(deney):
    """Üstel semivariogram (tanısal uyum, doğrulanmış fiziksel hata modeli DEĞİL).

    γ(h)=nugget+partial_sill*(1-exp(-h/a)); pratik range95 ≈ 3a.
    Fit platosu 400 m içinde belirgin değilse parametre güvenilir kabul edilmez.
    """
    sat = [r for r in deney['bantlar'] if r['semivaryans_m2'] is not None]
    if len(sat) < 5:
        return {'durum': 'yetersiz_bant', 'n_kullanilan_bant': len(sat)}
    h = np.array([r['ortalama_uzaklik_m'] for r in sat], float)
    g = np.array([r['semivaryans_m2'] for r in sat], float)
    n = np.array([r['n_cift'] for r in sat], float)
    if float(np.max(g)) < 1e-10:
        return {'durum': 'sabit_fark', 'n_kullanilan_bant': len(sat),
                'nugget_m2': 0.0, 'partial_sill_m2': 0.0, 'range95_m': None}
    gmax = float(np.max(g))
    # Bantlardaki farklı çift sayıları için ağırlık; yoğun bantların etkisi
    # sınırlı tutularak tüm mesafe ölçeklerinin uyuma katkısı korunur.
    w = np.sqrt(n / max(1.0, float(np.max(n))))

    def residual(p):
        return w * (_gamma_modeli(h, *p) - g) / gmax

    fits = []
    for a0 in (20.0, 60.0, 150.0, 400.0):
        result = least_squares(residual, [max(0., float(g[0])*0.5), gmax, a0],
                               bounds=([0., 0., 2.0],
                                       [gmax*3., gmax*20., 2000.0]),
                               max_nfev=2000)
        if result.success and np.all(np.isfinite(result.x)):
            fits.append(result)
    if not fits:
        return {'durum': 'uyum_basarisiz', 'n_kullanilan_bant': len(sat)}
    best = min(fits, key=lambda f: float(np.sum(f.fun*f.fun)))
    nugget, partial, scale = map(float, best.x)
    rng95 = -math.log(0.05)*scale
    # Uzamsal katkı neredeyse sıfırsa ölçek tanımlanamaz; herhangi bir
    # fit range'i raporlamak sahte kesinlik üretir.
    if partial / max(nugget + partial, 1e-12) < 0.05:
        return {'durum': 'uzamsal_yapi_belirlenemedi', 'n_kullanilan_bant': len(sat),
                'nugget_m2': nugget, 'partial_sill_m2': partial, 'range95_m': None}
    # Range95 bant dışına taşıyorsa korelasyonun ne kadar uzadığı belirlenemez.
    status = 'plato_gozlenmedi_ust_sinir_belirsiz' if rng95 > max(h) else 'tanisal_uyum'
    return {
        'durum': status, 'n_kullanilan_bant': len(sat), 'nugget_m2': nugget,
        'partial_sill_m2': partial, 'toplam_sill_m2': nugget+partial,
        'scale_a_m': scale, 'range95_m': rng95,
        'agirlikli_kare_hata': float(np.mean(best.fun*best.fun)),
        'uyari': 'Diferans alanın model uyumudur; DEM başına hata ve güvenilir gerçek korelasyon değildir.',
    }


def coklu_tohum_degerlendir(lon, lat, fark, *, tohumlar=(0, 1, 2),
                            en_cok_dugum=1600, en_cok_cift=250000):
    denemeler = []
    for tohum in tohumlar:
        deney = deneysel_semivariogram(lon, lat, fark, tohum=tohum,
                                      en_cok_dugum=en_cok_dugum,
                                      en_cok_cift=en_cok_cift)
        denemeler.append({'tohum': int(tohum), 'deney': deney,
                          'fit': semivariogram_modeli_uydur(deney)})
    gecerli = [t['fit']['range95_m'] for t in denemeler
               if t['fit']['durum'] == 'tanisal_uyum' and t['fit'].get('range95_m') is not None]
    return {'tekrarlar': denemeler,
            'guvenilir_uyum_sayisi': len(gecerli),
            'range95_m_medyan': float(np.median(gecerli)) if gecerli else None,
            'range95_m_minmax': ([float(np.min(gecerli)), float(np.max(gecerli))]
                                  if gecerli else None),
            'not': '3 tohum, örnekleme kararlılığı içindir; istatistiksel bağımsız saha doğrulaması değildir.'}
