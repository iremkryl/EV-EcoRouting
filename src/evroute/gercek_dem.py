"""Bir graf için gerçek Copernicus DEM mozaiğini yükler (indirilmiş karolar gerekir)."""
from __future__ import annotations

from evroute.dem_karolari import gerekli_karolar, karo_adi, karo_dosyasi_bul
from evroute.dem_ornekleme import dem_oku


def graf_siniri(G):
    lon = [d["boylam"] for _, d in G.nodes(data=True)]
    lat = [d["enlem"] for _, d in G.nodes(data=True)]
    return (min(lon), min(lat), max(lon), max(lat))


def dem_yukle_graf_icin(G):
    sinir = graf_siniri(G)
    yollar = []
    for la, lo in gerekli_karolar(*sinir):
        p = karo_dosyasi_bul(la, lo)
        if p is None:
            raise FileNotFoundError(f"DEM karosu yok: {karo_adi(la, lo)} -> önce dem_indir.py")
        yollar.append(p)
    return dem_oku(yollar, sinir)
