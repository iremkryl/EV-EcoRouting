"""D5d: Kullanıcının indirdiği NASA SRTMGL1 V003 karolarını yerelde bulup hazırlar.

Ağ indirmesi yoktur ve kullanıcı girişi/şifre tutulmaz. NASA ZIP içindeki
HGT, GDAL SRTMHGT sürücüsünün beklediği N40E028.hgt adıyla çıkarılır.
"""
from __future__ import annotations

import os
import shutil
import zipfile
from pathlib import Path

from evroute.dem_karolari import KOK, gerekli_karolar

SRTM_DIZINI = KOK / "data" / "raw" / "srtm"
HGT_3601_BOYUT = 3601 * 3601 * 2


def karo_kodu(enlem_gb: int, boylam_gb: int) -> str:
    return f"{'N' if enlem_gb >= 0 else 'S'}{abs(enlem_gb):02d}{'E' if boylam_gb >= 0 else 'W'}{abs(boylam_gb):03d}"


def _zipten_hgt_cikar(zip_yolu: Path, kod: str, dizin: Path) -> Path:
    hedef = dizin / f"{kod}.hgt"
    with zipfile.ZipFile(zip_yolu) as z:
        adaylar = [a for a in z.infolist()
                    if not a.is_dir() and a.filename.replace('\\', '/').split('/')[-1].upper().startswith(kod)
                    and a.filename.lower().endswith('.hgt')]
        if len(adaylar) != 1:
            raise ValueError(f"{zip_yolu.name}: {kod} için tek bir HGT bulunamadı (n={len(adaylar)})")
        info = adaylar[0]
        if info.file_size != HGT_3601_BOYUT:
            raise ValueError(f"{zip_yolu.name}: HGT beklenen boyutta değil ({info.file_size} bayt; "
                             f"beklenen {HGT_3601_BOYUT})")
        gecici = hedef.with_suffix('.hgt.part')
        try:
            with z.open(info, 'r') as kaynak, open(gecici, 'wb') as cikti:
                shutil.copyfileobj(kaynak, cikti)
            os.replace(gecici, hedef)
        finally:
            gecici.unlink(missing_ok=True)
    return hedef


def srtm_karosu_bul(enlem_gb: int, boylam_gb: int, dizin: Path = SRTM_DIZINI) -> Path | None:
    dizin = Path(dizin)
    kod = karo_kodu(enlem_gb, boylam_gb)
    # HGT'yi özellikle standart adla kullanıyoruz, aksi halde rasterio sürücüsü
    # adlandırmadan konumu doğru okuyamayabilir.
    p = dizin / f"{kod}.hgt"
    if p.exists():
        if p.stat().st_size != HGT_3601_BOYUT:
            raise ValueError(f"Bozuk veya beklenmeyen HGT: {p}, boyut={p.stat().st_size}")
        return p
    tifler = sorted([p for p in dizin.glob(f"{kod}*.tif*") if p.suffix.lower() in ('.tif', '.tiff')])
    if tifler:
        return tifler[0]
    zipler = sorted(p for p in dizin.glob('*.zip') if p.name.upper().startswith(kod))
    if zipler:
        return _zipten_hgt_cikar(zipler[0], kod, dizin)
    return None


def gerekli_srtm_karolari(sinir, dizin: Path = SRTM_DIZINI):
    """(mevcut_yollar, eksik_kodlar). sinir=(batı,güney,doğu,kuzey)."""
    mevcut, eksik = [], []
    for la, lo in gerekli_karolar(*sinir):
        p = srtm_karosu_bul(la, lo, dizin)
        if p is None:
            eksik.append(karo_kodu(la, lo))
        else:
            mevcut.append(p)
    return mevcut, eksik


def karo_metasini_kontrol_et(yollar):
    """Enlem/boylam CRS, 1 yay saniyesi ve nodata dahil temel biçim doğrulaması."""
    import rasterio

    rapor = []
    for p in yollar:
        with rasterio.open(p) as src:
            if src.crs is None or src.crs.to_epsg() != 4326:
                raise ValueError(f"{p.name}: EPSG:4326 bekleniyor, alınan {src.crs}")
            if not (src.transform.a > 0 and src.transform.e < 0):
                raise ValueError(f"{p.name}: kuzey üstte olmalı")
            if (abs(abs(src.transform.a) - 1.0 / 3600) > 1e-6 or
                    abs(abs(src.transform.e) - 1.0 / 3600) > 1e-6):
                raise ValueError(f"{p.name}: çözünürlük 1 yay saniyesi değil")
            if not (src.width in (3600, 3601) and src.height in (3600, 3601)):
                raise ValueError(f"{p.name}: 1 derece SRTMGL1 karosu boyutunda değil")
            rapor.append({"dosya": p.name, "width": src.width, "height": src.height,
                          "crs": str(src.crs), "nodata": src.nodata,
                          "sol": src.bounds.left, "alt": src.bounds.bottom,
                          "sag": src.bounds.right, "ust": src.bounds.top})
    return rapor
