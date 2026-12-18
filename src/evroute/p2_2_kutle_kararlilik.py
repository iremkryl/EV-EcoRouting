"""P2.2.1: yalnız kütle (katalog aralığı ve seçilmiş ek yük) için rota duyarlılığı.

Verilen araç isimleri motor kalibrasyonu DEĞİLDİR. Hız/CdA/Crr/verim ortak L1'dir.
Referans rota, yalnızca yüksüz L1 ekonomik rotasıdır. Sonuçların SoC anlamı yoktur.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import math
from statistics import median

from evroute.p2_2_kutle_senaryolari import kutle_senaryosu
from evroute.p2_2_kutle_karsilastirma import tekrar_enerji_grafi
from evroute.rota_motoru import RotaMotoru, rota_ozeti


@dataclass(frozen=True)
class Tanim:
    etiket: str
    kod: str
    togg_kutle_secimi: str = 'orta'
    ek_yuk_kg: float = 0.0


# Karşılaştırma boyunca sabit tutulan, önceden belirlenmiş sekiz kütle senaryosu.
TANIMLAR = (
    Tanim('referans', 'referans'),
    Tanim('referans_yuk75', 'referans', ek_yuk_kg=75),
    Tanim('tesla', 'tesla_modely_rwd_2026'),
    Tanim('tesla_yuk75', 'tesla_modely_rwd_2026', ek_yuk_kg=75),
    Tanim('togg_alt', 'togg_t10x_v2_2025', togg_kutle_secimi='alt'),
    Tanim('togg_orta', 'togg_t10x_v2_2025'),
    Tanim('togg_ust', 'togg_t10x_v2_2025', togg_kutle_secimi='ust'),
    Tanim('togg_orta_yuk75', 'togg_t10x_v2_2025', ek_yuk_kg=75),
)


def yol_kimligi(yol):
    return sha256('|'.join(map(str, yol)).encode('utf-8')).hexdigest()[:16]


def yakin_esit_esigi_wh(sabit_wh, *, mutlak_wh=0.5, goreli_oran=0.001):
    """Önceden belirlenmiş, yalnızca analiz amaçlı eşik; fiziksel hassasiyet değil."""
    if not (math.isfinite(sabit_wh) and math.isfinite(mutlak_wh) and
            math.isfinite(goreli_oran) and mutlak_wh >= 0 and goreli_oran >= 0):
        raise ValueError('Eşikler sonlu ve negatif olmayan değerler olmalı')
    return max(mutlak_wh, abs(sabit_wh) * goreli_oran)


def deneyi_hesapla(G, ornekler, *, mutlak_wh=0.5, goreli_oran=0.001):
    """Tek graf, ortak O-D listesi, sekiz kütle senaryosu.

    Aynı senaryoya ait enerji grafı HER OD için yeniden inşa edilmez.
    Üçlü karşılaştırmalar: (1) referans optimum yol, (2) senaryo optimum,
    (3) ikisi arasındaki model kazancı. Çok yakın kazanımlar ayrı etiketlenir.
    """
    if not ornekler:
        raise ValueError('En az bir O-D çifti olmalı')
    kullanilan = set()
    for ad, u, v in ornekler:
        if u == v or u not in G or v not in G:
            raise ValueError(f'Geçersiz O-D: {ad}')
        if (u, v) in kullanilan:
            raise ValueError(f'Tekrar eden O-D: {ad}')
        kullanilan.add((u, v))

    s = {t.etiket: kutle_senaryosu(t.kod, ek_yuk_kg=t.ek_yuk_kg,
                                   togg_kutle_secimi=t.togg_kutle_secimi)
         for t in TANIMLAR}
    # Her senaryo için bir graf + bir motor, birden fazla O-D'de yeniden kullanılır.
    g = {k: tekrar_enerji_grafi(G, sen.arac) for k, sen in s.items()}
    motor = {k: RotaMotoru(gg, arac=s[k].arac) for k, gg in g.items()}
    satirlar = []
    for ad, kaynak, hedef in ornekler:
        baz = motor['referans'].en_ekonomik(kaynak, hedef)
        if baz is None:
            raise ValueError(f'Ulaşılamayan O-D: {ad}')
        baz_yol = tuple(baz.yol)
        baz_id = yol_kimligi(baz_yol)
        for t in TANIMLAR:
            key = t.etiket
            eko = motor[key].en_ekonomik(kaynak, hedef)
            if eko is None:
                raise ValueError(f'Rota yok: {ad}, {key}')
            yol = tuple(eko.yol)
            sabit_ozet = rota_ozeti(g[key], baz_yol)
            yeni_ozet = rota_ozeti(g[key], yol)
            sabit_wh = sabit_ozet['batarya_j'] / 3600
            eko_wh = yeni_ozet['batarya_j'] / 3600
            kazanc = sabit_wh - eko_wh
            tolerans = 1e-6  # Sayısal maliyet denetimi; Wh
            if kazanc < -tolerans:
                raise AssertionError(f'Ekonomik optimum sabit yoldan kötü: {ad}/{key}, {kazanc}')
            farkli = yol != baz_yol
            esik = yakin_esit_esigi_wh(sabit_wh, mutlak_wh=mutlak_wh, goreli_oran=goreli_oran)
            sinif = ('AYNI_YOL' if not farkli else
                     'YAKIN_ESDEGER' if kazanc <= esik else 'ANLAMLI_MODEL_FARKI')
            satirlar.append({
                'od_etiketi': ad, 'kaynak': str(kaynak), 'hedef': str(hedef),
                'senaryo': key, 'profil_kodu': t.kod,
                'katalog_kutle_secimi': t.togg_kutle_secimi,
                'ek_yuk_kg': t.ek_yuk_kg,
                'toplam_kutle_kg': s[key].kutle_kg,
                'referans_eko_yol_kimligi': baz_id,
                'yeni_eko_yol_kimligi': yol_kimligi(yol),
                'rota_degisti': farkli, 'rota_degisim_sinifi': sinif,
                'sabit_yol_wh': sabit_wh, 'yeniden_optimum_wh': eko_wh,
                'yeniden_optimum_km': yeni_ozet['mesafe_m'] / 1000,
                'yeniden_optimum_dk': yeni_ozet['sure_s'] / 60,
                'yeniden_optimizasyon_kazanci_wh': kazanc,
                'yakin_esdeger_esik_wh': esik,
            })
    ozet = {
        'deney': 'P2.2.1 / YALNIZCA KUTLE ve EK YUK / ortak L1 fizik varsayimlari',
        'n_od': len(ornekler), 'n_senaryo': len(TANIMLAR), 'n_satir': len(satirlar),
        'yakin_esdeger_mutlak_wh': mutlak_wh,
        'yakin_esdeger_goreli_oran': goreli_oran,
        'ozetler': [],
        'uyari': ('Bu gerçek Togg/Tesla tüketim kıyaslaması değildir. '
                  'Katalog kütleleri dışında bütün katsayılar L1 varsayımı; '
                  '75 kg ek yük deney varsayımıdır. Kapasite yer tutucu; SoC/şarj yok. '
                  'YAKIN_ESDEGER etiketi araştırma amaçlı eşiktir, ölçüm hatası sınırı değildir.'),
    }
    for t in TANIMLAR:
        subset = [x for x in satirlar if x['senaryo'] == t.etiket]
        ozet['ozetler'].append({
            'senaryo': t.etiket,
            'kutle_kg': s[t.etiket].kutle_kg,
            'medyan_eko_wh': median(x['yeniden_optimum_wh'] for x in subset),
            'rota_degisen_od': sum(x['rota_degisti'] for x in subset),
            'yakin_esdeger_od': sum(x['rota_degisim_sinifi'] == 'YAKIN_ESDEGER' for x in subset),
            'anlamli_model_farki_od': sum(x['rota_degisim_sinifi'] == 'ANLAMLI_MODEL_FARKI' for x in subset),
        })
    return satirlar, ozet
