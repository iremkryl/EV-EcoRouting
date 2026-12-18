"""P2.3 hipotetik kullanılabilir kapasite + SoC senaryoları.

Togg/Tesla için *gerçek kullanılabilir kapasite* veya marka enerji modeli iddiası yok.
Katalogdan yalnızca kütle seçilir. Diğer fizik parametreleri L1 senaryosu.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
from statistics import median

from evroute.arac_profilleri import profil_getir, soc_icin_kapasite
from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.p2_2_kutle_senaryolari import kutle_senaryosu
from evroute.p2_2_kutle_karsilastirma import tekrar_enerji_grafi
from evroute.rota_motoru import RotaMotoru
from evroute.soc_simulasyon import yol_soc_kontrolu


# Sadece deney hipotezleri; bu sayıların hiçbirisi üretici onaylı değildir.
KAPASITE_SENARYOLARI = {
    'referans': ((50., 'L1 deney varsayımı'), (60., 'SENARYO: L1 kapasitesi')),
    'togg': ((70., 'SENARYO: Togg kullanılabilir kapasite'),
             (80., 'SENARYO: Togg kullanılabilir kapasite')),
    'tesla': ((55., 'SENARYO: Tesla kullanılabilir kapasite'),
              (65., 'SENARYO: Tesla kullanılabilir kapasite')),
}

KATALOG_ESLESME = {
    'referans': 'referans',
    'togg': 'togg_t10x_v2_2025',
    'tesla': 'tesla_modely_rwd_2026',
}


def kapasite_kayitlari():
    """Brüt-kullanılabilir farkı doğrulayarak (kod, kWh, veri etiketi) kayıtları."""
    kayitlar = []
    for kod, degerler in KAPASITE_SENARYOLARI.items():
        profil = profil_getir(KATALOG_ESLESME[kod])
        for kwh, etiket in degerler:
            soc_icin_kapasite(profil, acik_kullanilabilir_kwh=kwh)
            kayitlar.append((kod, float(kwh), etiket))
    return tuple(kayitlar)


def _yol_kimligi(yol):
    if yol is None:
        return None
    return hashlib.sha256('|'.join(map(str, yol)).encode()).hexdigest()[:16]


def _sayi(x):
    if x is None:
        return None
    y = float(x)
    if not math.isfinite(y):
        raise ValueError('Sonlu sayı gerekli')
    return y


def soc_kapasite_taramasi(G, odler, soclar=(21.2, 25., 50., 100.), rezerv=20.):
    """Aynı O-D, üç kütle ve açıkça hipotetik kapasite için şarjsız SoC taraması.

    P2.1 sonucu her adayda yeniden hesaplanır. Kütle değiştiğinde enerji grafı
    yeniden üretilir, eski graf değişmez. Araç kütlesi dışında katsayılar ortaktır.
    """
    if not odler:
        raise ValueError('OD örneklemi boş')
    if not (math.isfinite(rezerv) and 0 <= rezerv < 100):
        raise ValueError('Rezerv geçersiz')
    if not soclar or any(not math.isfinite(x) or not rezerv <= x <= 100 for x in soclar):
        raise ValueError('SoC seviyeleri geçersiz')
    if len(set(soclar)) != len(soclar):
        raise ValueError('SoC tekrarı')
    if len({(str(s), str(t)) for _,s,t in odler}) != len(odler):
        raise ValueError('Tekrarlanan OD')
    satirlar = []
    for arac_kodu in KAPASITE_SENARYOLARI:
        arac = kutle_senaryosu(KATALOG_ESLESME[arac_kodu]).arac
        graf = tekrar_enerji_grafi(G, arac)
        motor = RotaMotoru(graf, arac=arac)
        eko_yollar = {}
        for ad,s,t in odler:
            r = motor.en_ekonomik(s,t)
            if r is None:
                raise ValueError(f'{ad}: ekonomik yol bulunamadı')
            eko_yollar[str(s),str(t)] = tuple(r.yol)
        for kod, kapasite, etiket in (x for x in kapasite_kayitlari() if x[0]==arac_kodu):
            for ad,s,t in odler:
                eko_yol = eko_yollar[str(s),str(t)]
                for baslangic in soclar:
                    eko_soc = yol_soc_kontrolu(graf, eko_yol,
                        kullanilabilir_kapasite_kwh=kapasite,
                        baslangic_soc_yuzde=float(baslangic), rezerv_soc_yuzde=rezerv)
                    opt = soc_en_iyi_rota(graf,s,t,baslangic_soc_yuzde=float(baslangic),
                        rezerv_soc_yuzde=rezerv,kapasite_kwh=kapasite,kutle_kg=arac.kutle_kg)
                    uygun = opt['durum'] == 'UYGUN'
                    satirlar.append(dict(arac=kod, arac_kutle_kg=arac.kutle_kg,
                        kapasite_kwh=kapasite, kapasite_kaynagi=etiket,
                        od=ad,kaynak=str(s),hedef=str(t),baslangic_soc=baslangic,rezerv=rezerv,
                        temel_eko_uygun=eko_soc.tamamlandi,
                        soc_opt_durum=opt['durum'],
                        soc_opt_yol_kimligi=_yol_kimligi(opt.get('yol')),
                        temel_eko_ile_ayni=(tuple(opt['yol'])==eko_yol) if uygun else None,
                        varis_soc=_sayi(opt.get('varis_soc_yuzde')),
                        minimum_soc=_sayi(opt.get('en_dusuk_soc_yuzde')),
                        kayip_rejen_wh=_sayi(opt.get('depolanamayan_rejen_wh')),
                        model_net_wh=_sayi(opt.get('model_net_enerji_wh')),
                        ziyaret_edilen=opt.get('ziyaret_edilen'),
                        notlar='Üretici kalibrasyonu değil; L1 ortak fizik, hipotetik batarya kapasitesi'))
    return satirlar


def ozetle(rows):
    if not rows:
        raise ValueError('Boş tarama')
    gruplar = {}
    for r in rows:
        key=(r['arac'],r['kapasite_kwh'],r['baslangic_soc'])
        gruplar.setdefault(key,[]).append(r)
    return {'n_kayit':len(rows),'n_kombinasyon':len(gruplar),
            'gruplar':[{'arac':k[0],'kapasite_kwh':k[1],'baslangic_soc':k[2],
                       'n_od':len(group),
                       'soc_opt_uygun':sum(r['soc_opt_durum']=='UYGUN' for r in group),
                       'temel_eko_uygun':sum(r['temel_eko_uygun'] for r in group),
                       'soc_opt_eko_farkli':sum(r['temel_eko_ile_ayni'] is False for r in group),
                       'medyan_varis_soc':median([r['varis_soc'] for r in group if r['varis_soc'] is not None])
                                     if any(r['varis_soc'] is not None for r in group) else None}
                       for k,group in sorted(gruplar.items())],
            'uyari':'Togg/Tesla gerçek kullanılabilir kapasitesi varsayılmadı: sayılar SENARYO. '
                    'Tek cihaz/şarjsız/Model A, düğüm sonu SoC; gerçek ölçüm veya üretici modeli değil.'}
