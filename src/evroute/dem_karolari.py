"""Copernicus DEM GLO-30 karo adlandırma, indirme ve kaynak kaydı."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from evroute.dizinler import REPORTS

KOK = REPORTS.parent
DEM_DIZINI = KOK / "data" / "raw" / "dem"
TABAN_URL = "https://copernicus-dem-30m.s3.amazonaws.com"
KARO_ONEKLERI = ("10", "30")   # önce "10" denenir; ağ çözünürlüğü indirmeden sonra denetlenir
ATIF_NOTU = ("Copernicus WorldDEM-30 (GLO-30) kullanımı için atıf ve uyarı metnini "
             "Copernicus lisans belgesinden birebir alın; bu dosyada yer tutucudur.")


def _kod(lat_gb: int, lon_gb: int) -> str:
    ns = "N" if lat_gb >= 0 else "S"
    ew = "E" if lon_gb >= 0 else "W"
    return f"{ns}{abs(lat_gb):02d}_00_{ew}{abs(lon_gb):03d}_00"


def karo_adi(lat_gb: int, lon_gb: int, onek: str = "10") -> str:
    return f"Copernicus_DSM_COG_{onek}_{_kod(lat_gb, lon_gb)}_DEM"


def karo_url(lat_gb: int, lon_gb: int, onek: str = "10") -> str:
    ad = karo_adi(lat_gb, lon_gb, onek)
    return f"{TABAN_URL}/{ad}/{ad}.tif"


def gerekli_karolar(minx: float, miny: float, maxx: float, maxy: float):
    """Sınır kutusunu (boylam/enlem, derece) kaplayan 1x1 derecelik karoların
    güneybatı köşeleri: [(enlem, boylam), ...]"""
    if minx > maxx or miny > maxy:
        raise ValueError("Sınır kutusu geçersiz")
    return [(la, lo)
            for la in range(math.floor(miny), math.floor(maxy) + 1)
            for lo in range(math.floor(minx), math.floor(maxx) + 1)]


def karo_dosyasi_bul(lat_gb: int, lon_gb: int, dizin: Path = DEM_DIZINI):
    adaylar = sorted(Path(dizin).glob(f"Copernicus_DSM_COG_*_{_kod(lat_gb, lon_gb)}_DEM.tif"))
    return adaylar[0] if adaylar else None


def indir(lat_gb: int, lon_gb: int, dizin: Path = DEM_DIZINI):
    """Karoyu indirir. Döndürür: (yerel_yol, url)."""
    import requests

    dizin = Path(dizin)
    dizin.mkdir(parents=True, exist_ok=True)
    mevcut = karo_dosyasi_bul(lat_gb, lon_gb, dizin)
    if mevcut is not None:
        return mevcut, "(yerel kopya)"
    hatalar = []
    for onek in KARO_ONEKLERI:
        url = karo_url(lat_gb, lon_gb, onek)
        r = requests.get(url, stream=True, timeout=120)
        if r.status_code == 200:
            yol = dizin / f"{karo_adi(lat_gb, lon_gb, onek)}.tif"
            gecici = yol.with_suffix(".tif.part")
            with open(gecici, "wb") as f:
                for parca in r.iter_content(1 << 20):
                    f.write(parca)
            gecici.replace(yol)
            return yol, url
        hatalar.append(f"{url} -> HTTP {r.status_code}")
    raise RuntimeError("Karo indirilemedi:\n" + "\n".join(hatalar))


def kaynak_kaydi_yaz(yol: Path, url: str, dizin: Path = DEM_DIZINI) -> dict:
    """Dosyayı açar, temel özellikleri doğrular ve dem_kaynak.json'a yazar."""
    import rasterio

    yol = Path(yol)
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    with rasterio.open(yol) as ds:
        tr = ds.transform
        dizi = ds.read(1)
        kayit = {
            "dosya": yol.name,
            "url": url,
            "sha256": h.hexdigest(),
            "boyut_bayt": yol.stat().st_size,
            "kayit_zamani_utc": datetime.now(timezone.utc).isoformat(),
            "satir": ds.height, "sutun": ds.width,
            "crs": str(ds.crs), "dtype": str(ds.dtypes[0]), "nodata": ds.nodata,
            "dx_derece": tr.a, "dy_derece": tr.e,
            "sol_ust_boylam": tr.c, "sol_ust_enlem": tr.f,
            "min": float(dizi.min()), "max": float(dizi.max()),
            "atif_notu": ATIF_NOTU,
        }
    if abs(abs(kayit["dy_derece"]) - 1.0 / 3600.0) > 1e-6:
        raise RuntimeError(
            f"Enlem adımı 1 yay saniyesi (GLO-30) değil: {kayit['dy_derece']}. "
            "Yanlış ürün indirilmiş olabilir; devam etme, bana bildir.")
    ozet_yolu = Path(dizin) / "dem_kaynak.json"
    tum = json.loads(ozet_yolu.read_text(encoding="utf-8")) if ozet_yolu.exists() else {}
    tum[yol.name] = kayit
    ozet_yolu.write_text(json.dumps(tum, ensure_ascii=False, indent=2), encoding="utf-8")
    return kayit
