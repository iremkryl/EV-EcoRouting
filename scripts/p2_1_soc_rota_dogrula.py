"""P2.1 gerçek graf duman testi. SoC-farkında arama ≠ TOPLAMSAL rota ön kontrolü.

Örnek:
 python scripts/p2_1_soc_rota_dogrula.py --ad uskudar --soc 21.2 --rezerv 20
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from evroute.arac_profilleri import profil_getir, soc_icin_kapasite
from evroute.pilot_servis import graf_ac, ana_bilesen_dugumleri, ornek_odler, rota_hesapla
from evroute.soc_simulasyon import yol_soc_kontrolu
from evroute.p2_1_soc_rota import soc_en_iyi_rota


def calistir(*, G, kaynak, hedef, soc, rezerv, kapasite):
    """CLI ve testler için saf karşılaştırma."""
    temel = rota_hesapla(G, kaynak, hedef)
    satirlar = {}
    for ad, rota in temel['rotalar'].items():
        durum = yol_soc_kontrolu(G, rota['yol'], kullanilabilir_kapasite_kwh=kapasite,
                                baslangic_soc_yuzde=soc, rezerv_soc_yuzde=rezerv)
        satirlar[ad] = {
            'durum': durum.durum,
            'varis_soc_yuzde': durum.varis_soc_yuzde,
            'model_net_enerji_wh': rota['enerji_wh'],
        }
    yeni = soc_en_iyi_rota(G, kaynak, hedef, baslangic_soc_yuzde=soc,
                           rezerv_soc_yuzde=rezerv, kapasite_kwh=kapasite)
    if yeni['durum'] == 'UYGUN':
        # Yalnızca bu karşılaştırma için: SoC optimumu temel üç yoldan farklı mı?
        yeni = {**yeni, 'temel_rotalardan_farkli': all(
            tuple(temel['rotalar'][ad]['yol']) != yeni['yol'] for ad in temel['rotalar']),
            'mesafe_m': sum(G[u][v]['uzunluk_m'] for u, v in zip(yeni['yol'][:-1], yeni['yol'][1:])),
            'sure_s': sum(G[u][v]['sure_s'] for u, v in zip(yeni['yol'][:-1], yeni['yol'][1:])),
        }
    return {'baslangic_soc_yuzde': soc, 'rezerv_soc_yuzde': rezerv,
            'kullanilabilir_kapasite_kwh': kapasite,
            'temel_rotalar': satirlar, 'soc_farkinda_rota': yeni,
            'model': 'L1 referans; Model A; şarjsız; düğüm sonu SoC kontrolü'}


def main():
    ap = argparse.ArgumentParser(description='P2.1 — SoC farkında rota arama ve karşılaştırma')
    ap.add_argument('--ad', choices=('uskudar', 'kadikoy'), default='uskudar')
    ap.add_argument('--sigma', choices=(0, 30, 45), type=int, default=30)
    ap.add_argument('--soc', type=float, default=21.2)
    ap.add_argument('--rezerv', type=float, default=20.0)
    ap.add_argument('--ornek', default='Doğu → Batı')
    ap.add_argument('--etiket', default=None, help='Rapor kaydı (örn. ilk); yoksa yalnızca konsol')
    args = ap.parse_args()
    G = graf_ac(ROOT / 'data' / 'processed' / f'{args.ad}_enerji_dem{args.sigma}.pkl')
    secenekler = ornek_odler(G, ana_bilesen_dugumleri(G))
    eslesme = next(((u, v) for ad, u, v in secenekler if ad == args.ornek), None)
    if eslesme is None:
        raise ValueError(f'Senaryo bulunamadı: {args.ornek}. Seçenekler: {[z[0] for z in secenekler]}')
    kaynak, hedef = eslesme
    kapasite = soc_icin_kapasite(profil_getir('referans'))
    rapor = calistir(G=G, kaynak=kaynak, hedef=hedef, soc=args.soc,
                     rezerv=args.rezerv, kapasite=kapasite)
    rapor.update({'ilce': args.ad, 'sigma_m': args.sigma, 'ornek': args.ornek,
                  'kaynak_dugum': str(kaynak), 'hedef_dugum': str(hedef)})
    print(f'P2.1 — {args.ad}, {args.ornek}, σ{args.sigma}, SoC %{args.soc}, rezerv %{args.rezerv}')
    print('Yalnızca L1 deneysel referans araç. Togg/Tesla modeli değildir.')
    for ad, r in rapor['temel_rotalar'].items():
        soc = '—' if r['varis_soc_yuzde'] is None else f"%{r['varis_soc_yuzde']:.4f}"
        print(f'{ad:6s} | {r["durum"]:23s} | net {r["model_net_enerji_wh"]:.2f} Wh | varış {soc}')
    sr = rapor['soc_farkinda_rota']
    if sr['durum'] == 'UYGUN':
        print(f"SOC_OPT | UYGUN | varış %{sr['varis_soc_yuzde']:.4f} | "
              f"net {sr['model_net_enerji_wh']:.2f} Wh | "
              f"geleneksel rotalardan farklı: {sr['temel_rotalardan_farkli']}")
        print(f"       | mesafe {sr['mesafe_m']/1000:.3f} km | süre {sr['sure_s']/60:.3f} dk "
              f"| ziyaret {sr['ziyaret_edilen']} düğüm")
    else:
        print('SOC_OPT | ŞARJSIZ UYGUN ROTA BULUNAMADI (şarj planlaması henüz yok)')
    print('UYARI: SoC modeli her kenarın sonunda kontrol eder; alt kenar profili henüz yok.')
    if args.etiket:
        if not args.etiket.replace('_', '').isalnum():
            raise ValueError('Etiket yalnızca harf, rakam ve alt çizgi içermeli')
        yol = ROOT / 'reports' / f'p2_1_{args.ad}_sigma{args.sigma}_{args.etiket}.json'
        yol.parent.mkdir(parents=True, exist_ok=True)
        with yol.open('x', encoding='utf-8') as f:
            json.dump(rapor, f, ensure_ascii=False, indent=2,
                      default=lambda x: str(x) if not isinstance(x, tuple) else list(x))
        print(f'RAPOR: {yol}')


if __name__ == '__main__':
    main()
