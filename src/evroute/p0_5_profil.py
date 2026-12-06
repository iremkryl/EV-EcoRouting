"""P0.5: sentetik gerçek profil karşısında üç modelin kıyaslanması.

A: uç-nokta enerjisi. B: DEM profili. C: histerezis (play) filtrasyonu
sonrası profil enerjisi. Tünel/köprüde A kullanılır. TOPLAMSAL model.
Önemli: bu dosya gerçek araç enerji modelini doğrulamaz.
"""
from __future__ import annotations

import copy
import math
from collections import defaultdict

import numpy as np
from pyproj import Transformer

from evroute.enerji_modeli import REFERANS_ARAC, YERCEKIMI
from evroute.kenar_profili import GeometriSayaci, _koordinatlar, profile_ornekle, profil_enerjisi
from evroute.rota_motoru import RotaMotoru
from evroute.rota_olcutleri import duz_esdeger_enerji_j, yol_enerjisi_j


def ozel_kenar(d):
    """OSM tünel/köprü işareti. İşlenmiş grafımız bool tutar."""
    def aktif(x):
        if isinstance(x, (list, tuple)):
            return any(aktif(y) for y in x)
        if isinstance(x, str):
            return x.strip().lower() not in ("", "0", "no", "false", "none")
        return bool(x)
    return aktif(d.get("tunnel", False)) or aktif(d.get("bridge", False))


def play_suzgeci(h, epsilon_m):
    """Nedensel play/deadband filtresi ve uçlara yumuşak düzeltme.

    Yükselti uçları KESİNLİKLE değişmez. Bu, epsilon-m hata
    modelinin fiziksel kanıtı değildir; alternatif bir yapısal varsayımdır.
    """
    h = np.asarray(h, dtype=float)
    if h.ndim != 1 or h.size < 2 or not np.all(np.isfinite(h)):
        raise ValueError("Geçerli bir yükseklik profili gerekli")
    if not math.isfinite(epsilon_m) or epsilon_m < 0:
        raise ValueError("epsilon negatif/sonsuz olamaz")
    if epsilon_m == 0:
        return h.copy()
    out = np.empty_like(h)
    out[0] = h[0]
    for i in range(1, len(h)):
        delta = h[i] - out[i - 1]
        if delta > epsilon_m:
            out[i] = h[i] - epsilon_m
        elif delta < -epsilon_m:
            out[i] = h[i] + epsilon_m
        else:
            out[i] = out[i - 1]
    # Son noktayı tek bir sahte dik kenar üretmeden düzeltmek için
    # düzeltmeyi yolun tamamına dağıt (düğüm potansiyeli korunur).
    out += np.linspace(0.0, h[-1] - out[-1], len(h))
    out[0], out[-1] = h[0], h[-1]
    return out


def profil_model_graflari(G_goz, G_gercek, idx, goz_dem, gercek_dem,
                           aralik_m=20.0, dogru_aralik_m=10.0,
                           epsilon_m=2.0, arac=REFERANS_ARAC):
    """A/B/C gözlem grafları ve ince profilli *sentetik* referans grafı.

    G_goz/G_gercek: aynı topoloji, düğüm yüksekliği ve enerji eklenmiş.
    OSM'nin özel yol kenarlarında üçü de uç-nokta kullanır.
    Referans özel yol kenarlarında da uç-nokta kullanır: DSM zemin yüzeyi
    köprü tabliyesi veya tünel kotu değildir.
    """
    if aralik_m <= 0 or dogru_aralik_m <= 0:
        raise ValueError("Örnekleme aralığı pozitif olmalı")
    if set(G_goz.nodes) != set(G_gercek.nodes) or set(G_goz.edges) != set(G_gercek.edges):
        raise ValueError("Gözlem/gerçek grafın topolojisi eşit değil")
    ileri = Transformer.from_crs("EPSG:4326", "EPSG:32635", always_xy=True)
    geri = Transformer.from_crs("EPSG:32635", "EPSG:4326", always_xy=True)
    A = G_goz  # kullanımı değiştirmeyiz
    B = copy.deepcopy(G_goz)
    C = copy.deepcopy(G_goz)
    T = copy.deepcopy(G_gercek)
    sayac = GeometriSayaci()
    min_red = math.inf
    n_ozel = 0
    signed_groups = defaultdict(list)
    length_labels = ((0, 30, "0_30"), (30, 100, "30_100"),
                     (100, 200, "100_200"), (200, 500, "200_500"),
                     (500, float("inf"), "500_plus"))
    for u, v, d in A.edges(data=True):
        sp = ozel_kenar(d)
        n_ozel += int(sp)
        label = next(name for lo, hi, name in length_labels if lo <= float(d["uzunluk_m"]) < hi)
        if sp:
            # M2 kuralı: profil görünürde mevcut olsa da KÖPRÜ/TÜNEL için kullanılmaz
            e_t = float(G_gercek[u][v]["batarya_j"])
            e_b = e_c = float(d["batarya_j"])
        else:
            coords = _koordinatlar(u, v, A, idx, sayac)
            lt, dht = profile_ornekle(T, u, v, coords, gercek_dem, ileri, geri, dogru_aralik_m)
            e_t, _ = profil_enerjisi(lt, dht, float(d["hiz_kmh"]), arac)
            li, dh = profile_ornekle(A, u, v, coords, goz_dem, ileri, geri, aralik_m)
            e_b, _ = profil_enerjisi(li, dh, float(d["hiz_kmh"]), arac)
            h = np.r_[0.0, np.cumsum(dh)]
            yeni_h = play_suzgeci(h, epsilon_m)
            e_c, _ = profil_enerjisi(li, np.diff(yeni_h), float(d["hiz_kmh"]), arac)
        B[u][v]["batarya_j"] = float(e_b)
        C[u][v]["batarya_j"] = float(e_c)
        T[u][v]["batarya_j"] = float(e_t)
        for ad, cost in (("A", d["batarya_j"]), ("B", e_b), ("C", e_c)):
            signed_groups[(ad, "ozel" if sp else "normal", label)].append(float(cost - d["batarya_j"]))
        for GG, energy, dh_node in ((B, e_b, d["dh_m"]),
                                    (C, e_c, d["dh_m"]),
                                    (T, e_t, G_gercek[u][v]["dh_m"])):
            red = energy - arac.kutle_kg * YERCEKIMI * float(dh_node)
            min_red = min(min_red, red)
            if red < -1e-5:
                raise AssertionError(f"Potansiyel teoremi ihlali {u}->{v}: {red}")
    groups = [{"model": m, "ozel": sp, "uzunluk_sinifi_m": lb,
               "n": len(vals), "medyan_imzali_fark_j": float(np.median(vals)),
               "p90_mutlak_fark_j": float(np.percentile(np.abs(vals), 90))}
              for (m, sp, lb), vals in sorted(signed_groups.items())]
    return {"A": A, "B": B, "C": C, "T": T}, {
        "n_ozel_kenar": n_ozel, "minimum_indirgenmis_j": float(min_red),
        "n_eslesen_geometri": sayac.gercek_geometri,
        "n_fallback": sayac.duz_cizgi_fallback,
        "imzali_kenar_teshisi": groups,
    }


def karsilastir(graflar, odler, arac=REFERANS_ARAC):
    """Her modelin seçtiği yolu BİLİNEN sentetik gerçek profile göre değerlendir.

    ΔE = modelin kendi yolunu tahmin ettiği enerji - o yolun T enerjisi.
    D = sentetik doğru graf üzerinde en hızlı yolun düz eşdeğer enerjisi.
    """
    truth = graflar["T"]
    motor_truth = RotaMotoru(truth, arac)
    motors = {m: RotaMotoru(graflar[m], arac) for m in ("A", "B", "C")}
    detay = []
    for odno, (s, t) in enumerate(odler):
        opt = motor_truth.en_ekonomik(s, t)
        fast = motor_truth.en_hizli(s, t)
        if opt is None or fast is None:
            raise ValueError("Bağlantısız OD")
        d = duz_esdeger_enerji_j(truth, fast.yol, arac)
        if d <= 0:
            raise ValueError("Düz eşdeğer enerji negatif")
        optimum = yol_enerjisi_j(truth, opt.yol)
        for model in ("A", "B", "C"):
            candidate = motors[model].en_ekonomik(s, t)
            if candidate is None:
                raise ValueError("Model OD'si bağlantısız")
            e_truth = yol_enerjisi_j(truth, candidate.yol)
            e_pred = yol_enerjisi_j(graflar[model], candidate.yol)
            regret = (e_truth - optimum) / d
            if regret < -1e-6:
                raise AssertionError("Sentetik oracle optimali kayboldu")
            detay.append({
                "od": odno, "kaynak": str(s), "hedef": str(t), "model": model,
                "imzali_hata_norm": (e_pred - e_truth) / d,
                "mutlak_hata_norm": abs(e_pred - e_truth) / d,
                "pisman_norm": max(0.0, regret),
                "yol_gercek_j": e_truth, "yol_tahmin_j": e_pred,
                "gercek_opt_j": optimum,
                "rota_gercek_optimum_mu": tuple(candidate.yol) == tuple(opt.yol),
            })
    out = []
    for model in ("A", "B", "C"):
        rows = [r for r in detay if r["model"] == model]
        ae = np.array([r["mutlak_hata_norm"] for r in rows])
        signed = np.array([r["imzali_hata_norm"] for r in rows])
        regret = np.array([r["pisman_norm"] for r in rows])
        out.append({"model": model, "n_od": len(rows),
                    "medyan_abs_hata_norm": float(np.median(ae)),
                    "p90_abs_hata_norm": float(np.percentile(ae, 90)),
                    "medyan_imzali_hata_norm": float(np.median(signed)),
                    "p90_pisman_norm": float(np.percentile(regret, 90)),
                    "medyan_pisman_norm": float(np.median(regret)),
                    "rota_tam_eslesme_pay": float(np.mean([r["rota_gercek_optimum_mu"] for r in rows]))})
    return out, detay


def kosullu_karar(rows, eps=1e-12):
    """Ön yazılı keşifsel eşikler (danışman onayı henüz alınmadı).

    Her senaryo hücresinde en basit kabul edilen modeli döndürür.
    Gecmeyen durumlar açıkça 'ARALIK_RAPORLA' olur.
    """
    for model in ("A", "C", "B"):
        r = next((x for x in rows if x["model"] == model), None)
        if r is not None and (r["medyan_abs_hata_norm"] <= 0.03+eps
                              and r["p90_abs_hata_norm"] <= 0.10+eps
                              and r["p90_pisman_norm"] <= 0.05+eps):
            return model
    return "ARALIK_RAPORLA"
