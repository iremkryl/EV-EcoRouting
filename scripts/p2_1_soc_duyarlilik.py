"""P2.1.1: L1 referans araçta farklı başlangıç SoC'leri için SoC-farkında rota taraması.

Çalıştırma:
 python -u scripts/p2_1_soc_duyarlilik.py --ad uskudar --sigma 30 \
     --soclar 20.5 21.0 21.1 21.2 25 100 --rezerv 20 --etiket tarama1

Taramada altı coğrafi örnek (aynı SCC) ve önceki enerji grafı kullanılır.
Tam bir şehir örneklemi, saha ölçümü veya şarj planlaması DEĞİLDİR.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from evroute.arac_profilleri import profil_getir, soc_icin_kapasite
from evroute.pilot_servis import graf_ac, ana_bilesen_dugumleri, ornek_odler, rota_hesapla
from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.soc_simulasyon import yol_soc_kontrolu
from evroute.rota_motoru import rota_ozeti


def soc_degerlerini_dogrula(soclar: list[float], rezerv: float) -> tuple[float, ...]:
    """Farklı SoC değerlerini artan sırayla tekilleştir; geçersizi sessizce silme."""
    if not isinstance(rezerv, (int, float)) or not math.isfinite(rezerv) or not 0 <= rezerv <= 100:
        raise ValueError('Rezerv 0–100 arasında sonlu sayı olmalı.')
    if not soclar:
        raise ValueError('En az bir SoC değeri gerekli.')
    for s in soclar:
        if not isinstance(s, (int, float)) or not math.isfinite(s) or not rezerv <= s <= 100:
            raise ValueError('Tüm başlangıç SoC değerleri rezerv–100 arasında olmalı.')
    return tuple(sorted(set(float(x) for x in soclar)))


def tara(G, odler, soclar, rezerv=20., kapasite=50.):
    """Saf çekirdek: başlangıç doluluğu değişince yol, uygunluk ve doyumu karşılaştır."""
    soclar = soc_degerlerini_dogrula(list(soclar), rezerv)
    if not math.isfinite(kapasite) or kapasite <= 0:
        raise ValueError('Kullanılabilir batarya kapasitesi pozitif ve sonlu olmalı.')
    satirlar = []
    anahtarlar = set()
    for ad, s, t in odler:
        if ad in anahtarlar:
            raise ValueError(f'Tekrarlanan güzergâh adı: {ad}')
        anahtarlar.add(ad)
        if s == t:
            raise ValueError('Kaynak ve hedef farklı olmalı.')
        temel = rota_hesapla(G, s, t)['rotalar']
        for soc in soclar:
            kontroller = {
                k: yol_soc_kontrolu(
                    G, v['yol'], kullanilabilir_kapasite_kwh=kapasite,
                    baslangic_soc_yuzde=soc, rezerv_soc_yuzde=rezerv)
                for k, v in temel.items()
            }
            opt = soc_en_iyi_rota(
                G, s, t, baslangic_soc_yuzde=soc,
                rezerv_soc_yuzde=rezerv, kapasite_kwh=kapasite)
            var = opt['durum'] == 'UYGUN'
            if any(k.durum == 'UYGUN' for k in kontroller.values()) and not var:
                raise AssertionError('Temel rota uygunken SOC_OPT rota bulamadı.')
            if var:
                for k, sonuc in kontroller.items():
                    if sonuc.durum == 'UYGUN' and opt['varis_soc_yuzde'] < sonuc.varis_soc_yuzde - 1e-6:
                        raise AssertionError(f'SOC_OPT {k} rotasından daha kötü varış SoC üretti.')
                ozet = rota_ozeti(G, opt['yol'])
                eko_ayni = tuple(opt['yol']) == tuple(temel['eko']['yol'])
                herhangi_ayni = any(tuple(opt['yol']) == tuple(r['yol']) for r in temel.values())
                model_enerji = opt['model_net_enerji_wh']
                gercek_batarya_farki_wh = (soc - opt['varis_soc_yuzde']) * kapasite * 10.
                kayip = opt['depolanamayan_rejen_wh']
                if not math.isclose(gercek_batarya_farki_wh, model_enerji + kayip,
                                    abs_tol=1e-5, rel_tol=1e-8):
                    raise AssertionError('Batarya SoC farkı ve model enerjisi/rejenerasyon kaybı uyuşmuyor.')
            else:
                ozet = None
                eko_ayni = None
                herhangi_ayni = None
                model_enerji = None
                gercek_batarya_farki_wh = None
                kayip = None
            row = {
                'ornek': ad,
                'kaynak': str(s),
                'hedef': str(t),
                'baslangic_soc_yuzde': soc,
                'rezerv_soc_yuzde': rezerv,
                'hizli_durum': kontroller['hizli'].durum,
                'kisa_durum': kontroller['kisa'].durum,
                'eko_durum': kontroller['eko'].durum,
                'soc_opt_durum': opt['durum'],
                'soc_opt_varis_yuzde': opt.get('varis_soc_yuzde'),
                'soc_opt_minimum_yuzde': opt.get('en_dusuk_soc_yuzde'),
                'soc_opt_model_net_wh': model_enerji,
                'soc_opt_batarya_farki_wh': gercek_batarya_farki_wh,
                'soc_opt_depolanamayan_rejen_wh': kayip,
                'soc_opt_eko_ile_ayni': eko_ayni,
                'soc_opt_tum_temel_rotalardan_farkli': None if not var else not herhangi_ayni,
                'soc_opt_mesafe_km': None if ozet is None else ozet['mesafe_m'] / 1000,
                'soc_opt_sure_dk': None if ozet is None else ozet['sure_s'] / 60,
                'soc_opt_ziyaret_edilen': opt.get('ziyaret_edilen'),
            }
            satirlar.append(row)
    return satirlar


def ozetle(satirlar):
    if not satirlar:
        raise ValueError('Boş tarama')
    soclar = sorted(set(r['baslangic_soc_yuzde'] for r in satirlar))
    odler = set(r['ornek'] for r in satirlar)
    durumlar = {}
    for soc in soclar:
        alt = [r for r in satirlar if r['baslangic_soc_yuzde'] == soc]
        basarili = [r for r in alt if r['soc_opt_durum'] == 'UYGUN']
        etiket = f'{soc:g}'
        durumlar[etiket] = {
            'n_od': len(alt),
            'soc_opt_uygun': len(basarili),
            'soc_opt_rota_yok': len(alt) - len(basarili),
            'hizli_uygun': sum(r['hizli_durum'] == 'UYGUN' for r in alt),
            'kisa_uygun': sum(r['kisa_durum'] == 'UYGUN' for r in alt),
            'eko_uygun': sum(r['eko_durum'] == 'UYGUN' for r in alt),
            'soc_opt_eko_ile_farkli': sum(r['soc_opt_eko_ile_ayni'] is False for r in alt),
            'soc_opt_uc_temelden_farkli': sum(r['soc_opt_tum_temel_rotalardan_farkli'] is True for r in alt),
            'depolanamayan_rejen_goruldu': sum((r['soc_opt_depolanamayan_rejen_wh'] or 0) > 1e-6 for r in alt),
            'medyan_soc_opt_minimum_yuzde': (
                statistics.median(r['soc_opt_minimum_yuzde'] for r in basarili) if basarili else None),
        }
    # Daha yüksek başlangıç SoC'si bir güzergâhı uygunsuz hale getirmemeli.
    for ornek in odler:
        alt = sorted((r for r in satirlar if r['ornek'] == ornek),
                     key=lambda r: r['baslangic_soc_yuzde'])
        uygun_goruldu = False
        onceki_varis = None
        for r in alt:
            uygun = r['soc_opt_durum'] == 'UYGUN'
            if uygun_goruldu and not uygun:
                raise AssertionError(f'{ornek}: artan başlangıç SoC ile uygunluk kaybedildi.')
            if uygun:
                uygun_goruldu = True
                if onceki_varis is not None and r['soc_opt_varis_yuzde'] < onceki_varis - 1e-6:
                    raise AssertionError(f'{ornek}: artan başlangıç SoC ile optimum varış SoC düştü.')
                onceki_varis = r['soc_opt_varis_yuzde']
    return {
        'asama': 'P2.1.1',
        'arac': 'L1 deneysel referans (kullanılabilir 50 kWh)',
        'model': 'Model A; düğüm bazında SoC; şarj/trafik/kenar içi profil yok',
        'n_ornek': len(odler),
        'n_kosul': len(satirlar),
        'soc_durumlari': durumlar,
        'uyari': 'Keşifsel örnek taraması. İstanbul geneli tüketim ve gerçek araç doğrulaması değildir.',
    }


def main():
    parser = argparse.ArgumentParser(description='P2.1.1 başlangıç SoC duyarlılık taraması')
    parser.add_argument('--ad', choices=('uskudar', 'kadikoy'), required=True)
    parser.add_argument('--sigma', type=int, choices=(0, 30, 45), default=30)
    parser.add_argument('--soclar', nargs='+', type=float, default=[20.5, 21.0, 21.1, 21.2, 25., 100.])
    parser.add_argument('--rezerv', type=float, default=20.)
    parser.add_argument('--etiket', default='tarama1')
    parser.add_argument('--yalniz-ornek', action='append', default=[],
                        help='Örn. --yalniz-ornek "Doğu → Batı"; tekrar edilebilir')
    args = parser.parse_args()
    soclar = soc_degerlerini_dogrula(args.soclar, args.rezerv)
    if not args.etiket or not args.etiket.replace('_','').isalnum():
        parser.error('Etiket yalnızca harf, sayı ve alt çizgi içermeli.')
    os_path = ROOT / 'data' / 'processed' / f'{args.ad}_enerji_dem{args.sigma}.pkl'
    G = graf_ac(os_path)
    odler = ornek_odler(G, ana_bilesen_dugumleri(G))
    if args.yalniz_ornek:
        secilen = set(args.yalniz_ornek)
        bilinmeyen = secilen - {x[0] for x in odler}
        if bilinmeyen:
            parser.error(f'Güzergâh adı bulunamadı: {sorted(bilinmeyen)}')
        odler = [r for r in odler if r[0] in secilen]
    kapasite = soc_icin_kapasite(profil_getir('referans'))
    out_prefix = ROOT / 'reports' / f'p2_1_duyarlilik_{args.ad}_sigma{args.sigma}_{args.etiket}'
    csv_path = Path(str(out_prefix) + '_sonuc.csv')
    json_path = Path(str(out_prefix) + '_ozet.json')
    # Hesaplamadan önce çakışmaları tespit et; sonuçları asla sessizce ezme.
    if any(p.exists() for p in (csv_path, json_path)):
        raise FileExistsError('Rapor var, farklı --etiket kullan: ' + str(out_prefix))
    print(f'BAŞLADI: {args.ad} σ{args.sigma}, {len(odler)} güzergâh × {len(soclar)} SoC')
    satirlar = tara(G, odler, soclar, args.rezerv, kapasite)
    rapor = ozetle(satirlar)
    rapor.update({'ilce':args.ad, 'sigma_m':args.sigma, 'rezerv_soc_yuzde':args.rezerv,
                  'soclar':list(soclar), 'guzergahlar':[a for a,_,_ in odler]})
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open('x', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        writer.writeheader()
        writer.writerows(satirlar)
    rapor['csv_sha256'] = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    with json_path.open('x', encoding='utf-8') as f:
        json.dump(rapor, f, indent=2, ensure_ascii=False)
    for s, r in rapor['soc_durumlari'].items():
        print(f'SoC %{s:>5}: uygun={r["soc_opt_uygun"]}/{r["n_od"]}, '
              f'eko ile farklı={r["soc_opt_eko_ile_farkli"]}, '
              f'3 temel rotadan farklı={r["soc_opt_uc_temelden_farkli"]}, '
              f'rejen doygunluğu={r["depolanamayan_rejen_goruldu"]}')
    print(f'TAMAMLANDI: {len(satirlar)} koşul | {csv_path.name} | {json_path.name}')


if __name__ == '__main__':
    main()
