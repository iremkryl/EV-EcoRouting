"""Streamlit v0.4 Pareto sunumu: yalnızca tam, doğrulanmış kümeden dengeli rota.

Model A ve TOPLAMSAL maliyet kullanılır; SoC/şarj/trafik hesabı yapılmaz.
Kapasite ve süre sınırında eksik sonuç uygulamaya eklenmez.
"""
from __future__ import annotations

import math

from evroute.p1_gercek import analize_et
from evroute.pilot_servis import geometri_yolu, yol_profilleri
from evroute.rota_motoru import rota_ozeti


def dengeli_rota_hesapla(G, kaynak, hedef, indeks=None, *,
                        en_fazla_etiket=25_000, zaman_siniri_s=30.0):
    """Pareto tam doğrulamasından sonra dördüncü rota sunum verisini üretir.

    Dönüşte 'durum' DOGRULANDI değilse 'rota' anahtarı bulunmaz.
    """
    sonuc, yollar = analize_et(
        G, {'kaynak': kaynak, 'hedef': hedef},
        max_etiket=en_fazla_etiket, zaman_siniri_s=zaman_siniri_s)
    if sonuc['durum'] != 'DOGRULANDI':
        return {'durum': sonuc['durum'], 'hata': sonuc.get('hata', ''),
                'pareto_adet': None, 'pareto_saniye': sonuc.get('pareto_saniye')}
    if not yollar or not sonuc.get('dengeli_yol'):
        raise AssertionError('Başarılı Pareto sorgusu boş rota döndürdü')
    yol = tuple(sonuc['dengeli_yol'])
    veri = rota_ozeti(G, yol)
    prof = yol_profilleri(G, yol)
    enerji_wh = veri['batarya_j']/3600.0
    if not (math.isclose(enerji_wh, sonuc['dengeli_enerji_wh'], rel_tol=1e-9, abs_tol=1e-6)
            and math.isclose(veri['sure_s']/60, sonuc['dengeli_sure_dk'], rel_tol=1e-9, abs_tol=1e-7)):
        raise AssertionError('Dengeli rota doğrulanan Pareto maliyetleriyle uyuşmuyor')
    rota = {**veri, **prof, 'yol': yol,
            'geometri': geometri_yolu(G, yol, indeks),
            'enerji_wh': enerji_wh, 'enerji_kwh': enerji_wh/1000.0,
            'ziyaret_edilen': int(sonuc.get('genisleyen_etiket', 0))}
    noktalar = [{
        'Süre (dk)': float(r.sure_s)/60.0,
        'Enerji (Wh)': float(r.enerji_j)/3600.0,
        'Tür': 'Dengeli rota' if tuple(r.yol) == yol else 'Diğer Pareto rotası',
    } for r in yollar]
    return {'durum': 'DOGRULANDI', 'rota': rota,
            'pareto_adet': len(yollar), 'pareto_saniye': sonuc['pareto_saniye'],
            'uretilen_etiket': sonuc.get('uretilen_etiket'),
            'dengeli_ek_sure_dk': sonuc['dengeli_ek_sure_dk'],
            'dengeli_tasarruf_wh': sonuc['dengeli_tasarruf_wh'],
            'noktalar': noktalar,
            'tek_secenek': len(yollar) == 1}
