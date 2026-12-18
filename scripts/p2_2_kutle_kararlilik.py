"""P2.2.1: alt/orta/üst Togg kütlesi, Tesla ve referans; +75 kg örnek yük."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from evroute.pilot_servis import ana_bilesen_dugumleri, graf_ac, ornek_odler
from evroute.p2_2_kutle_kararlilik import deneyi_hesapla


def main():
    ap = argparse.ArgumentParser(description='P2.2.1 yalnızca kütle kararlılık deneyi')
    ap.add_argument('--ad', choices=('uskudar','kadikoy'), required=True)
    ap.add_argument('--sigma', choices=(0,30,45), type=int, default=30)
    ap.add_argument('--n-od', type=int, choices=(1,2,3,4,5,6), default=2)
    ap.add_argument('--etiket', required=True)
    args = ap.parse_args()
    if not args.etiket.replace('_','').isalnum():
        ap.error('--etiket yalnızca harf/rakam/alt çizgi içermeli')
    klasor = ROOT / 'reports'
    stem = f'p2_2_1_{args.ad}_sigma{args.sigma}_{args.etiket}_n{args.n_od}'
    csv_yol = klasor / (stem + '_sonuc.csv')
    json_yol = klasor / (stem + '_ozet.json')
    if csv_yol.exists() or json_yol.exists():
        raise FileExistsError(f'Bu etiketle rapor var: {stem}. Yeni etiket seçin.')
    G = graf_ac(ROOT / 'data' / 'processed' / f'{args.ad}_enerji_dem{args.sigma}.pkl')
    od = ornek_odler(G, ana_bilesen_dugumleri(G), n=args.n_od)
    if len(od) != args.n_od:
        raise ValueError(f'İstenen {args.n_od} yerine {len(od)} farklı örnek var')
    satirlar, ozet = deneyi_hesapla(G, od)
    ozet.update({'ilce': args.ad, 'sigma_m': args.sigma, 'ornekler': [a for a,_,_ in od]})
    print(f'P2.2.1 — {args.ad}, σ{args.sigma}, {args.n_od} OD × 8 senaryo = {len(satirlar)} kayıt')
    for x in ozet['ozetler']:
        print(f"{x['senaryo']:<19} kütle={x['kutle_kg']:7.0f} kg  medyan={x['medyan_eko_wh']:9.2f} Wh  "
              f"değişim={x['rota_degisen_od']}  yakın-eşdeğer={x['yakin_esdeger_od']} "
              f"model-farkı={x['anlamli_model_farki_od']}")
    klasor.mkdir(parents=True, exist_ok=True)
    with csv_yol.open('x', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        writer.writeheader()
        writer.writerows(satirlar)
    ozet['sonuc_sha256'] = sha256(csv_yol.read_bytes()).hexdigest()
    with json_yol.open('x', encoding='utf-8') as f:
        json.dump(ozet, f, indent=2, ensure_ascii=False)
    print('TAMAMLANDI:', csv_yol)
    print('ÖZET:', json_yol)
    print('UYARI: Gerçek üretici tüketimi/SoC karşılaştırması değildir.')


if __name__ == '__main__':
    main()
