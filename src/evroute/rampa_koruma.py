"""D5c: 1 yay-saniye rasterda kısa tepe-vadi çevrimlerinin DEM Gauss ile korunması.

Gürültüsüz, bilinen sinusoidal yükseklik alanı kullanır. Frekans analizi;
gerçek yol doğrulaması veya gerçek arazi eğim ölçümü DEĞİLDİR.
Rampa tepe eğimi %20'ye göre genlik ayarlanır: A=0.20*lambda/(2*pi).
İki ayrı kayıp ölçülür: raster Gauss ve rasterın çift doğrusal örneklemesi.
"""
from __future__ import annotations

import math
import numpy as np
from evroute.dem_ornekleme import DemDizisi, dem_gauss_yumusat

M_ENLEM = 111132.0
M_BOYLAM = 111320.0
ADIM = 1.0 / 3600.0


def genlik_m(dalga_boyu_m: float, azami_egim: float = 0.20) -> float:
    if dalga_boyu_m <= 0 or azami_egim <= 0:
        raise ValueError("dalga_boyu_m ve azami_egim pozitif olmalı")
    return azami_egim * dalga_boyu_m / (2 * math.pi)


def sinus_rampa_dem(dalga_boyu_m: float, yon: str, faz_rad: float = 0.0,
                     enlem0: float = 41.0, boylam0: float = 29.0, boyut: int = 160,
                     azami_egim: float = 0.20) -> DemDizisi:
    """Piksel merkezlerinde düzgün doğrusal zemin + doğrultulu sinusoidal rampa.

    Dalga boyu 60m için raster çözünürlüğü sınırına yakın olunduğuna dikkat edin.
    Sinüzoid yerel ve gerçek bir sokak değil, tekrarlanan yokuş/iniş çevrimidir.
    """
    if yon not in ("dogu_bati", "kuzey_guney"):
        raise ValueError("yon: dogu_bati veya kuzey_guney")
    if boyut < 48:
        raise ValueError("boyut en az 48 piksel olmalı")
    A = genlik_m(dalga_boyu_m, azami_egim)
    px = ADIM * M_BOYLAM * math.cos(math.radians(enlem0))
    py = ADIM * M_ENLEM
    ii, jj = np.mgrid[0:boyut, 0:boyut]
    x = (jj + 0.5 - boyut / 2.0) * px
    y = (boyut / 2.0 - ii - 0.5) * py
    konum = x if yon == "dogu_bati" else y
    z = 100.0 + 0.02 * x + 0.01 * y + A * np.sin(2 * math.pi * konum / dalga_boyu_m + faz_rad)
    return DemDizisi(z=z, x0=boylam0 - (boyut / 2.0) * ADIM,
                     y0=enlem0 + (boyut / 2.0) * ADIM, dx=ADIM, dy=-ADIM)


def teorik_korunma(dalga_boyu_m: float, sigma_m: float) -> float:
    """Sonsuz düzlem sürekli Gauss filtresinde sinüs genlik katsayısı."""
    if dalga_boyu_m <= 0 or sigma_m < 0:
        raise ValueError("Dalga boyu pozitif, sigma negatif olmayan sayı olmalı")
    return math.exp(-2 * math.pi ** 2 * sigma_m ** 2 / dalga_boyu_m ** 2)


def _uyarlanmis_genlik(x: np.ndarray, z: np.ndarray, dalga_boyu_m: float) -> float:
    """Düzlemsel trend + sinüs ve kosinüs katsayılarını birlikte uydurur.

    Faz ne olursa olsun genliği doğru ölçebilmek için her iki trigonometrik terim var.
    """
    w = 2 * math.pi / dalga_boyu_m
    A = np.column_stack((np.ones(len(x)), x, np.sin(w * x), np.cos(w * x)))
    b, *_ = np.linalg.lstsq(A, z, rcond=None)
    return float(math.hypot(b[2], b[3]))


def rampa_korunma_olc(dalga_boyu_m: float, yon: str, faz_rad: float,
                       sigma_m: float, enlem0: float = 41.0, boyut: int = 160) -> dict:
    """Hem raster pikselinde hem 10 m aralıklı bilinear örneklemeyle genlik korunması.

    3*sigma sınır tamponu filtre kenar etkisini dışlar; minimum 300m tamponu da
    her sigma için aynı merkezî pencerenin kullanılmasını sağlar.
    """
    if sigma_m < 0:
        raise ValueError("sigma_m negatif olamaz")
    ham = sinus_rampa_dem(dalga_boyu_m, yon, faz_rad, enlem0=enlem0, boyut=boyut)
    filtre = dem_gauss_yumusat(ham, sigma_m, enlem0)
    px = abs(ham.dx) * M_BOYLAM * math.cos(math.radians(enlem0))
    py = abs(ham.dy) * M_ENLEM
    d = np.arange(boyut, dtype=float)
    pos = ((d + 0.5 - boyut / 2.0) * px if yon == "dogu_bati" else
           (boyut / 2.0 - d - 0.5) * py)
    kirpma = max(300.0, 3.0 * sigma_m)
    ic = np.abs(pos) < (float(np.max(np.abs(pos))) - kirpma)
    if ic.sum() < 12:
        raise ValueError("İç aralık çok küçük; boyut artırılmalı")
    profil = np.mean(filtre.z, axis=0 if yon == "dogu_bati" else 1)
    A = genlik_m(dalga_boyu_m)
    raster_korunma = _uyarlanmis_genlik(pos[ic], profil[ic], dalga_boyu_m) / A

    # Düğümlere DEM örneklemede de uyguladığımız çift doğrusal enterpolasyonu taklit eder.
    x10 = np.arange(math.ceil(min(pos[ic]) / 10.0) * 10.0,
                    math.floor(max(pos[ic]) / 10.0) * 10.0 + 1e-8, 10.0)
    if yon == "dogu_bati":
        lon = 29.0 + x10 / (M_BOYLAM * math.cos(math.radians(enlem0)))
        lat = np.full_like(lon, 41.0 if enlem0 == 41.0 else enlem0)
    else:
        lat = enlem0 + x10 / M_ENLEM
        lon = np.full_like(lat, 29.0)
    heights = filtre.ornekle(lon, lat)
    mask = np.isfinite(heights)
    if mask.sum() < 20:
        raise ValueError("DEM örnekleme için yeterli nokta bulunamadı")
    ornek_korunma = _uyarlanmis_genlik(x10[mask], heights[mask], dalga_boyu_m) / A
    return {
        "dalga_boyu_m": float(dalga_boyu_m), "yon": yon, "faz_rad": float(faz_rad),
        "sigma_m": float(sigma_m), "genlik_m": A,
        "teorik_korunma": teorik_korunma(dalga_boyu_m, sigma_m),
        "raster_genlik_korunma": raster_korunma,
        "bilinear_10m_genlik_korunma": ornek_korunma,
        "n_ornek": int(mask.sum()), "piksel_x_m": float(px), "piksel_y_m": float(py),
    }
