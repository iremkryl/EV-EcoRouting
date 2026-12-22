"""Üsküdar/Kadıköy/Beşiktaş/Kartal veri ve örnek rota kabul kontrolü.

Kullanım: python -u scripts/pilot_dort_ilce_dogrulama.py
İlçe seçimi: --ilce besiktas   (birden fazla --ilce verilebilir)
Hiçbir veri indirmez, kayıp yüksekliği veya istasyonu uydurmaz.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from evroute.pilot_kapsam_denetimi import ILCELER, SIGMALAR, veri_durumu, graf_ozeti, topoloji_ayni


def ilce_denetimi(root: Path, ilce: str, n_od: int = 2) -> dict:
    d = veri_durumu(root, ilce)
    if not d['dosya_hazir']:
        return {**d, 'durum': 'VERI_EKSIK', 'rotalar': []}
    from evroute.pilot_servis import graf_ac, ana_bilesen_dugumleri, ornek_odler, rota_hesapla
    from evroute.p2_1_soc_rota import soc_en_iyi_rota
    try:
        graflar = {}
        for sigma in SIGMALAR:
            graflar[sigma] = graf_ac(root/'data'/'processed'/f'{ilce}_enerji_dem{sigma}.pkl')
        G = graflar[30]
        kalite = graf_ozeti(G)
        if kalite['eksik_veya_gecersiz_kenar']:
            raise ValueError('Kenar fizik verileri eksik/geçersiz')
        topoloji = all(topoloji_ayni(graflar[0], graflar[s]) for s in (30,45))
        if not topoloji:
            raise ValueError('DEM varyantlarında düğüm/kenar topolojisi farklı')
        scc = ana_bilesen_dugumleri(G)
        odler = ornek_odler(G, scc, n=n_od)
        if not odler:
            raise ValueError('Uygun örnek OD yok')
        rotalar = []
        for ad, kaynak, hedef in odler:
            result = rota_hesapla(G, kaynak, hedef)
            hiz = result['rotalar']['hizli']
            eko = result['rotalar']['eko']
            if eko['enerji_wh'] > hiz['enerji_wh'] + 1e-5:
                raise AssertionError('Enerji-optimum rota, hızlı rotadan daha yüksek enerji tüketiyor')
            if hiz['sure_s'] > eko['sure_s'] + 1e-5:
                raise AssertionError('Hızlı rota, ekonomik rotadan daha yavaş')
            soc = soc_en_iyi_rota(G, kaynak, hedef, baslangic_soc_yuzde=25,
                                 rezerv_soc_yuzde=20, kapasite_kwh=50)
            if soc['durum'] not in ('UYGUN','ROTA_YOK'):
                raise AssertionError('SoC sonucu beklenen durumlardan biri değil')
            rotalar.append({'etiket':ad, 'enerji_hizli_wh':round(hiz['enerji_wh'],3),
                            'enerji_eko_wh':round(eko['enerji_wh'],3),
                            'sure_hizli_dk':round(hiz['sure_s']/60,3),
                            'sure_eko_dk':round(eko['sure_s']/60,3),
                            'soc_yuzde25_rezerv20':soc['durum']})
        return {**d, 'durum': 'GRAF_VE_ROTA_DOGRULANDI', 'graf': kalite,
                'dem_topolojisi_ayni': topoloji, 'rotalar': rotalar,
                'uyari': ('%25 üzeri eğim kenarları var; DEM/köprü kalite incelemesi gerekir.'
                          if kalite['yuzde25_ustu_egim_kenari'] else None)}
    except Exception as exc:
        return {**d, 'durum': 'HATA', 'hata': f'{type(exc).__name__}: {exc}', 'rotalar': []}


def eksik_grafi_olustur(root: Path, ilce: str) -> str:
    """Yalnızca hiç üretilmemiş graf üçlüsünü, mevcut yükseklik grafıyla hazırlar.

    Mevcut .pkl dosyalarını ASLA üzerine yazmaz.
    """
    from evroute.pilot_kapsam_denetimi import SIGMALAR
    root = Path(root)
    output = [root/'data'/'processed'/f'{ilce}_enerji_dem{s}.pkl' for s in SIGMALAR]
    if all(p.is_file() for p in output):
        return 'ZATEN_HAZIR'
    if any(p.is_file() for p in output):
        return 'KISMI_VERI_VAR_ELLE_KONTROL_GEREKLI'
    if not (root/'data'/'processed'/f'{ilce}_yuksek.pkl').is_file():
        return 'YUKSEKLIK_GRAFI_EKSIK'
    if not (root/'data'/'raw'/f'{ilce}_yol_agi.graphml').is_file():
        return 'HAM_GRAF_EKSIK'
    script = root/'scripts'/'gercek_enerji_grafi_olustur.py'
    if not script.is_file():
        return 'VERI_OLUSTURMA_BETIGI_EKSIK'
    env = dict(os.environ)
    env['PYTHONPATH'] = str(root/'src') + os.pathsep + env.get('PYTHONPATH','')
    subprocess.run([sys.executable, str(script), '--ad', ilce, '--sigma', '0', '30', '45'],
                   cwd=root, env=env, check=True)
    return 'OLUSTURULDU'


def calistir(*, root: Path=ROOT, ilceler=ILCELER, n_od: int=2,
             rapor: Path|None=None, hazirla_eksik: bool=False):
    if not 1 <= n_od <= 6:
        raise ValueError('n_od 1–6 aralığında olmalı')
    sonuclar = []
    for ilce in ilceler:
        if hazirla_eksik:
            try:
                hazırlik = eksik_grafi_olustur(root, ilce)
            except subprocess.CalledProcessError as exc:
                hazırlik = f'OLUSTURMA_HATASI: çıkış kodu {exc.returncode}'
            print(f'{ilce}: veri hazırlığı: {hazırlik}',flush=True)
        print(f'Kontrol: {ilce} ...', flush=True)
        d = ilce_denetimi(root, ilce, n_od)
        sonuclar.append(d)
        print(f"  {d['durum']} | rota: {len(d['rotalar'])} | eksik: {len(d['eksik'])}", flush=True)
    tam = sum(x['durum'] == 'GRAF_VE_ROTA_DOGRULANDI' for x in sonuclar)
    ozet = {'model': 'L1, TOPLAMSAL + ayrı SoC kontrolü; gerçek tüketim doğrulaması değil',
            'tamamlanan_ilce': tam, 'beklenen_ilce': len(sonuclar),
            'durum': 'DORT_ILCE_HAZIR' if tam==len(sonuclar) else 'TAMAMLANMADI',
            'sonuclar': sonuclar}
    dest = Path(rapor) if rapor is not None else Path(root)/'reports'/'pilot_dort_ilce_denetimi.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(ozet,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Rapor: {dest}')
    print(f"Pilot kapsamı: {tam}/{len(sonuclar)} ilçe — {ozet['durum']}")
    return ozet


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--ilce',action='append',choices=ILCELER)
    ap.add_argument('--n-od',type=int,default=2)
    ap.add_argument('--rapor',type=Path)
    ap.add_argument('--hazirla-eksik',action='store_true',
                    help='Yalnızca hiç üretilmemiş 0/30/45 enerji grafını üretir; mevcut dosyaları değiştirmez')
    a=ap.parse_args()
    result=calistir(ilceler=tuple(a.ilce) if a.ilce else ILCELER,
                    n_od=a.n_od,rapor=a.rapor,hazirla_eksik=a.hazirla_eksik)
    return 0 if result['durum']=='DORT_ILCE_HAZIR' else 2


if __name__=='__main__':
    sys.exit(main())
