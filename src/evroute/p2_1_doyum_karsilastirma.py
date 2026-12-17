"""P2.1.2: Aynı OD'de iki farklı başlangıç SoC'sinin seçtiği yolları çapraz sınar.

Bu yalnızca tanı/araştırma katmanıdır. Enerji modelini ve SoC aramasını değiştirmez.
"""
from __future__ import annotations

import hashlib
import json
import math

from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.soc_simulasyon import yol_soc_kontrolu


def _yol_kimligi(yol) -> str:
    s = json.dumps([str(n) for n in yol], ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(s.encode('utf-8')).hexdigest()[:16]


def _yol_ozetle(G, yol, soc, rezerv, kapasite):
    kontrol = yol_soc_kontrolu(
        G, yol, kullanilabilir_kapasite_kwh=kapasite,
        baslangic_soc_yuzde=soc, rezerv_soc_yuzde=rezerv)
    toplam_net_wh = sum(float(G[u][v]['batarya_j']) / 3600.0
                        for u, v in zip(yol[:-1], yol[1:]))
    batarya_farki = ((soc - kontrol.varis_soc_yuzde) * kapasite * 10.0
                    if kontrol.varis_soc_yuzde is not None else None)
    if kontrol.tamamlandi:
        if not math.isclose(batarya_farki, toplam_net_wh + kontrol.toplam_depolanan_rejen_kaybi_wh,
                            rel_tol=1e-8, abs_tol=1e-5):
            raise AssertionError('Batarya farkı ≠ net model enerji + depolanamayan rejenerasyon')
    return {
        'durum': kontrol.durum,
        'varis_soc_yuzde': kontrol.varis_soc_yuzde,
        'minimum_soc_yuzde': kontrol.en_dusuk_soc_yuzde,
        'model_net_enerji_wh': toplam_net_wh,
        'batarya_farki_wh': batarya_farki,
        'depolanamayan_rejen_wh': kontrol.toplam_depolanan_rejen_kaybi_wh,
        'ihlal_kenari': ([str(x) for x in kontrol.ihlal_kenari]
                          if kontrol.ihlal_kenari is not None else None),
    }


def soc_yollari_capraz_karsilastir(G, kaynak, hedef, *,
                                  dusuk_soc=25.0, yuksek_soc=100.0,
                                  rezerv=20.0, kapasite=50.0):
    """İki optimum yolu her iki başlangıç SoC'sinde simüle eder.

    Yüksek SoC'deki yolun farklı olmasını doğrudan doyuma bağlamaz;
    alternatif yolun kaybını ölçerek yorumlar. Yalnızca iki SoC'de de
    uygulanabilir yol bulunduğu durumlar için tasarlanmıştır.
    """
    vals = [dusuk_soc, yuksek_soc, rezerv, kapasite]
    if (not all(isinstance(x, (int, float)) and math.isfinite(x) for x in vals)
            or not 0 <= rezerv <= dusuk_soc < yuksek_soc <= 100 or kapasite <= 0):
        raise ValueError('0 <= rezerv <= düşük SoC < yüksek SoC <= 100 ve kapasite > 0 olmalı')
    sonuc_alt = soc_en_iyi_rota(G, kaynak, hedef, baslangic_soc_yuzde=dusuk_soc,
                               rezerv_soc_yuzde=rezerv, kapasite_kwh=kapasite)
    sonuc_ust = soc_en_iyi_rota(G, kaynak, hedef, baslangic_soc_yuzde=yuksek_soc,
                               rezerv_soc_yuzde=rezerv, kapasite_kwh=kapasite)
    if sonuc_alt['durum'] != 'UYGUN' or sonuc_ust['durum'] != 'UYGUN':
        raise ValueError('Çapraz karşılaştırma için iki SoC düzeyinde de uygun yol bulunmalı')
    yollar = {'dusuk_soc_opt': tuple(sonuc_alt['yol']),
             'yuksek_soc_opt': tuple(sonuc_ust['yol'])}
    capraz = {
        secim: {'yol_kimligi': _yol_kimligi(yol), 'dugum_sayisi': len(yol),
                'düşükte': _yol_ozetle(G, yol, dusuk_soc, rezerv, kapasite),
                'yüksekte': _yol_ozetle(G, yol, yuksek_soc, rezerv, kapasite)}
        for secim, yol in yollar.items()
    }
    a = capraz['dusuk_soc_opt']
    b = capraz['yuksek_soc_opt']
    if a['yüksekte']['durum'] != 'UYGUN':
        raise AssertionError('Düşük SoC ile uygun yol yüksek SoC ile uygunsuz olamaz')
    if b['yüksekte']['varis_soc_yuzde'] < a['yüksekte']['varis_soc_yuzde'] - 1e-7:
        raise AssertionError('Yüksek SoC optimumu düşük SoC yolundan daha kötü varış verdi')
    if b['düşükte']['durum'] == 'UYGUN':
        if a['düşükte']['varis_soc_yuzde'] < b['düşükte']['varis_soc_yuzde'] - 1e-7:
            raise AssertionError('Düşük SoC optimumu yüksek SoC yolundan daha kötü varış verdi')
    farkli = yollar['dusuk_soc_opt'] != yollar['yuksek_soc_opt']
    if not farkli:
        yorum = 'YOL_AYNI'
    else:
        a100 = a['yüksekte']
        b100 = b['yüksekte']
        # Eski yolun model net enerjisi düşük, ama doygun bataryada tükettiği
        # gerçek batarya enerjisi yeni yoldan yüksekse değişim doyumla açıklanır.
        doyum_acikliyor = (
            a100['model_net_enerji_wh'] < b100['model_net_enerji_wh'] - 1e-5
            and a100['batarya_farki_wh'] > b100['batarya_farki_wh'] + 1e-5
            and a100['depolanamayan_rejen_wh'] > 1e-5
        )
        yorum = 'DOYUM_ETKISIYLE_ACIKLANABILIR' if doyum_acikliyor else 'FARK_VAR_NEDEN_BELIRSIZ'
    return {
        'durum': 'TAMAMLANDI',
        'kaynak': str(kaynak), 'hedef': str(hedef),
        'dusuk_soc_yuzde': float(dusuk_soc), 'yuksek_soc_yuzde': float(yuksek_soc),
        'rezerv_soc_yuzde': float(rezerv), 'kapasite_kwh': float(kapasite),
        'yol_degisti': farkli, 'yorum': yorum,
        'capraz': capraz,
        'sinir': 'Model A, L1 referans; düğüm sonu SoC; kenar içi fizik ve gerçek araç doğrulaması yok.',
    }
