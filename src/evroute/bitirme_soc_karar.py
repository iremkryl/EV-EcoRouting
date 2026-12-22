"""Bitirme pilotu için tek bakışta SoC-yolculuk kararı.

SoC-optimum ve en hızlı SoC-uygun sonuçları değiştirmez; yalnız özetler.
Şarj istasyonu adayını gerçek/erişilebilir istasyon diye etiketlemez.
"""
from __future__ import annotations

import math


def _sayi(val, hassas=2):
    if val is None:
        return '—'
    v=float(val)
    return f'{v:.{hassas}f}' if math.isfinite(v) else '—'


def karar_ozeti(ana: dict, hizli_rapor: dict | None = None,
                sarj_plani: dict | None = None, *, marj_esigi_wh: float = 50.):
    """Temel yolculuk seçenekleri; asla eksik/limitli aramayı uygun saymaz.

    `ana`: senaryo_grafi_od sonucu; `hizli_rapor`: P2.9 A* karşılaştırması;
    `sarj_plani`: tek duraklı aday listesi (operatör doğrulaması değildir).
    """
    if ana.get('durum') != 'TAMAMLANDI':
        raise ValueError('Özet için tamamlanmış senaryo gerekli')
    if not math.isfinite(marj_esigi_wh) or marj_esigi_wh < 0:
        raise ValueError('Marj eşiği geçersiz')
    opt=ana['soc_opt']
    opt_uygun=opt['durum']=='UYGUN'
    fast=None
    stres=[]
    if hizli_rapor is not None:
        stres=list(hizli_rapor.get('sonuclar',()))
        fast=next((q for q in stres if abs(float(q['sapma_yuzde']))<1e-7),None)
    hizli_durum=fast['hizli_durum'] if fast is not None else 'HESAPLANMADI'
    if hizli_durum=='UYGUN' and not opt_uygun:
        raise ValueError('Hızlı SoC-uygun rota varken enerji-optimum rota uygun değil')
    plan=(sarj_plani or {}).get('secim')

    satirlar=[
        {'Seçenek':'Enerjisi en düşük SoC-uygun',
         'Durum':'Uygun' if opt_uygun else 'Uygun yol bulunamadı',
         'Süre (dk)':_sayi(opt.get('sure_dk') if opt_uygun else None),
         'Varış SoC (%)':_sayi(opt.get('varis_soc_yuzde') if opt_uygun else None,3)},
        {'Seçenek':'En hızlı SoC-uygun (A*)',
         'Durum':('Uygun' if hizli_durum=='UYGUN' else
                  'Arama sınırı' if hizli_durum=='LIMIT_ASILDI' else
                  'Hesaplanmadı' if hizli_durum=='HESAPLANMADI' else 'Uygun yol bulunamadı'),
         'Süre (dk)':_sayi(fast.get('hizli_dk') if fast and hizli_durum=='UYGUN' else None),
         'Varış SoC (%)':_sayi(fast.get('hizli_varis_soc') if fast and hizli_durum=='UYGUN' else None,3)},
        {'Seçenek':'Tek duraklı şarj (aday)',
         'Durum':'Doğrulanmamış aday' if plan is not None else 'Aday bulunamadı',
         'Süre (dk)':_sayi(plan.get('toplam_dakika') if plan else None),
         'Varış SoC (%)':_sayi(plan.get('hedefe_varis_soc') if plan else None,3)}
    ]
    uyarilar=[]
    if opt_uygun and opt.get('rezerv_marji_wh') is not None:
        marj=float(opt['rezerv_marji_wh'])
        if marj < marj_esigi_wh:
            uyarilar.append(f'Ekonomik SoC rotası rezerv sınırına yakın: {_sayi(marj)} Wh model marjı.')
    if fast and hizli_durum=='UYGUN' and fast.get('hizli_marj_wh') is not None:
        marj=float(fast['hizli_marj_wh'])
        if marj < marj_esigi_wh:
            uyarilar.append(f'En hızlı SoC rotası rezerv sınırına yakın: {_sayi(marj)} Wh model marjı.')
    for q in stres:
        if abs(float(q['sapma_yuzde'])-20.)<1e-7:
            if q.get('enerji_durum')!='UYGUN' and opt_uygun:
                uyarilar.append('Ekonomik SoC rotası, +%20 varsayımsal enerji sapmasında uygun bulunmadı.')
            if q.get('hizli_durum')!='UYGUN' and hizli_durum=='UYGUN':
                uyarilar.append('En hızlı SoC rotası, +%20 varsayımsal enerji sapmasında uygun bulunmadı.')
            break
    if hizli_durum=='LIMIT_ASILDI':
        uyarilar.append('A* arama sınırı aşıldı; bu koşulda en hızlı rota hakkında optimumluk iddiası yok.')
    if plan:
        uyarilar.append('Şarj adayı gerçek erişim, soket, güç veya müsaitlik teyidi değildir.')
    if hizli_durum=='UYGUN' and opt_uygun:
        mesaj=('Şarjsız ulaşım modelde mümkün: bataryayı daha fazla koruyan yol ile '
               'en hızlı uygun yol karşılaştırıldı. Şarj zorunlu gösterilmiyor.')
        durum='UYGUN'
    elif opt_uygun:
        mesaj=('Şarjsız enerji-optimum rota bulundu. En hızlı uygun rota hesabı '
               'tamamlanmadı veya doğrulanamadı; hız optimumluğu iddia edilmiyor.')
        durum='UYGUN'
    elif plan:
        mesaj=('Şarjsız uygun yol bulunamadı; yalnız doğrulanmamış tek duraklı '
               'şarj adayı mevcut. İstasyon erişimini kontrol etmeden yolculuk önerisi değildir.')
        durum='SARJ_ADAYI'
    else:
        mesaj=('Bu senaryoda mevcut model ve adaylarla SoC-uygun rota bulunamadı. '
               'Bu, gerçek ulaşımın imkânsız olduğunu kanıtlamaz.')
        durum='BELIRSIZ'
    return {'durum':durum,'mesaj':mesaj,'satirlar':satirlar,'uyari':' '.join(uyarilar)}
