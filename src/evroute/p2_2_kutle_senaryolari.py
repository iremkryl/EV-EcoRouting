"""P2.2: katalog kütlesi + ortak L1 fizik varsayımlarıyla duyarlılık SENARYOSU.

Üreticiye kalibre edilmiş Togg/Tesla enerji modeli DEĞİLDİR.
SoC hesabında kullanmak için gerçek kullanılabilir kapasite mevcut değildir;
buradaki AracParametreleri.kullanilabilir_kapasite_kwh=50 kWh, yalnızca
mevcut enerji denkleminin veri sınıfını dolduran L1 *yer tutucu* değeridir.
Kütle duyarlılığında batarya kapasitesi kullanılmaz. Bu nesneyi doğrudan
SoC hesaplarına aktarmayın; `soc_icin_hazir` her gerçek modelde False olur.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import math

from evroute.arac_profilleri import profil_getir
from evroute.enerji_modeli import AracParametreleri, REFERANS_ARAC


@dataclass(frozen=True)
class KutleSenaryosu:
    kod: str
    ad: str
    arac: AracParametreleri
    bos_kutle_kaynagi: str
    ek_yuk_kg: float
    kaynak_kutle_kg: float
    kaynak_url: str
    soc_icin_hazir: bool
    notlar: str

    @property
    def kutle_kg(self) -> float:
        return self.arac.kutle_kg

    def rapor(self) -> dict:
        return {
            'kod': self.kod, 'ad': self.ad,
            'kaynak_kutle_kg': self.kaynak_kutle_kg,
            'toplam_senaryo_kutle_kg': self.kutle_kg,
            'katalog_kutle_secimi': self.bos_kutle_kaynagi,
            'ek_yuk_kg': self.ek_yuk_kg,
            'kaynak': self.kaynak_url,
            'soc_icin_hazir': self.soc_icin_hazir,
            'ortak_fizik_varsayimlari': {
                'crr': self.arac.yuvarlanma_katsayisi,
                'cda_m2': self.arac.cd_a_m2,
                'tahrik_verimi': self.arac.tahrik_verimi,
                'rejen_verimi': self.arac.rejen_verimi,
                'yardimci_w': self.arac.yardimci_guc_w,
            },
            'notlar': self.notlar,
        }


def kutle_senaryosu(kod: str, *, ek_yuk_kg: float = 0.0,
                     togg_kutle_secimi: str = 'orta') -> KutleSenaryosu:
    """Katalogdan yalnızca kütle bilgisini alır; tüm diğer fizik L1 varsayımı.

    Togg'un katalogdaki boş kütlesi aralıktır, 'orta' aralık orta noktasıdır.
    Tesla boş kütle tanımıyla Togg 'şoför hariç' tanımı birebir eşit olmayabilir.
    """
    if not isinstance(ek_yuk_kg, (float, int)) or not math.isfinite(ek_yuk_kg) or ek_yuk_kg < 0:
        raise ValueError('ek_yuk_kg sonlu ve >= 0 olmalı')
    if togg_kutle_secimi not in ('alt', 'orta', 'ust'):
        raise ValueError('togg_kutle_secimi: alt, orta veya ust olmalı')
    p = profil_getir(kod)
    if p.bos_kutle_araligi_kg:
        alt, ust = p.bos_kutle_araligi_kg
        k = {'alt': alt, 'orta': (alt+ust)/2, 'ust': ust}[togg_kutle_secimi]
        kutle_notu = f'Katalog aralığı {alt:g}–{ust:g} kg; {togg_kutle_secimi} seçildi'
    elif p.bos_kutle_kg is not None:
        k = p.bos_kutle_kg
        kutle_notu = 'Katalogda belirtilen tek değer'
    else:
        raise ValueError(f'{kod}: kütle katalogda yok')
    toplam = k + ek_yuk_kg
    arac = replace(REFERANS_ARAC, ad=f'{p.ad} — KÜTLE DUYARLILIĞI / L1 varsayımları',
                   kutle_kg=toplam)
    notlar = ('Üretici enerji modeli veya gerçek tüketim iddiası DEĞİL. Kütle dışındaki '
              'Crr, CdA, verimler ve yardımcı güç referans L1 varsayımlarıdır. '
              'AracParametreleri içindeki 50 kWh batarya, yalnızca yer tutucudur; '
              'bu gerçek araca ait kullanılabilir kapasite değildir. SoC için KULLANILMAZ. '
              'Togg ve Tesla boş kütle tanımları doğrudan karşılaştırılabilir olmayabilir.')
    return KutleSenaryosu(kod, p.ad, arac, kutle_notu, float(ek_yuk_kg), k,
                          p.kaynak, kod == 'referans', notlar)


def soc_araci_al(senaryo: KutleSenaryosu) -> AracParametreleri:
    """Sadece kapasitesi bilinen referans profili SoC kullanabilir."""
    if not senaryo.soc_icin_hazir:
        raise ValueError('Togg/Tesla kütle senaryosunun kullanılabilir batarya kapasitesi ve '
                         'gerçek fizik katsayıları doğrulanmadı; bu senaryoyla SoC hesaplanmaz')
    return senaryo.arac
