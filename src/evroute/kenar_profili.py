"""P0.4: Ham OSM geometrisi boyunca DEM profilinden L1 batarya enerjisi.

İşlenmiş graf geometriyi saklamadığı için geometriler orijinal GraphML'den
(u, v, seçilmiş uzunluk) anahtarı ile geri eşleştirilir. TOPLAMSAL model.
Köprü/tünel yüzey DEM'i gerçek yol seviyesi değildir; ayrıca raporlanır.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import networkx as nx
import numpy as np
from pyproj import Transformer
from shapely.geometry import LineString
from shapely import wkt

from evroute.enerji_modeli import REFERANS_ARAC, YERCEKIMI, kenar_enerjisi


@dataclass
class GeometriSayaci:
    gercek_geometri: int = 0
    dogru_uzunluk_eslesmesi: int = 0
    en_yakin_farkli_uzunluk: int = 0
    duz_cizgi_fallback: int = 0
    dosyada_olmayan_kenar: int = 0
    gercek_geometri_km: float = 0.0
    fallback_km: float = 0.0


def ham_geometri_indeksi(graphml_yolu):
    """nx ile oku: OSMnx GraphML geometry genellikle WKT ve node id string."""
    M = nx.read_graphml(graphml_yolu, force_multigraph=True)
    idx = {}
    for u, v, _, d in M.edges(keys=True, data=True):
        try:
            L = float(d.get("length", float("nan")))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(L) or L <= 0:
            continue
        idx.setdefault((str(u), str(v)), []).append((L, d.get("geometry")))
    return idx


def _koordinatlar(u, v, G, idx, sayac, tolerans_m=0.10):
    """Yolun koordinatlarını döndür; emin olunamayan eşleşmeyi uyarı olarak say."""
    a = (float(G.nodes[u]["boylam"]), float(G.nodes[u]["enlem"]))
    b = (float(G.nodes[v]["boylam"]), float(G.nodes[v]["enlem"]))
    d = G[u][v]
    istenen = float(d["uzunluk_m"])
    secenekler = idx.get((str(u), str(v)), [])
    if not secenekler:
        sayac.dosyada_olmayan_kenar += 1
        sayac.duz_cizgi_fallback += 1
        return [a, b]
    L, geom = min(secenekler, key=lambda x: abs(x[0] - istenen))
    if abs(L - istenen) > max(tolerans_m, 0.002 * istenen):
        sayac.en_yakin_farkli_uzunluk += 1
        sayac.duz_cizgi_fallback += 1
        return [a, b]
    sayac.dogru_uzunluk_eslesmesi += 1
    if geom is None or geom == "":
        sayac.duz_cizgi_fallback += 1
        return [a, b]
    if isinstance(geom, str):
        try:
            geom = wkt.loads(geom)
        except Exception:
            sayac.duz_cizgi_fallback += 1
            return [a, b]
    if not isinstance(geom, LineString) or len(geom.coords) < 2:
        sayac.duz_cizgi_fallback += 1
        return [a, b]
    arr = list(geom.coords)
    if len(arr[0]) > 2:
        arr = [(c[0], c[1]) for c in arr]
    # Coğrafi uçlar yanlış eşleşiyorsa düz çizgiyi kullan, geometri uydurma.
    def dist2(p, q):
        return (p[0]-q[0])**2 + (p[1]-q[1])**2
    d_ileri = dist2(arr[0], a) + dist2(arr[-1], b)
    d_geri = dist2(arr[-1], a) + dist2(arr[0], b)
    if d_geri < d_ileri:
        arr.reverse()
    if dist2(arr[0], a) > (0.0002)**2 or dist2(arr[-1], b) > (0.0002)**2:
        sayac.duz_cizgi_fallback += 1
        return [a, b]
    sayac.gercek_geometri += 1
    # Düğümlerden tam başlamalı; kayan koordinat kaynaklı sahte rampayı azaltır.
    arr[0], arr[-1] = a, b
    return arr


def profile_ornekle(G, u, v, koordinatlar, dem, ileri, geri, aralik_m=20):
    """Polyline üzerinde yaklaşık aralik_m örneklenmiş (L_i, dh_i) parçaları.

    Yatay ölçek, orijinal OSM uzunluğu L korunacak şekilde normalize edilir.
    Uç yükseklikleri graf ile birebir aynıdır; iç yükseklikler DEM'dendir.
    """
    if aralik_m <= 0:
        raise ValueError("aralik_m>0 olmalı")
    xy = np.array([ileri.transform(lon, lat) for lon, lat in koordinatlar], dtype=float)
    s = np.hypot(np.diff(xy[:, 0]), np.diff(xy[:, 1]))
    cum = np.r_[0.0, np.cumsum(s)]
    if cum[-1] <= 0:
        raise ValueError("Yol geometrisinin projeksiyon uzunluğu sıfır")
    # Kendi üstünden geçen koordinatlar için tekrarlı istasyonları çıkar.
    keep = np.r_[True, np.diff(cum) > 1e-7]
    cum, xy = cum[keep], xy[keep]
    n = max(1, int(math.ceil(cum[-1] / aralik_m)))
    positions = np.linspace(0.0, cum[-1], n + 1)
    xx = np.interp(positions, cum, xy[:, 0])
    yy = np.interp(positions, cum, xy[:, 1])
    lon, lat = geri.transform(xx, yy)
    h = np.asarray(dem.ornekle(lon, lat), dtype=float)
    if not np.isfinite(h).all():
        raise ValueError("Yol profili için DEM nodata/sınır dışı; tampona bak")
    h[0] = float(G.nodes[u]["yukseklik_m"])
    h[-1] = float(G.nodes[v]["yukseklik_m"])
    L = float(G[u][v]["uzunluk_m"])
    li = np.diff(positions) / cum[-1] * L
    dhi = np.diff(h)
    return li, dhi


def profil_enerjisi(li, dhi, hiz_kmh, arac=REFERANS_ARAC):
    """TOPLAMSAL alt-parça enerjisi, toplam dh ve min indirgenmiş maliyet."""
    if len(li) != len(dhi) or len(li) < 1:
        raise ValueError("Profil parça sayısı hatalı")
    e_total = 0.0
    min_red = math.inf
    for L, dh in zip(li, dhi):
        e = kenar_enerjisi(float(L), float(dh), hiz_kmh/3.6, arac)
        e_total += e.batarya_j
        min_red = min(min_red, e.batarya_j - arac.kutle_kg * YERCEKIMI * float(dh))
    return e_total, min_red


def profili_ekle(G, ham_idx, dem, arac=REFERANS_ARAC, aralik_m=20.0):
    """Önceden enerji hesaplanmış G'ye 'profil_batarya_j' ekler; batarya_j'yi değiştirmez.
    Rota karşılaştırması için sonraki aşamada G kopyasına atanır.
    """
    ileri = Transformer.from_crs("EPSG:4326", "EPSG:32635", always_xy=True)
    geri = Transformer.from_crs("EPSG:32635", "EPSG:4326", always_xy=True)
    sayac = GeometriSayaci()
    mutlak_farklar, negatif_ihlal = [], 0
    min_c = math.inf
    for u, v, d in G.edges(data=True):
        eski_fallback = sayac.duz_cizgi_fallback
        coords = _koordinatlar(u, v, G, ham_idx, sayac)
        if sayac.duz_cizgi_fallback > eski_fallback:
            sayac.fallback_km += float(d["uzunluk_m"]) / 1000.0
        else:
            sayac.gercek_geometri_km += float(d["uzunluk_m"]) / 1000.0
        li, dhi = profile_ornekle(G, u, v, coords, dem, ileri, geri, aralik_m)
        yeni, min_parca = profil_enerjisi(li, dhi, float(d["hiz_kmh"]), arac)
        d["profil_batarya_j"] = float(yeni)
        d["profil_n_parca"] = int(len(li))
        d["profil_fark_j"] = float(yeni - d["batarya_j"])
        d["profil_min_ind_j"] = float(min_parca)
        # Indirgenmiş toplam = sum(parça indirgenmiş maliyetleri)
        c = yeni - arac.kutle_kg * YERCEKIMI * float(d["dh_m"])
        min_c = min(min_c, c)
        if c < -1e-6 or min_parca < -1e-6:
            negatif_ihlal += 1
        mutlak_farklar.append(abs(yeni - d["batarya_j"]))
    return {"geometri_sayaci": vars(sayac),
            "min_toplam_indirgenmis_j": float(min_c),
            "indirgeyici_ihlal_sayisi": int(negatif_ihlal),
            "medyan_kenar_mutlak_enerji_fark_j": float(np.median(mutlak_farklar)),
            "p90_kenar_mutlak_enerji_fark_j": float(np.percentile(mutlak_farklar,90))}


def uzunluk_raporu(G):
    L = np.array([float(d["uzunluk_m"]) for _, _, d in G.edges(data=True)])
    if not L.size:
        raise ValueError("Kenar bulunamadı")
    return {"n_kenar": int(len(L)), "toplam_km": float(L.sum()/1000),
            "medyan_m": float(np.median(L)), "p90_m": float(np.percentile(L,90)),
            "esikler": {str(t): {"n_kenar": int(np.sum(L > t)),
                                  "kenar_payi": float(np.mean(L > t)),
                                  "toplam_km_payi": float(L[L > t].sum()/L.sum())}
                       for t in (100, 200, 500)}}
