"""L1 fiziksel enerji modeli. Tüm büyüklükler SI: m, s, kg, N, J, W."""
from __future__ import annotations

import math
from dataclasses import dataclass

YERCEKIMI = 9.81        # m/s^2 (yaklaşık; standart değer 9,80665)
J_KWH_BASINA = 3.6e6    # 1 kWh = 3,6 MJ


def kwh_den_j(kwh: float) -> float:
    return kwh * J_KWH_BASINA


def j_den_kwh(joule: float) -> float:
    return joule / J_KWH_BASINA


@dataclass(frozen=True)
class AracParametreleri:
    ad: str
    kutle_kg: float
    yuvarlanma_katsayisi: float    # C_rr, boyutsuz
    cd_a_m2: float                 # Cd * A
    tahrik_verimi: float           # eta_d: batarya -> tekerlek
    rejen_verimi: float            # eta_r: tekerlek -> batarya
    yardimci_guc_w: float
    kullanilabilir_kapasite_kwh: float
    hava_yogunlugu_kg_m3: float = 1.2

    def __post_init__(self):
        if self.kutle_kg <= 0:
            raise ValueError("kutle_kg > 0 olmalı")
        if not 0.0 <= self.yuvarlanma_katsayisi < 0.1:
            raise ValueError("yuvarlanma_katsayisi [0, 0.1) aralığında olmalı")
        if self.cd_a_m2 <= 0:
            raise ValueError("cd_a_m2 > 0 olmalı")
        if not 0.0 < self.tahrik_verimi <= 1.0:
            raise ValueError("tahrik_verimi (0, 1] aralığında olmalı")
        if not 0.0 <= self.rejen_verimi <= 1.0:
            raise ValueError("rejen_verimi [0, 1] aralığında olmalı")
        if self.yardimci_guc_w < 0:
            raise ValueError("yardimci_guc_w >= 0 olmalı")
        if self.kullanilabilir_kapasite_kwh <= 0:
            raise ValueError("kullanilabilir_kapasite_kwh > 0 olmalı")
        if self.hava_yogunlugu_kg_m3 <= 0:
            raise ValueError("hava_yogunlugu_kg_m3 > 0 olmalı")


# VARSAYIMSAL referans araç (kaynaklı değil, gerçek bir araç modeli değil).
REFERANS_ARAC = AracParametreleri(
    ad="Referans (genel, varsayımsal)",
    kutle_kg=1800.0,
    yuvarlanma_katsayisi=0.010,
    cd_a_m2=0.64,
    tahrik_verimi=0.90,
    rejen_verimi=0.65,
    yardimci_guc_w=500.0,
    kullanilabilir_kapasite_kwh=50.0,
)


@dataclass(frozen=True)
class KenarEnerjisi:
    yol_uzunlugu_m: float   # s = hypot(L, dh)
    sure_s: float
    yuvarlanma_j: float
    aerodinamik_j: float
    yercekimi_j: float
    tekerlek_j: float
    yardimci_j: float
    batarya_j: float        # >0 tüketim, <0 geri kazanım


def kenar_enerjisi(uzunluk_m: float, dh_m: float, hiz_ms: float,
                   arac: AracParametreleri) -> KenarEnerjisi:
    """Bir kenar için batarya enerjisi.

    uzunluk_m: yatay uzunluk L, dh_m: yükseklik farkı (hedef - kaynak),
    hiz_ms: sabit hız (m/s).
    """
    if uzunluk_m <= 0 or hiz_ms <= 0:
        raise ValueError("uzunluk_m > 0 ve hiz_ms > 0 olmalı")
    s = math.hypot(uzunluk_m, dh_m)
    yuvarlanma = arac.kutle_kg * YERCEKIMI * arac.yuvarlanma_katsayisi * uzunluk_m
    aero = 0.5 * arac.hava_yogunlugu_kg_m3 * arac.cd_a_m2 * hiz_ms ** 2 * s
    yercekimi = arac.kutle_kg * YERCEKIMI * dh_m
    tekerlek = yuvarlanma + aero + yercekimi
    sure = s / hiz_ms
    yardimci = arac.yardimci_guc_w * sure
    if tekerlek >= 0:
        batarya = tekerlek / arac.tahrik_verimi + yardimci
    else:
        batarya = arac.rejen_verimi * tekerlek + yardimci
    return KenarEnerjisi(s, sure, yuvarlanma, aero, yercekimi, tekerlek, yardimci, batarya)


def indirgenmis_maliyet_j(kenar: KenarEnerjisi, dh_m: float,
                          arac: AracParametreleri) -> float:
    """c'(e) = c(e) - m*g*dh  (potansiyel: pi(v) = m*g*h(v))."""
    return kenar.batarya_j - arac.kutle_kg * YERCEKIMI * dh_m


def kirilma_egimi(hiz_ms: float, arac: AracParametreleri) -> float:
    """Tekerlek enerjisinin sıfır olduğu iniş eğimi (oran; negatif sayı)."""
    k = (0.5 * arac.hava_yogunlugu_kg_m3 * arac.cd_a_m2 * hiz_ms ** 2
         / (arac.kutle_kg * YERCEKIMI))
    crr = arac.yuvarlanma_katsayisi
    phi = math.atan(crr)
    theta = math.asin(-k / math.sqrt(1.0 + crr ** 2)) - phi
    return math.tan(theta)
