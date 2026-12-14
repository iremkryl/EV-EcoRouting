"""E1 ön-pilot için grafik eşleme, deterministik OD seçimi ve düz-dünya kontrolü.

YALNIZCA TOPLAMSAL enerji. Enerji değerleri saha ölçümü değildir.
"""
from __future__ import annotations

import math
import random
from collections.abc import Mapping

import networkx as nx

from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi


def ortak_topoloji_kontrolu(graflar: Mapping[int, nx.DiGraph]) -> None:
    """DEM varyantları aynı yol ağı ve sabit hız/uzunluğa sahip olmalı.

    L1 modeline göre süre, eğimle değişebilen 3B kenar uzunluğuna bağlıdır.
    Bu nedenle süreler DEM varyantları arasında eşit olmak zorunda değildir;
    her graf kendi başına sure_s = hypot(L, dh) / v koşulunu sağlamalıdır.
    """
    if not graflar:
        raise ValueError("En az bir graf gerekir")
    ilk = next(iter(graflar.values()))
    if not isinstance(ilk, nx.DiGraph) or ilk.is_multigraph():
        raise ValueError("Yalnızca yönlü DiGraph desteklenir")
    n0, e0 = set(ilk), set(ilk.edges)
    if not e0:
        raise ValueError("Boş yol ağı")
    for sigma, g in graflar.items():
        if not isinstance(g, nx.DiGraph) or g.is_multigraph():
            raise ValueError(f"sigma={sigma}: DiGraph bekleniyor")
        if set(g) != n0 or set(g.edges) != e0:
            raise ValueError(f"sigma={sigma}: ağın topolojisi farklı; aynı OD karşılaştırılamaz")
        for u, v in e0:
            a, b = ilk[u][v], g[u][v]
            # DEM sigma, dh_m değerini değiştirir. L1 fizik modelinde
            # sure_s = hypot(uzunluk_m, dh_m) / hiz_ms olduğundan, sürelerin
            # varyantlar arasında tam eşit olmasını istemek yanlış olur.
            # Buna karşılık yolun yatay uzunluğu ve atanan hızı aynı kalmalı.
            for k in ("uzunluk_m", "hiz_kmh"):
                if k not in a or k not in b:
                    raise ValueError(f"sigma={sigma}: eksik kenar özelliği {k}")
                if not math.isclose(float(a[k]), float(b[k]), rel_tol=1e-8, abs_tol=1e-5):
                    raise ValueError(f"sigma={sigma}: kenar {u}->{v} için {k} tutarsız")
            for k in ("uzunluk_m", "hiz_kmh", "dh_m", "sure_s"):
                if k not in b:
                    raise ValueError(f"sigma={sigma}: eksik kenar özelliği {k}")
            L = float(b["uzunluk_m"])
            hiz = float(b["hiz_kmh"])
            dh = float(b["dh_m"])
            sure = float(b["sure_s"])
            if (not all(map(math.isfinite, (L, hiz, dh, sure)))
                    or L <= 0 or hiz <= 0 or sure <= 0):
                raise ValueError(f"sigma={sigma}: kenar {u}->{v} fiziksel öznitelikler geçersiz")
            beklenen_sure = math.hypot(L, dh) / (hiz / 3.6)
            if not math.isclose(sure, beklenen_sure, rel_tol=1e-8, abs_tol=1e-5):
                raise ValueError(f"sigma={sigma}: kenar {u}->{v} için sure_s fizik modeliyle tutarsız")


def ortak_guclu_bilesen(graflar: Mapping[int, nx.DiGraph]) -> set:
    ortak_topoloji_kontrolu(graflar)
    g = next(iter(graflar.values()))
    return set(max(nx.strongly_connected_components(g), key=len))


def mesafe_m(g: nx.DiGraph, u, v) -> float:
    a, b = g.nodes[u], g.nodes[v]
    return math.hypot(float(a["x"]) - float(b["x"]), float(a["y"]) - float(b["y"]))


def od_ornekle(g: nx.DiGraph, izinli: set, n: int, tohum: int, min_m: float = 800.0):
    """Çoğu uzak, bir kısmı karşıt yönlü; aynı seed için aynı OD'ler.

    Bu örneklem temsilî/istatistiksel sonuçlar için yeterli değildir. E1 ön-pilotudur.
    """
    if n < 1 or min_m < 0:
        raise ValueError("n pozitif, min_m negatif olmayan olmalı")
    d = sorted(izinli, key=lambda x: str(x))
    if len(d) < 2:
        raise ValueError("En az iki düğüm gerekir")
    sonuc = []
    gorulen = set()

    def ekle(u, v, etiket):
        if u == v or (u, v) in gorulen or mesafe_m(g, u, v) < min_m:
            return
        gorulen.add((u, v))
        sonuc.append((etiket, u, v))

    def sec(alan, frac):
        sıralı = sorted(d, key=lambda x: (float(g.nodes[x][alan]), str(x)))
        return sıralı[round((len(sıralı) - 1) * frac)]

    for alan, ad in (("x", "doğu-batı"), ("y", "kuzey-güney"), ("yukseklik_m", "yükseklik")):
        u, v = sec(alan, 0.12), sec(alan, 0.88)
        ekle(u, v, ad + " ileri")
        ekle(v, u, ad + " dönüş")

    rng = random.Random(tohum)
    deneme = 0
    while len(sonuc) < n and deneme < max(3000, n * 200):
        u, v = rng.sample(d, 2)
        ekle(u, v, "rastgele pilot")
        deneme += 1
    if len(sonuc) < n:
        raise ValueError(f"En az {min_m:g} m koşulunda yalnızca {len(sonuc)} OD bulundu")
    return sonuc[:n]


def duz_kenar_j(d, arac=REFERANS_ARAC) -> float:
    """Aynı yol/hız altında dh=0 batarya enerjisi (negatif olamaz)."""
    deger = kenar_enerjisi(float(d["uzunluk_m"]), 0.0,
                          float(d["hiz_kmh"]) / 3.6, arac).batarya_j
    if deger < -1e-8:
        raise ValueError("Düz dünyada negatif enerji bulundu")
    return float(deger)


def yol_maliyeti_fonksiyon(g, yol, fonksiyon):
    return float(sum(fonksiyon(g[u][v]) for u, v in zip(yol[:-1], yol[1:])))


def duz_dunya_kontrolu(g: nx.DiGraph, s, t, hizli_yol, arac=REFERANS_ARAC):
    """Aynı OD'de dh=0 iken hızlı ve yeniden optimize edilmiş ekonomik yolu karşılaştır.

    Düz-dünya modelinde tüm kenar ağırlıkları nonnegative; NetworkX Dijkstra uygundur.
    G'nin orijinal kenar ağırlıkları ve düğüm kotları DEĞİŞTİRİLMEZ.
    """
    w = lambda u, v, d: duz_kenar_j(d, arac)
    yol = nx.shortest_path(g, s, t, weight=w, method="dijkstra")
    e_h = yol_maliyeti_fonksiyon(g, hizli_yol, lambda d: duz_kenar_j(d, arac))
    e_e = yol_maliyeti_fonksiyon(g, yol, lambda d: duz_kenar_j(d, arac))
    if e_h + 1e-5 < e_e:
        raise AssertionError("Düz-dünya optimumu hızlı yoldan fazla enerji harcıyor")
    return {
        "duz_hizli_j": e_h,
        "duz_eko_j": e_e,
        "duz_tasarruf_wh": (e_h-e_e)/3600.0,
        "duz_eko_yol": tuple(yol),
    }
