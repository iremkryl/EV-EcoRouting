"""P2.2: sabit O-D için aynı fizik varsayımlarında yalnızca kütle duyarlılığı.

Enerji grafını yeniden oluşturur, referans grafını MUTASYONA UĞRATMAZ.
Referans optimum yolu ile her senaryonun tekrar optimize edilmiş optimumunu
ayrı sunar; iki etkisi aynı kavrammış gibi karşılaştırılmaz.
"""
from __future__ import annotations

import math

from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.rota_motoru import RotaMotoru, rota_ozeti
from evroute.p2_2_kutle_senaryolari import KutleSenaryosu, kutle_senaryosu


def tekrar_enerji_grafi(G, arac):
    """L1 hız modeli üzerinden tüm kenar enerjilerini yeni kütleyle hesapla."""
    yeni = G.copy()  # NetworkX bağımsız kenar öznitelik sözlükleri üretir.
    for u, v, d in yeni.edges(data=True):
        if 'uzunluk_m' not in d or 'dh_m' not in d:
            raise ValueError(f'Kenar verisi eksik: {u}->{v}')
        if not (math.isfinite(float(d['uzunluk_m'])) and float(d['uzunluk_m']) > 0
                and math.isfinite(float(d['dh_m']))):
            raise ValueError(f'Geçersiz yol geometrisi: {u}->{v}')
    return enerji_ozniteliklerini_ekle(yeni, arac=arac)


def karsilastir(G, kaynak, hedef, *, ek_yuk_kg=0.0, togg_kutle_secimi='orta'):
    """Aynı graf, başlangıç, hedef ve hızı koruyup kütleyi değiştir."""
    if kaynak == hedef or kaynak not in G or hedef not in G:
        raise ValueError('Farklı ve mevcut başlangıç/hedef düğümleri gerekli')
    kodlar = ('referans', 'togg_t10x_v2_2025', 'tesla_modely_rwd_2026')
    senaryolar = [kutle_senaryosu(k, ek_yuk_kg=ek_yuk_kg,
                                 togg_kutle_secimi=togg_kutle_secimi) for k in kodlar]
    baz = tekrar_enerji_grafi(G, senaryolar[0].arac)
    baz_eko = RotaMotoru(baz, arac=senaryolar[0].arac).en_ekonomik(kaynak, hedef)
    if baz_eko is None:
        raise ValueError('Başlangıç-hedef arasında ulaşılabilir yol yok')
    baz_yol = tuple(baz_eko.yol)
    sonuc = []
    for s in senaryolar:
        g = tekrar_enerji_grafi(G, s.arac)
        motor = RotaMotoru(g, arac=s.arac)  # Potansiyel KÜTLEYE göre yenilenir.
        hizli = motor.en_hizli(kaynak, hedef)
        eko = motor.en_ekonomik(kaynak, hedef)
        if hizli is None or eko is None:
            raise ValueError('Bir senaryoda rota bulunamadı')
        kayit = rota_ozeti(g, eko.yol)
        hizli_kayit = rota_ozeti(g, hizli.yol)
        sabit_kayit = rota_ozeti(g, baz_yol)
        sonuc.append({
            'kod': s.kod, 'profil': s.rapor(),
            'en_hizli_wh': hizli_kayit['batarya_j'] / 3600.0,
            'en_hizli_dk': hizli_kayit['sure_s'] / 60.0,
            'ref_eko_yolda_wh': sabit_kayit['batarya_j'] / 3600.0,
            'yeniden_optimize_eko_wh': kayit['batarya_j'] / 3600.0,
            'yeniden_optimize_eko_km': kayit['mesafe_m'] / 1000.0,
            'yeniden_optimize_eko_dk': kayit['sure_s'] / 60.0,
            'ref_eko_yoldan_farkli': tuple(eko.yol) != baz_yol,
            'ref_eko_yola_gore_yeniden_optimizasyon_kazanci_wh':
                (sabit_kayit['batarya_j'] - kayit['batarya_j']) / 3600.0,
        })
    return {
        'kaynak': str(kaynak), 'hedef': str(hedef),
        'fizik_deneyi': 'YALNIZCA_KUTLE_DUYARLILIGI_ORTAK_L1_KATSAYILARI',
        'enerji_modeli': 'Model A / TOPLAMSAL / Serbest akış, trafik yok',
        'sabit_karsilastirma_yolu': 'L1 referansın ekonomik yolu',
        'sonuclar': sonuc,
        'uyari': ('Bu Togg/Tesla üretici enerji kalibrasyonu DEĞİL. Bilinmeyen CdA, '
                  'Crr, tahrik/rejen verimleri L1 varsayımıdır. Kapasite sadece yer tutucu; '
                  'SoC ve şarj optimizasyonu bu raporda YOK. WLTP ile kalibre edilmedi.'),
    }
