"""P2.2 mass-only scenario CLI; Togg/Tesla tüketim kıyaslaması olarak sunulmaz."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from evroute.pilot_servis import ana_bilesen_dugumleri, graf_ac, ornek_odler
from evroute.p2_2_kutle_karsilastirma import karsilastir


def main():
    ap = argparse.ArgumentParser(description='P2.2 kütle duyarlılığı: ortak L1 fizik katsayıları')
    ap.add_argument('--ad', choices=('uskudar', 'kadikoy'), default='uskudar')
    ap.add_argument('--sigma', choices=(0,30,45), type=int, default=30)
    ap.add_argument('--ornek', default='Doğu → Batı')
    ap.add_argument('--ek-yuk-kg', type=float, default=0.0,
                    help='Üç senaryoya da aynı eklenen yük, kg; varsayımdır')
    ap.add_argument('--togg-kutle', choices=('alt','orta','ust'), default='orta')
    ap.add_argument('--etiket', default=None)
    args = ap.parse_args()
    G = graf_ac(ROOT / 'data' / 'processed' / f'{args.ad}_enerji_dem{args.sigma}.pkl')
    adaylar = ornek_odler(G, ana_bilesen_dugumleri(G))
    od = next(((u,v) for ad,u,v in adaylar if ad == args.ornek), None)
    if od is None:
        raise ValueError(f'{args.ornek}: örnek bulunamadı. Var: {[a for a,_,_ in adaylar]}')
    rapor = karsilastir(G, *od, ek_yuk_kg=args.ek_yuk_kg, togg_kutle_secimi=args.togg_kutle)
    rapor.update({'ilce':args.ad, 'sigma_m':args.sigma, 'ornek':args.ornek})
    print(f'P2.2 — {args.ad} / {args.ornek}, σ{args.sigma}')
    print('KÜTLE DUYARLILIĞI; Togg/Tesla gerçek tüketim karşılaştırması DEĞİL.')
    for r in rapor['sonuclar']:
        print(f"{r['kod']:24s} | kütle={r['profil']['toplam_senaryo_kutle_kg']:.0f} kg | "
              f"sabit yol={r['ref_eko_yolda_wh']:.2f} Wh | eko yeni={r['yeniden_optimize_eko_wh']:.2f} Wh "
              f"| rota değişti={r['ref_eko_yoldan_farkli']}")
    print('UYARI: Kullanılabilir batarya, CdA, Crr, verimler kalibre edilmedi; SoC sonucu değildir.')
    if args.etiket:
        if not args.etiket.replace('_','').isalnum():
            raise ValueError('Etiket yalnızca harf, rakam ve alt çizgi olmalı')
        p = ROOT / 'reports' / f'p2_2_{args.ad}_sigma{args.sigma}_{args.etiket}.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('x', encoding='utf-8') as f:
            json.dump(rapor, f, ensure_ascii=False, indent=2)
        print('RAPOR:', p)


if __name__=='__main__':
    main()
