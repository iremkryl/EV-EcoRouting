"""Rota düzeyi ölçütler (saf fonksiyonlar). Tüm enerjiler batarya tarafı, joule.

Tanımlar (E = yol boyunca batarya enerjisi toplamı, NET; negatif olabilir):
  E*  : GERÇEK arazide en düşük enerjili yolun enerjisi,  E^ : seçilen yolun GERÇEK enerjisi
  pişmanlık (mutlak)  R = E^ - E*  >= 0            [J, Wh = J/3600]
  D   : 'düz eşdeğer enerji' = optimal yolun, tüm dh = 0 alınarak hesaplanan enerjisi (> 0)
  pişmanlık (norm.)   R / D                         her zaman tanımlı (D > 0)
  pişmanlık (bağıl)   R / E*  yalnızca E* >= bagil_esik * D ise; aksi halde None
                      (bu koşulda R/E* <= R / (bagil_esik * D) = 4 * R/D, payda iyi koşullu)
  tasarruf (mutlak)   T = E_hizli - E_eko           [J]
  tasarruf (norm.)    T / D_hizli
  tasarruf (yüzde)    T / E_hizli yalnızca E_hizli >= bagil_esik * D_hizli ise; aksi halde None
"""
from __future__ import annotations

from evroute.enerji_modeli import kenar_enerjisi

WH_J = 3600.0


def yol_enerjisi_j(G, yol) -> float:
    return float(sum(G[u][v]["batarya_j"] for u, v in zip(yol[:-1], yol[1:])))


def duz_esdeger_enerji_j(G, yol, arac) -> float:
    top = 0.0
    for u, v in zip(yol[:-1], yol[1:]):
        d = G[u][v]
        top += kenar_enerjisi(d["uzunluk_m"], 0.0, d["hiz_kmh"] / 3.6, arac).batarya_j
    return float(top)


def pisman_olcutleri(G_gercek, yol_secilen, yol_optimal, arac, bagil_esik=0.25, tolerans_j=1e-6):
    e_hat = yol_enerjisi_j(G_gercek, yol_secilen)
    e_opt = yol_enerjisi_j(G_gercek, yol_optimal)
    r = e_hat - e_opt
    if r < -tolerans_j:
        raise ValueError(f"Seçilen yol 'optimal'den daha iyi ({r:.6f} J): optimal yol gerçekten "
                         "optimal değil ya da graflar aynı topolojide değil")
    r = max(r, 0.0)
    d = duz_esdeger_enerji_j(G_gercek, yol_optimal, arac)
    return {
        "e_opt_j": e_opt, "e_secilen_j": e_hat, "duz_esdeger_j": d,
        "pisman_j": r, "pisman_wh": r / WH_J, "pisman_norm": r / d,
        "pisman_bagil": (r / e_opt) if e_opt >= bagil_esik * d else None,
    }


def tasarruf_olcutleri(G_gercek, yol_hizli, yol_eko, arac, bagil_esik=0.25):
    e_h = yol_enerjisi_j(G_gercek, yol_hizli)
    e_e = yol_enerjisi_j(G_gercek, yol_eko)
    t = e_h - e_e
    d = duz_esdeger_enerji_j(G_gercek, yol_hizli, arac)
    return {
        "e_hizli_j": e_h, "e_eko_j": e_e, "duz_esdeger_hizli_j": d,
        "tasarruf_j": t, "tasarruf_wh": t / WH_J, "tasarruf_norm": t / d,
        "tasarruf_yuzde": (t / e_h) if e_h >= bagil_esik * d else None,
    }
