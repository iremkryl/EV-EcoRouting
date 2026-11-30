"""D5b: bilinen sentetik arazi üzerinde rota seçiminin yükseklik hatasına duyarlılığı.

Bu modül hiçbir gerçek İstanbul enerji tasarrufu tahmini yapmaz. Gerçek OSM grafı
yalnızca yol ağı GEOMETRİSİ ve varsayımsal hızlar için kullanılır. 'Gerçek' yükseklik,
D4d'deki analitik sentetik fonksiyondur. Bütün sonuçlar bu modele koşulludur.

Önemli deney tasarımı: Her tohumda aynı OD çiftleri ve aynı hızlı referans rotası,
tüm gürültü / korelasyon / yumuşatma varyantlarında aynen kullanılır. En hızlı
referans, sentetik doğru yüksekliklerden hesaplanır; böylelikle yalnızca ekonomik
rota seçimi ve enerji tahmin hatası karşılaştırılır (bu tercih raporda açıklanır).
"""
from __future__ import annotations

import math
from collections import defaultdict

import networkx as nx
import numpy as np

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.rota_motoru import RotaMotoru, rota_ozeti
from evroute.rota_olcutleri import (duz_esdeger_enerji_j, pisman_olcutleri,
                                  tasarruf_olcutleri, yol_enerjisi_j)
from evroute.sentetik_ikiz import (gercek_grafi, rastgele_yollar,
                                  sentetik_dem, varyant_grafi)


def deney_olcegi(kayitlar: list[dict]) -> dict:
    """OD ayrıntılarından tek senaryonun dağılım ölçütlerini üretir.

    Kayıp değerler sessizce sıfır yapılmaz; kaç OD'de yüzde tasarrufun tanımlı
    olduğu ayrıca raporlanır. P90 yalnızca bu OD örneklemine aittir.
    """
    if not kayitlar:
        raise ValueError("En az bir OD sonucu gerekli")

    def medyan(key):
        a = [k[key] for k in kayitlar if k[key] is not None]
        return float(np.median(a)) if a else None

    def p90(key, mutlak=False):
        a = [abs(k[key]) if mutlak else k[key] for k in kayitlar if k[key] is not None]
        return float(np.percentile(a, 90)) if a else None

    return {
        "n_od": len(kayitlar),
        "n_pisman_pozitif": sum(k["pisman_j"] > 1e-6 for k in kayitlar),
        "n_ayni_eko_yol": sum(k["ayni_eko_yol"] for k in kayitlar),
        "pisman_norm_medyan": medyan("pisman_norm"),
        "pisman_norm_p90": p90("pisman_norm"),
        "pisman_wh_medyan": medyan("pisman_wh"),
        "pisman_wh_p90": p90("pisman_wh"),
        "gercek_tasarruf_norm_medyan": medyan("gercek_tasarruf_norm"),
        "tasarruf_hata_norm_medyan": medyan("tasarruf_hata_norm"),
        "tasarruf_hata_norm_mutlak_p90": p90("tasarruf_hata_norm", mutlak=True),
        "n_tasarruf_yuzde_gecerli": sum(k["tasarruf_hata_pp"] is not None for k in kayitlar),
        "tasarruf_hata_pp_medyan": medyan("tasarruf_hata_pp"),
        "tasarruf_hata_pp_mutlak_p90": p90("tasarruf_hata_pp", mutlak=True),
        "dugum_yogunlugu_farki_medyan": medyan("dugum_yogunlugu_farki"),
    }


def secilen_ve_optimal_karsilastir(G_tahmin, G_dogru, yol_sec, yol_opt, yol_hizli,
                                  arac=REFERANS_ARAC) -> dict:
    """Tahminle seçilmiş yolun DOĞRU sentetik graf üzerindeki kaybını ölçer.

    Tasarruf tahmini: aynı hızlı referans yoluna göre G_tahmin üzerinde hesaplanır;
    gerçekleşen tasarruf: aynı iki yolun G_dogru üzerindeki maliyetlerine göre.
    Yüzde puan ancak her iki graf için payda yeterliyse üretilir.
    """
    if yol_sec[0] != yol_opt[0] or yol_sec[-1] != yol_opt[-1]:
        raise ValueError("Aynı OD çifti karşılaştırılmalı")
    if yol_hizli[0] != yol_opt[0] or yol_hizli[-1] != yol_opt[-1]:
        raise ValueError("Hızlı referans aynı OD çiftinden olmalı")
    pm = pisman_olcutleri(G_dogru, yol_sec, yol_opt, arac)
    gercek = tasarruf_olcutleri(G_dogru, yol_hizli, yol_sec, arac)
    tahmin = tasarruf_olcutleri(G_tahmin, yol_hizli, yol_sec, arac)
    # Normalizasyon paydası her iki graf için aynı (gerçek hızlı yolun düz enerjisi)
    # olduğundan, tahmin hatası yalnızca karşılaştırılan batarya maliyetlerini yansıtır.
    d_hizli = gercek["duz_esdeger_hizli_j"]
    tahmin_norm = tahmin["tasarruf_j"] / d_hizli
    hata_norm = tahmin_norm - gercek["tasarruf_norm"]
    e_h_gercek = gercek["e_hizli_j"]
    e_h_tahmin = tahmin["e_hizli_j"]
    # Aynı gerçek düz eşdeğer referans ile denominator uygunluğu; keyfi eşik D5a'dan.
    yuzde_uygun = e_h_gercek >= 0.25 * d_hizli and e_h_tahmin >= 0.25 * d_hizli
    hata_pp = (100.0 * (tahmin["tasarruf_j"] / e_h_tahmin
                        - gercek["tasarruf_j"] / e_h_gercek)) if yuzde_uygun else None

    def yogunluk(yol):
        oz = rota_ozeti(G_dogru, yol)
        return 1000.0 * oz["n_kenar"] / oz["mesafe_m"]

    return {
        "ayni_eko_yol": tuple(yol_sec) == tuple(yol_opt),
        "pisman_j": pm["pisman_j"],
        "pisman_wh": pm["pisman_wh"],
        "pisman_norm": pm["pisman_norm"],
        "pisman_bagil": pm["pisman_bagil"],
        "gercek_tasarruf_norm": gercek["tasarruf_norm"],
        "tahmin_tasarruf_norm": tahmin_norm,
        "tasarruf_hata_norm": hata_norm,
        "tasarruf_hata_pp": hata_pp,
        "gercek_tasarruf_wh": gercek["tasarruf_wh"],
        "tahmin_tasarruf_wh": tahmin["tasarruf_wh"],
        "dugum_yogunlugu_farki": yogunluk(yol_sec) - yogunluk(yol_opt),
        "opt_dugum_km": yogunluk(yol_opt),
        "sec_dugum_km": yogunluk(yol_sec),
    }


def referanslari_hazirla(G_taban, tohum: int, n_cift: int = 20,
                         min_uzunluk_m: float = 1000.0, arac=REFERANS_ARAC):
    """Aynı tohum ve ağ üzerinde tekrarlanabilir OD çifti + gerçek optimumları.

    D4d rastgele_yollar fonksiyonu önce OD'lerin erişilebilirliğini ve en kısa
    mesafe rota uzunluğunu kontrol eder. Aynı (s,t) tekrarını atarız.
    """
    ids = list(G_taban.nodes)
    lon0 = float(np.mean([G_taban.nodes[n]["boylam"] for n in ids]))
    lat0 = float(np.mean([G_taban.nodes[n]["enlem"] for n in ids]))
    sinir = (min(G_taban.nodes[n]["boylam"] for n in ids),
             min(G_taban.nodes[n]["enlem"] for n in ids),
             max(G_taban.nodes[n]["boylam"] for n in ids),
             max(G_taban.nodes[n]["enlem"] for n in ids))
    G_dogru = gercek_grafi(G_taban, lon0, lat0)
    enerji_ozniteliklerini_ekle(G_dogru, arac)
    motor = RotaMotoru(G_dogru, arac)
    # 2*n örnek: yinelenen OD varsa n taneye filtreleme payı.
    adaylar = rastgele_yollar(G_taban, n_cift=2 * n_cift, tohum=tohum,
                              min_uzunluk_m=min_uzunluk_m)
    gorulen = set()
    referanslar = []
    for yol in adaylar:
        s, t = yol[0], yol[-1]
        if (s, t) in gorulen:
            continue
        gorulen.add((s, t))
        eko = motor.en_ekonomik(s, t)
        hizli = motor.en_hizli(s, t)
        if eko is None or hizli is None:
            continue
        referanslar.append({"s": s, "t": t, "opt": eko.yol, "hizli": hizli.yol})
        if len(referanslar) >= n_cift:
            break
    if len(referanslar) != n_cift:
        raise ValueError(f"Yeterli OD bulunamadı: istenen={n_cift}, bulunan={len(referanslar)}")
    return G_dogru, sinir, lon0, lat0, referanslar


def tek_senaryo(G_taban, G_dogru, referanslar, dem, sigma_m: float,
                 lat0: float, arac=REFERANS_ARAC):
    """Tek gürültü alanı + tek sigma için rota pişmanlığı ve tasarruf hatası."""
    if sigma_m < 0:
        raise ValueError("sigma_m negatif olamaz")
    tur = "ham" if sigma_m == 0 else "dem"
    G_tahmin = varyant_grafi(G_taban, dem, tur, sigma_m, lat0)
    enerji_ozniteliklerini_ekle(G_tahmin, arac)
    motor = RotaMotoru(G_tahmin, arac)
    detay = []
    for i, ref in enumerate(referanslar):
        eko = motor.en_ekonomik(ref["s"], ref["t"])
        if eko is None:
            raise ValueError(f"OD bulunamadı: {ref['s']} -> {ref['t']}")
        row = secilen_ve_optimal_karsilastir(G_tahmin, G_dogru, eko.yol,
                                            ref["opt"], ref["hizli"], arac)
        row.update(od_no=i, kaynak=str(ref["s"]), hedef=str(ref["t"]))
        detay.append(row)
    return deney_olcegi(detay), detay


def yeryuzu_hatasi_uret(sinir, lon0, lat0, gurultu_m, korelasyon_m, tohum,
                         bina_orani=0.03):
    """D4d gürültü modelini değiştirmeden kullanır; sıfır gürültüde bina da sıfır."""
    return sentetik_dem(sinir, lon0, lat0, gurultu_m,
                        korelasyon_m=korelasyon_m,
                        bina_orani=bina_orani if gurultu_m > 0 else 0.0,
                        tohum=tohum)
