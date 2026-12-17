"""Pilot v0.2 için saf veri sunumu yardımcıları (enerji hesabını DEĞİŞTİRMEZ).

Bu modülde Streamlit veya Folium zorunluluğu yoktur; birim testleri bunlardan
bağımsız çalışır. Tüm hesaplar, model tahminlerinin görsel sunumuna yöneliktir.
"""
from __future__ import annotations

import math
from evroute.pilot_servis import ADLAR

ROTA_SIRASI = ('hizli', 'kisa', 'eko')
ROTA_RENKLERI = {
    'hizli': '#D53D4B',
    'kisa': '#64748B',
    'eko': '#16803C',
    'denge': '#7C3AED',
}


def rota_sirasi(sonuc: dict) -> tuple[str,...]:
    # Üç rotalı eski sonuçlarla uyumlu; doğrulanan dengeli varsa dört rota.
    return ROTA_SIRASI + (('denge',) if 'denge' in sonuc['rotalar'] else ())


def karsilastirma_satirlari(sonuc: dict) -> list[dict]:
    """v0 ile birebir uyumlu fiziksel büyüklükleri CSV'de açık birimlerle verir."""
    satirlar = []
    for ad in rota_sirasi(sonuc):
        r = sonuc['rotalar'][ad]
        km = float(r['mesafe_m']) / 1000.
        if not km > 0:
            raise ValueError('Mesafe pozitif olmalı')
        satirlar.append({
            'Rota': ADLAR[ad],
            'Mesafe (km)': round(km, 3),
            'Süre (dk)': round(float(r['sure_s'])/60., 2),
            'Net enerji (Wh)': round(float(r['enerji_wh']), 2),
            'Net enerji (kWh)': round(float(r['enerji_wh'])/1000., 4),
            'Wh/km': round(float(r['enerji_wh'])/km, 2),
            'Çıkış (m)': round(float(r['cikis_m']), 1),
            'İniş (m)': round(float(r['inis_m']), 1),
            'Maks. |eğim| (%)': round(float(r['max_mutlak_egim_yuzde']), 1),
            'Negatif enerji kenarı': int(r['n_negatif_enerjili_kenar']),
        })
    return satirlar


def karsilastirma_ozeti(sonuc: dict) -> dict:
    """Karşılaştırma metrikleri: tasarruf yalnızca aynı graf/model içinde."""
    hizli = sonuc['rotalar']['hizli']
    eko = sonuc['rotalar']['eko']
    ek_sure_dk = (float(eko['sure_s'])-float(hizli['sure_s'])) / 60.
    ek_mesafe_m = float(eko['mesafe_m'])-float(hizli['mesafe_m'])
    return {
        'tasarruf_wh': float(sonuc['tasarruf']['tasarruf_wh']),
        'tasarruf_yuzde': sonuc['tasarruf']['tasarruf_yuzde'],
        'ek_sure_dk': ek_sure_dk,
        'ek_mesafe_m': ek_mesafe_m,
        'ayni_yol': list(hizli['yol']) == list(eko['yol']),
    }


def profil_satirlari(sonuc: dict, tur: str) -> list[dict]:
    """Altair için uzun format; düğüm noktalarında mesafe, yükseklik/enerji.

    Karmaşık kenar içi DEM profili değildir. Her rota kendi mesafe ekseniyle
    çizilir; düğüm örnekleri eşit aralıklı olmak zorunda değildir.
    """
    alan = {'yukseklik': 'yukseklik_m', 'enerji': 'kumulatif_wh'}
    if tur not in alan:
        raise ValueError(f'Bilinmeyen profil türü: {tur}')
    satirlar = []
    for ad in rota_sirasi(sonuc):
        r = sonuc['rotalar'][ad]
        mesafeler = r['mesafe_km']
        degerler = r[alan[tur]]
        if len(mesafeler) != len(degerler):
            raise ValueError(f'{ad}: profil boyutları uyuşmuyor')
        for x, y in zip(mesafeler, degerler):
            if not math.isfinite(float(x)) or not math.isfinite(float(y)):
                raise ValueError('Profilde sayısal olmayan değer')
            satirlar.append({'Rota': ADLAR[ad], 'Mesafe (km)': float(x),
                             'Değer': float(y)})
    return satirlar


def kenar_ortusmesi(yol_a, yol_b) -> float:
    """Yönlü (u,v) kenarlarının Jaccard oranı. Aynı düğüm dizisi şart değildir."""
    a = set(zip(yol_a[:-1], yol_a[1:]))
    b = set(zip(yol_b[:-1], yol_b[1:]))
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def dem_satirlari(sonuclar: dict[int,dict], secili_sigma: int) -> list[dict]:
    """DEM topluluğu tablo verisi; güven aralığı olduğunu iddia ETMEZ."""
    if secili_sigma not in sonuclar:
        raise ValueError('Seçili sigma DEM sonuçlarında yok')
    karsilastirma_yolu = sonuclar[secili_sigma]['rotalar']['eko']['yol']
    satirlar = []
    for sigma, sonuc in sorted(sonuclar.items()):
        eco = sonuc['rotalar']['eko']
        hizli = sonuc['rotalar']['hizli']
        satirlar.append({
            'DEM': 'Ham' if int(sigma) == 0 else f'σ{int(sigma)} m',
            'En hızlı enerji (Wh)': round(float(hizli['enerji_wh']),2),
            'En ekonomik enerji (Wh)': round(float(eco['enerji_wh']),2),
            'Model içi fark (Wh)': round(float(sonuc['tasarruf']['tasarruf_wh']),2),
            'Eko mesafe (km)': round(float(eco['mesafe_m'])/1000.,3),
            'Seçili DEM eko rotasına örtüşme (%)': round(100*kenar_ortusmesi(karsilastirma_yolu,eco['yol']),1),
        })
    return satirlar


def dem_aralik_ozeti(sonuclar: dict[int,dict]) -> dict:
    if not sonuclar:
        raise ValueError('Boş DEM sonuç kümesi')
    fark = [float(x['tasarruf']['tasarruf_wh']) for x in sonuclar.values()]
    return {
        'min_wh': min(fark), 'max_wh': max(fark),
        'tumunde_pozitif': all(x > 0 for x in fark),
        'tumunde_ayni': all(x == 0 for x in fark),
    }

def od_etiketleri(senaryo: str, baslangic_koordinat=None, hedef_koordinat=None) -> tuple[str,str]:
    """İsimsiz örnek düğümler için uydurma adres kullanmadan anlaşılır etiket."""
    if baslangic_koordinat is not None or hedef_koordinat is not None:
        if baslangic_koordinat is None or hedef_koordinat is None:
            raise ValueError('Başlangıç ve hedef koordinatları birlikte girilmeli')
        def yazi(x):
            if len(x) != 2 or not all(math.isfinite(float(y)) for y in x):
                raise ValueError('Koordinatlar iki sonlu sayı olmalı')
            return f'Koordinat ({float(x[0]):.5f}, {float(x[1]):.5f})'
        return yazi(baslangic_koordinat), yazi(hedef_koordinat)
    parcalar = [x.strip() for x in senaryo.split('→')]
    if len(parcalar) == 2 and all(parcalar):
        return f'{parcalar[0]} örnek noktası', f'{parcalar[1]} örnek noktası'
    return 'Başlangıç örnek noktası', 'Hedef örnek noktası'


def odak_rota_kodu(oncelik: str) -> str:
    """Üç rota açıkken sağ panel varsayılan olarak ekonomik rotayı anlatır."""
    if oncelik in ('Üç rota', 'Tüm rotalar'):
        return 'eko'
    for kod, ad in ADLAR.items():
        if ad == oncelik:
            return kod
    raise ValueError(f'Bilinmeyen rota odağı: {oncelik}')


def secili_rota_ozeti(sonuc: dict, kod: str) -> dict:
    if kod not in rota_sirasi(sonuc):
        raise ValueError(f'Bilinmeyen rota: {kod}')
    r = sonuc['rotalar'][kod]
    km = float(r['mesafe_m'])/1000.
    if km <= 0:
        raise ValueError('Rota mesafesi pozitif olmalı')
    return {
        'mesafe_km': km,
        'sure_dk': float(r['sure_s'])/60.,
        'enerji_wh': float(r['enerji_wh']),
        'wh_km': float(r['enerji_wh'])/km,
        'max_egim_yuzde': float(r['max_mutlak_egim_yuzde']),
        'negatif_kenar': int(r['n_negatif_enerjili_kenar']),
        'ziyaret_edilen': int(r.get('ziyaret_edilen',0)),
    }


def rota_dugum_satirlari(G, rota: dict) -> list[dict]:
    """Düğüm sırasındaki profil ölçümleri. Ham geometri ara noktalarını içermez."""
    yol = rota['yol']
    mesafe = rota['mesafe_km']
    enerji = rota['kumulatif_wh']
    if not yol or len(yol) != len(mesafe) or len(yol) != len(enerji):
        raise ValueError('Rota yolu ve profil örnekleri uyuşmuyor')
    satirlar = []
    for i, n in enumerate(yol):
        d = G.nodes[n]
        satirlar.append({'Sıra':i, 'Düğüm':str(n),
                         'Enlem':float(d['enlem']), 'Boylam':float(d['boylam']),
                         'Yükseklik (m)':float(d['yukseklik_m']),
                         'Mesafe (km)':float(mesafe[i]),
                         'Kümülatif net enerji (Wh)':float(enerji[i])})
    return satirlar


def harita_ciz(G, r, s, t, hangi: str):
    """Üç rota aynı anda görünür; odak rota güçlü, diğerleri soluk çizilir.

    Folium LayerControl kullanıcıya her katmanı ayrı gizleme/geri açma olanağı verir.
    """
    import folium
    bas = [float(G.nodes[s]['enlem']), float(G.nodes[s]['boylam'])]
    son = [float(G.nodes[t]['enlem']), float(G.nodes[t]['boylam'])]
    m = folium.Map(location=bas, zoom_start=12, tiles='OpenStreetMap', control_scale=True)
    odak = None if hangi in ('Üç rota', 'Tüm rotalar') else odak_rota_kodu(hangi)
    sira = ['kisa','hizli','eko']
    if 'denge' in r['rotalar']:
        sira.append('denge')
    if odak is not None:
        sira.remove(odak)
        sira.append(odak)  # odak rotayı en son çiz, üstte görünsün
    butun = []
    for ad in sira:
        info = r['rotalar'][ad]
        grup = folium.FeatureGroup(name=ADLAR[ad], show=True, overlay=True)
        noktalar = info['geometri']
        butun.extend(noktalar)
        kalinlik = 9 if ad == odak else (6 if odak is None else 3)
        opaklik = 1.0 if ad == odak else (0.9 if odak is None else 0.27)
        folium.PolyLine(
            noktalar,
            color=ROTA_RENKLERI[ad],
            weight=kalinlik,
            opacity=opaklik,
            dash_array='10,7' if ad == 'kisa' else ('5,5' if ad == 'denge' else None),
            tooltip=(f"{ADLAR[ad]} | {info['mesafe_m']/1000.:.2f} km | "
                     f"{info['sure_s']/60.:.1f} dk | {info['enerji_wh']:.1f} Wh"),
        ).add_to(grup)
        grup.add_to(m)
    folium.Marker(bas, tooltip='Başlangıç', icon=folium.Icon(color='blue',icon='play')).add_to(m)
    folium.Marker(son, tooltip='Hedef', icon=folium.Icon(color='purple',icon='flag')).add_to(m)
    if butun:
        m.fit_bounds([[min(p[0] for p in butun), min(p[1] for p in butun)],
                      [max(p[0] for p in butun), max(p[1] for p in butun)]])
    folium.LayerControl(collapsed=False).add_to(m)
    return m


def sade_nokta_adi(etiket: str) -> str:
    """Adres uydurmadan, örnek senaryo adlarını ekranda kısa göster."""
    return (str(etiket).replace(' örnek noktası', ' noktası')
            .replace(' geçiş noktası', ' noktası'))
