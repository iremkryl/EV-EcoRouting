"""Gerçek ağda tek amaçlı rota motoru (TOPLAMSAL kenar maliyeti; doyma/rezerv YOK).

Optimizasyon türleri:
  TOPLAMSAL  : en_hizli, en_kisa, en_ekonomik  (bu modül)
  SOC_FARKINDA: soc_kisitli_yol.py (bu modülde KULLANILMAZ)
"""
from __future__ import annotations

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.yol_algoritmalari import (astar, en_kucuk_oran, indirgenmis_agirlik, oklid_sezgisel,
                                       potansiyelle_astar, potansiyelle_dijkstra,
                                       yukseklik_potansiyeli)


class RotaMotoru:
    def __init__(self, G, arac=REFERANS_ARAC):
        self.G = G
        self.arac = arac
        self.pi = yukseklik_potansiyeli(G, arac.kutle_kg)
        self.w_ind = indirgenmis_agirlik("batarya_j", self.pi)
        self.lam_sure = en_kucuk_oran(G, "sure_s")
        self.lam_uzunluk = en_kucuk_oran(G, "uzunluk_m")
        self.lam_enerji = en_kucuk_oran(G, self.w_ind)

    def en_hizli(self, s, t):
        return astar(self.G, s, t, "sure_s", oklid_sezgisel(self.G, t, self.lam_sure))

    def en_kisa(self, s, t):
        return astar(self.G, s, t, "uzunluk_m", oklid_sezgisel(self.G, t, self.lam_uzunluk))

    def en_ekonomik(self, s, t):
        return potansiyelle_astar(self.G, s, t, "batarya_j", self.pi,
                                  oklid_sezgisel(self.G, t, self.lam_enerji))

    def en_ekonomik_dijkstra(self, s, t):
        return potansiyelle_dijkstra(self.G, s, t, "batarya_j", self.pi)


def yol_gecerli_mi(G, yol, kaynak, hedef) -> bool:
    yol = tuple(yol)
    return (len(yol) >= 1 and yol[0] == kaynak and yol[-1] == hedef
            and all(G.has_edge(u, v) for u, v in zip(yol[:-1], yol[1:])))


def yol_maliyeti(G, yol, ozellik) -> float:
    return float(sum(G[u][v][ozellik] for u, v in zip(yol[:-1], yol[1:])))


def rota_ozeti(G, yol) -> dict:
    kenarlar = [G[u][v] for u, v in zip(yol[:-1], yol[1:])]
    return {
        "n_kenar": len(kenarlar),
        "mesafe_m": sum(k["uzunluk_m"] for k in kenarlar),
        "sure_s": sum(k["sure_s"] for k in kenarlar),
        "batarya_j": sum(k["batarya_j"] for k in kenarlar),
        "n_negatif_enerjili_kenar": sum(1 for k in kenarlar if k["batarya_j"] < 0),
    }
