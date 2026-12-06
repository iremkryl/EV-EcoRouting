"""P0.3: Çok ölçekli bilinen arazi + 30 m örnekleme + uzamsal gürültü.

Tamamen SENTETİK deney. İstanbul OSM yalnızca yol ağının geometrisidir.
İnce (yaklaşık 10 m) doğru arazi ile kaba (~30 m) gözlem ayrıdır;
böylece gerçek yükselti ayrıntılarının örneklenme kaybı da ölçülür.
TOPLAMSAL enerji; gerçek DEM kalibrasyonu, fiziksel araç doğrulaması yoktur.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.ndimage import gaussian_filter

from evroute.dem_ornekleme import DemDizisi
from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.graf_hazirlama import egim_ekle, yukseklik_ekle
from evroute.rota_dayanikliligi import deney_olcegi, secilen_ve_optimal_karsilastir
from evroute.rota_motoru import RotaMotoru
from evroute.rota_olcutleri import duz_esdeger_enerji_j, yol_enerjisi_j
from evroute.sentetik_ikiz import gercek_yukseklik, rastgele_yollar, varyant_grafi

LAT_M = 111132.0
LON_M = 111320.0


def graf_sinir(G):
    """Yol grafına ait coğrafi sınırlar ve merkez (lon0, lat0)."""
    if G.number_of_nodes() < 2:
        raise ValueError("En az iki yol düğümü gerekli")
    xy = np.asarray([(d["boylam"], d["enlem"]) for _, d in G.nodes(data=True)], dtype=float)
    return ((float(xy[:, 0].min()), float(xy[:, 1].min()),
             float(xy[:, 0].max()), float(xy[:, 1].max())),
            float(xy[:, 0].mean()), float(xy[:, 1].mean()))


def _izgara(sinir, adim, tampon):
    w, s, e, n = sinir
    x0 = math.floor((w - tampon) / adim) * adim
    y0 = math.ceil((n + tampon) / adim) * adim
    W = int(math.ceil((e + tampon - x0) / adim)) + 2
    H = int(math.ceil((y0 - (s - tampon)) / adim)) + 2
    return x0, y0, H, W


def _normalize(a):
    std = float(np.std(a))
    if std < 1e-12:
        raise ValueError("Değişkenliği olmayan sentetik alan")
    return (a - np.mean(a)) / std


def _gauss_m(a, m, adim, lat0):
    py = adim * LAT_M
    px = adim * LON_M * math.cos(math.radians(lat0))
    return gaussian_filter(a, sigma=(m / py, m / px), mode="reflect")


def sentetik_gercek_dem(sinir, lon0, lat0, tohum, puruz_m,
                         adim=1.0 / 12000, tampon=0.005):
    """~10 m doğruluk rasterı; geniş bant arazi + kısa rampalar.

    puruz_m: bant-sınırlı rastgele arazi alanının yaklaşık RMS [m].
    Rampalar TÜM pürüz senaryolarında bulunur ve gürültü değildir.
    D5c'nin 60/100/200/400m dalga boylarının tümünü kusursuz biçimde
    çözebildiğimizi iddia etmiyoruz; raster örnekleme ayrıca ölçülür.
    """
    if puruz_m < 0 or tohum < 0:
        raise ValueError("puruz_m ve tohum negatif olamaz")
    if adim <= 0 or tampon < 0:
        raise ValueError("adim>0, tampon>=0 olmalı")
    x0, y0, H, W = _izgara(sinir, adim, tampon)
    ii, jj = np.ogrid[:H, :W]
    lon = x0 + (jj + 0.5) * adim
    lat = y0 - (ii + 0.5) * adim
    x = (lon - lon0) * LON_M * math.cos(math.radians(lat0))
    y = (lat - lat0) * LAT_M
    z = gercek_yukseklik(lon, lat, lon0, lat0)
    # Bölgesel belirgin rampalar: toplam genişlik ~80/170/320 m,
    # uzunlamasına süreklilik ~0.5-1 km. Her pürüzlülükte aynıdır.
    wx = (sinir[2] - sinir[0]) * LON_M * math.cos(math.radians(lat0))
    wy = (sinir[3] - sinir[1]) * LAT_M
    sinir_x0 = (sinir[0] - lon0) * LON_M * math.cos(math.radians(lat0))
    sinir_y0 = (sinir[1] - lat0) * LAT_M
    rampalar = (
        (0.28, 0.35, 80.0, 8.0, 600.0),
        (0.64, 0.70, 170.0, -11.0, 850.0),
        (0.47, 0.51, 320.0, 13.0, 700.0),
    )
    for rx, ry, genislik, genlik, uzun_y in rampalar:
        xc = sinir_x0 + wx * rx
        yc = sinir_y0 + wy * ry
        z = z + genlik * np.exp(-0.5 * ((x - xc) / (genislik / 2.355)) ** 2
                                   -0.5 * ((y - yc) / uzun_y) ** 2)
    if puruz_m:
        rng = np.random.default_rng(np.random.SeedSequence([tohum, 734]))
        white = rng.normal(size=(H, W))
        # Üç bandın her biri yüksek/düşük geçiren Gauss farkı (metre):
        # kısa ~60-180m; orta ~180-500m; uzun ~500-1000m.
        smooth20 = _gauss_m(white, 15.0, adim, lat0)
        smooth65 = _gauss_m(white, 65.0, adim, lat0)
        smooth180 = _gauss_m(white, 180.0, adim, lat0)
        smooth380 = _gauss_m(white, 380.0, adim, lat0)
        multi = (0.48 * _normalize(smooth20 - smooth65)
                 + 0.34 * _normalize(smooth65 - smooth180)
                 + 0.18 * _normalize(smooth180 - smooth380))
        z = z + puruz_m * _normalize(multi)
    return DemDizisi(z=np.asarray(z, dtype=np.float32), x0=x0, y0=y0,
                     dx=adim, dy=-adim)


def sentetik_gozlem_dem(dogru: DemDizisi, sinir, lat0, tohum, gurultu_m,
                         korelasyon_m, bina_orani=0.03, adim=1.0 / 3600.0,
                         tampon=0.004):
    """~30m pikselde gözlem: doğru rasterdan yeniden örnekleme + kontrollü hata.

    korelasyon_m: Gauss filtre çekirdeğinin uzunluğu; P0.2'deki
    range95 veya semivariogram 'a' ile bire bir eşit değildir.
    """
    if tohum < 0 or gurultu_m < 0 or korelasyon_m <= 0 or not 0 <= bina_orani <= 1:
        raise ValueError("Geçersiz gözlem parametresi")
    x0, y0, H, W = _izgara(sinir, adim, tampon)
    ii, jj = np.ogrid[:H, :W]
    lon = x0 + (jj + .5) * adim
    lat = y0 - (ii + .5) * adim
    # DemDizisi.ornekle vektörel girişe göre sonuç döndürür; broadcast gerekli.
    lon, lat = np.broadcast_arrays(lon, lat)
    z = dogru.ornekle(lon, lat)
    if not np.all(np.isfinite(z)):
        raise ValueError("Yükseklik gözlem rasterı doğru alanın dışına çıkıyor; tamponu artır")
    if gurultu_m > 0:
        seed = np.random.SeedSequence([tohum, int(round(korelasyon_m * 100)), 9421])
        rng = np.random.default_rng(seed)
        white = rng.normal(size=(H, W))
        noise = _normalize(_gauss_m(white, korelasyon_m, adim, lat0))
        z = z + gurultu_m * noise
        if bina_orani:
            hits = rng.random(size=(H, W)) < bina_orani
            z = z + hits * rng.uniform(5, 15, size=(H, W))
    return DemDizisi(z=np.asarray(z, dtype=np.float32), x0=x0, y0=y0,
                     dx=adim, dy=-adim)


def dogru_referanslar(G_taban, dogru_dem, tohum, n_cift, min_uzunluk_m=1000,
                      arac=REFERANS_ARAC):
    """Gerçek rasterdan doğrudan yükseklik; tek OD kümesi her varyantta sabit."""
    if n_cift < 1:
        raise ValueError("n_cift>=1 gerekli")
    G = copy.deepcopy(G_taban)
    yukseklik_ekle(G, dogru_dem)
    egim_ekle(G)
    enerji_ozniteliklerini_ekle(G, arac)
    motor = RotaMotoru(G, arac)
    yollar = rastgele_yollar(G_taban, n_cift=2 * n_cift,
                            tohum=tohum, min_uzunluk_m=min_uzunluk_m)
    ref, gorulen = [], set()
    for yol in yollar:
        s, t = yol[0], yol[-1]
        if (s, t) in gorulen:
            continue
        gorulen.add((s, t))
        eko, hizli = motor.en_ekonomik(s, t), motor.en_hizli(s, t)
        if eko is None or hizli is None:
            continue
        ref.append({"s": s, "t": t, "opt": eko.yol, "hizli": hizli.yol})
        if len(ref) == n_cift:
            break
    if len(ref) != n_cift:
        raise ValueError(f"Yeterli OD bulunamadı: {len(ref)}/{n_cift}")
    return G, ref


def tasarruf_yakalama_orani(G_dogru, yol_hizli, yol_opt, yol_sec,
                             arac=REFERANS_ARAC, tau=0.02):
    """SCR = (E_h-E_sec)/(E_h-E_opt), yalnızca T* >= tau*D_h.

    SONUÇLAR GÖRÜLDÜKTEN SONRA EKLENMİŞ KEŞİFSEL ÖLÇÜT (post-hoc).
    1'in altında: mevcut tasarruf potansiyelinin bir kısmı kaybedildi.
    Negatif olabilir (seçilen yol hızlı rotadan kötü). Eşit enerji durumunda
    SCR tanımlıdır ancak min tau filtresi atlamaz. Kırpma YOK.
    """
    if tau < 0:
        raise ValueError("tau negatif olamaz")
    e_h = yol_enerjisi_j(G_dogru, yol_hizli)
    e_o = yol_enerjisi_j(G_dogru, yol_opt)
    e_s = yol_enerjisi_j(G_dogru, yol_sec)
    d = duz_esdeger_enerji_j(G_dogru, yol_hizli, arac)
    if d <= 0:
        raise ValueError("D_h > 0 olmalı")
    t_star = e_h - e_o
    if t_star < -1e-6:
        raise ValueError("Gerçek optimal yol hızlı yoldan daha pahalı olamaz")
    if t_star < tau * d or t_star <= 1e-10:
        return None
    return float((e_h - e_s) / t_star)


def senaryo_olc(G_taban, G_dogru, referanslar, gozlem_dem, sigma_m, lat0,
                 arac=REFERANS_ARAC, scr_tau=0.02):
    """Bir sigma ve bir gözlem için paired OD sonuçları."""
    if sigma_m < 0:
        raise ValueError("sigma_m negatif olamaz")
    tur = "ham" if sigma_m == 0 else "dem"
    G_tahmin = varyant_grafi(G_taban, gozlem_dem, tur, sigma_m, lat0)
    enerji_ozniteliklerini_ekle(G_tahmin, arac)
    motor = RotaMotoru(G_tahmin, arac)
    detay = []
    for i, r in enumerate(referanslar):
        sec = motor.en_ekonomik(r["s"], r["t"])
        if sec is None:
            raise ValueError("Erişilemeyen eşleşik OD")
        satir = secilen_ve_optimal_karsilastir(G_tahmin, G_dogru,
                                              sec.yol, r["opt"], r["hizli"], arac)
        satir["scr"] = tasarruf_yakalama_orani(G_dogru, r["hizli"],
                                                r["opt"], sec.yol, arac, scr_tau)
        satir.update(od_no=i, kaynak=str(r["s"]), hedef=str(r["t"]))
        detay.append(satir)
    summary = deney_olcegi(detay)
    scr = [r["scr"] for r in detay if r["scr"] is not None]
    summary.update(n_scr_gecerli=len(scr), n_scr_dislanan=len(detay)-len(scr),
                   scr_tau=scr_tau, scr_medyan=float(np.median(scr)) if scr else None,
                   scr_p10=float(np.percentile(scr, 10)) if scr else None,
                   scr_p90=float(np.percentile(scr, 90)) if scr else None)
    return summary, detay
