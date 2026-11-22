"""D4d: sentetik ikiz deneyi. Gerçek ağ geometrisi + BİLİNEN sentetik arazi + varsayımsal
DSM hatası. Amaç: yumuşatma yöntemlerinin yanlılık/varyansını DOĞRU CEVAP BİLİNİRKEN ölçmek.
Sonuçlar gerçek DEM hatası hakkında değil, VARSAYILAN hata modeli altında yöntem davranışı
hakkındadır."""
from __future__ import annotations

import copy
import math

import networkx as nx
import numpy as np
from scipy.ndimage import gaussian_filter

from evroute.dem_ornekleme import DemDizisi, dem_gauss_yumusat
from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi, kwh_den_j
from evroute.graf_hazirlama import egim_ekle, yukseklik_ekle
from evroute.yukseklik_duzeltme import agda_gauss_yumusat

M_LAT = 111132.0
SINIFLAR = (("kisa", 0.0, 30.0), ("orta", 30.0, 90.0), ("uzun", 90.0, math.inf))


def gercek_yukseklik(lon, lat, lon0, lat0, taban=80.0, genlik=60.0,
                     dalga_x=400.0, dalga_y=500.0, egim_y=0.03):
    """Pürüzsüz sentetik arazi (metre). Azami eğim yaklaşık %20."""
    x = (np.asarray(lon, dtype=float) - lon0) * 111320.0 * math.cos(math.radians(lat0))
    y = (np.asarray(lat, dtype=float) - lat0) * M_LAT
    return taban + genlik * np.sin(x / dalga_x) * np.cos(y / dalga_y) + egim_y * y


def sentetik_dem(sinir, lon0, lat0, gurultu_m, korelasyon_m=30.0, bina_orani=0.03,
                 bina_h=(5.0, 15.0), tohum=0, tampon=0.01, adim=1.0 / 3600.0) -> DemDizisi:
    """Gerçek GLO-30 ızgarasıyla aynı adımda sentetik DSM: gerçek arazi + uzamsal ilişkili
    Gauss gürültü (std = gurultu_m, Gauss korelasyon ölçeği korelasyon_m) + tek piksellik
    'bina' sıçramaları. sinir: (batı, güney, doğu, kuzey)."""
    w, s, e, n = sinir
    x0 = math.floor((w - tampon) / adim) * adim
    y0 = math.ceil((n + tampon) / adim) * adim
    W = int(math.ceil((e + tampon - x0) / adim)) + 1
    H = int(math.ceil((y0 - (s - tampon)) / adim)) + 1
    i, j = np.mgrid[0:H, 0:W]
    lon = x0 + (j + 0.5) * adim
    lat = y0 - (i + 0.5) * adim
    z = gercek_yukseklik(lon, lat, lon0, lat0)
    rng = np.random.default_rng(tohum)
    if gurultu_m > 0:
        py = adim * M_LAT
        px = adim * 111320.0 * math.cos(math.radians(lat0))
        f = gaussian_filter(rng.normal(size=(H, W)),
                            sigma=(korelasyon_m / py, korelasyon_m / px), mode="reflect")
        f = (f - f.mean()) / f.std()
        z = z + gurultu_m * f
    if bina_orani > 0:
        maske = rng.random((H, W)) < bina_orani
        z = z + maske * rng.uniform(bina_h[0], bina_h[1], size=(H, W))
    return DemDizisi(z=z, x0=x0, y0=y0, dx=adim, dy=-adim)


def gercek_grafi(G_taban, lon0, lat0):
    G = copy.deepcopy(G_taban)
    ids = list(G.nodes)
    lon = np.array([G.nodes[n]["boylam"] for n in ids])
    lat = np.array([G.nodes[n]["enlem"] for n in ids])
    for n, h in zip(ids, gercek_yukseklik(lon, lat, lon0, lat0)):
        G.nodes[n]["yukseklik_m"] = float(h)
    egim_ekle(G)
    return G


def varyant_grafi(G_taban, dem, tur, sigma_m, lat0):
    """tur: 'ham' | 'graf' | 'graf_kutle' | 'dem'."""
    if tur not in ("ham", "graf", "graf_kutle", "dem"):
        raise ValueError(f"Bilinmeyen varyant: {tur}")
    G = copy.deepcopy(G_taban)
    if tur == "dem":
        yukseklik_ekle(G, dem_gauss_yumusat(dem, sigma_m, lat0))
    else:
        yukseklik_ekle(G, dem)
        if tur == "graf":
            agda_gauss_yumusat(G, sigma_m)
        elif tur == "graf_kutle":
            agda_gauss_yumusat(G, sigma_m, kutle_agirlikli=True)
    egim_ekle(G)
    return G


def rastgele_yollar(G_taban, n_cift=100, tohum=0, min_uzunluk_m=1000.0):
    """En kısa MESAFE yolları (sabit yollar): enerji hatasını yöntemden bağımsız ölçmek için."""
    rng = np.random.default_rng(tohum)
    dugumler = list(G_taban.nodes)
    yollar = []
    deneme = 0
    while len(yollar) < n_cift and deneme < 20 * n_cift:
        deneme += 1
        a, b = rng.choice(len(dugumler), size=2, replace=False)
        s, t = dugumler[int(a)], dugumler[int(b)]
        try:
            yol = nx.dijkstra_path(G_taban, s, t, weight="uzunluk_m")
        except nx.NetworkXNoPath:
            continue
        if sum(G_taban[u][v]["uzunluk_m"] for u, v in zip(yol[:-1], yol[1:])) >= min_uzunluk_m:
            yollar.append(yol)
    return yollar


def degerlendir(G, G_gercek, yollar, hiz_kmh=50.0, arac=REFERANS_ARAC, min_enerji_kwh=0.01):
    ids = list(G.nodes)
    h = np.array([G.nodes[n]["yukseklik_m"] for n in ids])
    ht = np.array([G_gercek.nodes[n]["yukseklik_m"] for n in ids])
    sonuc = {"rmse_yukseklik_m": float(np.sqrt(np.mean((h - ht) ** 2)))}
    kenarlar = list(G.edges())
    L = np.array([G[u][v]["uzunluk_m"] for u, v in kenarlar])
    g = np.array([G[u][v]["egim"] for u, v in kenarlar])
    gt = np.array([G_gercek[u][v]["egim"] for u, v in kenarlar])
    for ad, a, b in SINIFLAR:
        m = (L >= a) & (L < b)
        sonuc[f"egim_rmse_{ad}"] = float(np.sqrt(np.mean((g[m] - gt[m]) ** 2))) if m.any() else None
        sonuc[f"medyan_mutlak_egim_{ad}"] = float(np.median(np.abs(g[m]))) if m.any() else None
        sonuc[f"gercek_medyan_mutlak_egim_{ad}"] = float(np.median(np.abs(gt[m]))) if m.any() else None
    v = hiz_kmh / 3.6

    def yol_enerjisi(GG, yol):
        top = 0.0
        for a, b in zip(yol[:-1], yol[1:]):
            d = GG[a][b]
            top += kenar_enerjisi(d["uzunluk_m"], d["dh_m"], v, arac).batarya_j
        return top

    esik = kwh_den_j(min_enerji_kwh)
    hata = []
    for yol in yollar:
        et = yol_enerjisi(G_gercek, yol)
        if abs(et) < esik:
            continue
        hata.append((yol_enerjisi(G, yol) - et) / abs(et))
    sonuc["n_enerji_yolu"] = len(hata)
    if hata:
        hata = np.array(hata)
        sonuc["enerji_hata_medyan"] = float(np.median(hata))
        sonuc["enerji_hata_mutlak_p90"] = float(np.percentile(np.abs(hata), 90))
    else:
        sonuc["enerji_hata_medyan"] = None
        sonuc["enerji_hata_mutlak_p90"] = None
    return sonuc
