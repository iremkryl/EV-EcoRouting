"""P2.0 araç katalog kayıtları: üretici verisi ile model varsayımlarını ayırır.

Bu modül gerçek araç enerji modeli üretmez; katalogdaki batarya brüt kapasitesi,
SoC için gereken **kullanılabilir** kapasitenin yerine geçmez.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class AracKatalogKaydi:
    kod: str
    ad: str
    kaynak: str
    veri_etiketi: str
    brut_batarya_kwh: float | None
    kullanilabilir_batarya_kwh: float | None
    bos_kutle_kg: float | None
    bos_kutle_araligi_kg: tuple[float, float] | None
    wltp_menzil_km: float | None
    wltp_tuketim_kwh_100km: float | None
    notlar: str

    def __post_init__(self):
        for field in ('brut_batarya_kwh', 'kullanilabilir_batarya_kwh',
                      'bos_kutle_kg', 'wltp_menzil_km', 'wltp_tuketim_kwh_100km'):
            value = getattr(self, field)
            if value is not None and (not math.isfinite(value) or value <= 0):
                raise ValueError(f'{field} sonlu ve pozitif olmalı')
        if self.bos_kutle_araligi_kg is not None:
            lo, hi = self.bos_kutle_araligi_kg
            if not (0 < lo <= hi and math.isfinite(lo) and math.isfinite(hi)):
                raise ValueError('Geçersiz boş kütle aralığı')
        if (self.brut_batarya_kwh is not None and self.kullanilabilir_batarya_kwh is not None
                and self.kullanilabilir_batarya_kwh > self.brut_batarya_kwh):
            raise ValueError('Kullanılabilir kapasite brüt kapasiteyi aşamaz')


# Referans: önceki L1 enerji modelinde tanımlanan varsayımsal araç.
# T10X: Togg 2025 T10X katalog V2 RWD Uzun Menzil, PDF teknik tablo.
# Tesla: Tesla Türkiye Model Y Arkadan Çekiş 2026 resmî ürün sayfası.
# Model yılı / katalog revizyonu değiştirilirse bu kayıtlar yeniden doğrulanmalıdır.
KATALOG = {
    'referans': AracKatalogKaydi(
        kod='referans', ad='Deneysel referans araç (L1)',
        kaynak='src/evroute/enerji_modeli.py (proje varsayımı)', veri_etiketi='L1 referans',
        brut_batarya_kwh=None, kullanilabilir_batarya_kwh=50.0,
        bos_kutle_kg=1800.0, bos_kutle_araligi_kg=None,
        wltp_menzil_km=None, wltp_tuketim_kwh_100km=None,
        notlar='Gerçek marka/model değildir; tüm fizik katsayıları deneysel varsayımdır.'),
    'togg_t10x_v2_2025': AracKatalogKaydi(
        kod='togg_t10x_v2_2025', ad='Togg T10X V2 RWD Uzun Menzil (2025 AB katalogu)',
        kaynak='https://trumore-cdn.togg.cloud/eu_catalog/T10X_eu_catalog_de.pdf#page=27',
        veri_etiketi='2025 AB katalogu (Almanca), teknik tablo, sayfa 27-28',
        brut_batarya_kwh=88.5, kullanilabilir_batarya_kwh=None,
        bos_kutle_kg=None, bos_kutle_araligi_kg=(2126.0, 2162.0),
        wltp_menzil_km=523.0, wltp_tuketim_kwh_100km=19.1,
        notlar='88,5 kWh BRÜT; 2025 AB varyantına aittir. Türkiye katalog revizyonlarıyla karıştırılmamalıdır. '
                'Boş kütle sürücü hariç aralıktır. Kullanılabilir kapasite, CdA ve gerçek verimler belirsiz.'),
    'tesla_modely_rwd_2026': AracKatalogKaydi(
        kod='tesla_modely_rwd_2026', ad='Tesla Model Y Arkadan Çekiş (Türkiye 2026)',
        kaynak='https://www.tesla.com/tr_TR/modely',
        veri_etiketi='Tesla Türkiye, 22.12.2026 kaynak kontrolü',
        brut_batarya_kwh=None, kullanilabilir_batarya_kwh=None,
        bos_kutle_kg=1906.0, bos_kutle_araligi_kg=None,
        wltp_menzil_km=534.0, wltp_tuketim_kwh_100km=13.1,
        notlar='Batarya brüt ve kullanılabilir kapasitesi bu resmî sayfada belirtilmiyor; '
                'üçüncü taraf tahminleri üretici onaylı değer olarak kullanılmamalıdır.'),
}


def profil_getir(kod: str) -> AracKatalogKaydi:
    try:
        return KATALOG[kod]
    except KeyError as exc:
        raise ValueError(f'Bilinmeyen profil: {kod}. Seçenekler: {", ".join(KATALOG)}') from exc


def soc_icin_kapasite(profil: AracKatalogKaydi, *, acik_kullanilabilir_kwh: float | None = None) -> float:
    """Brüt kapasiteyi asla örtük olarak kullanılabilir kapasiteye çevirmez."""
    kap = acik_kullanilabilir_kwh
    if kap is None:
        kap = profil.kullanilabilir_batarya_kwh
    if kap is None:
        raise ValueError(f'{profil.ad}: kullanılabilir batarya kapasitesi doğrulanmadı. '
                         'Varsayım kullanılacaksa acik_kullanilabilir_kwh değerini açıkça belirt.')
    if not math.isfinite(kap) or kap <= 0:
        raise ValueError('Kullanılabilir kapasite sonlu ve pozitif olmalı')
    if profil.brut_batarya_kwh is not None and kap > profil.brut_batarya_kwh + 1e-9:
        raise ValueError('Kullanılabilir batarya brüt kapasiteyi aşamaz')
    return float(kap)
