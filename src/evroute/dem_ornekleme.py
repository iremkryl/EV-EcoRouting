"""DEM mozaiği ve çift doğrusal örnekleme (rasterio yalnızca dem_oku içinde)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class DemDizisi:
    z: np.ndarray    # (satır, sütun); veri yok = nan
    x0: float        # sol üst PİKSEL KÖŞESİNİN boylamı
    y0: float        # sol üst piksel köşesinin enlemi
    dx: float        # +derece/piksel
    dy: float        # -derece/piksel (kuzey üstte)

    def ornekle(self, lon, lat):
        """Çift doğrusal örnekleme (piksel merkezleri düğüm noktalarıdır).
        Sınır dışı ya da nan komşulu noktalar nan döner."""
        lon = np.asarray(lon, dtype=float)
        lat = np.asarray(lat, dtype=float)
        col = (lon - self.x0) / self.dx - 0.5
        row = (lat - self.y0) / self.dy - 0.5
        j0 = np.floor(col).astype(int)
        i0 = np.floor(row).astype(int)
        fx = col - j0
        fy = row - i0
        H, W = self.z.shape
        gecerli = (i0 >= 0) & (j0 >= 0) & (i0 + 1 < H) & (j0 + 1 < W)
        i = np.clip(i0, 0, H - 2)
        j = np.clip(j0, 0, W - 2)
        z00, z01 = self.z[i, j], self.z[i, j + 1]
        z10, z11 = self.z[i + 1, j], self.z[i + 1, j + 1]
        v = (z00 * (1 - fx) * (1 - fy) + z01 * fx * (1 - fy)
             + z10 * (1 - fx) * fy + z11 * fx * fy)
        return np.where(gecerli, v, np.nan)


def dem_oku(yollar, sinir, tampon: float = 0.01) -> DemDizisi:
    """Karoları birleştirir ve sınır kutusunu (+tampon) KAYNAK IZGARASINA HİZALAYARAK keser.
    sinir: (batı, güney, doğu, kuzey) derece."""
    import rasterio
    from rasterio.merge import merge

    kw, ks = sinir[0] - tampon, sinir[1] - tampon
    ke, kn = sinir[2] + tampon, sinir[3] + tampon
    with rasterio.open(yollar[0]) as d0:
        t0 = d0.transform
    rx, ry = t0.a, -t0.e
    w = t0.c + math.floor((kw - t0.c) / rx) * rx
    e = t0.c + math.ceil((ke - t0.c) / rx) * rx
    n = t0.f - math.floor((t0.f - kn) / ry) * ry
    s = t0.f - math.ceil((t0.f - ks) / ry) * ry
    dsler = [rasterio.open(y) for y in yollar]
    try:
        dizi, tr = merge(dsler, bounds=(w, s, e, n), res=(rx, ry),
                         nodata=np.nan, dtype="float32")
    finally:
        for d in dsler:
            d.close()
    if not (tr.a > 0 and tr.e < 0):
        raise ValueError("Beklenmeyen yönelim (kuzey üstte olmalı)")
    return DemDizisi(z=dizi[0], x0=tr.c, y0=tr.f, dx=tr.a, dy=tr.e)
