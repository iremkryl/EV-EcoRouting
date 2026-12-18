"""P2.2.2 katsayı duyarlılığı: OAT; gerçek Togg/Tesla tüketim kıyası değil."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from evroute.pilot_servis import ana_bilesen_dugumleri, graf_ac, ornek_odler
from evroute.p2_2_fizik_duyarlilik import fizik_taramasi


def main():
    p=argparse.ArgumentParser(description='P2.2.2 tek-katsayı fizik duyarlılığı (OAT)')
    p.add_argument('--ad',choices=('uskudar','kadikoy'),required=True)
    p.add_argument('--sigma',choices=(0,30,45),type=int,default=30)
    p.add_argument('--n-od',choices=(1,2,3,4,5,6),type=int,default=2)
    p.add_argument('--kutle-profilleri',choices=('referans','tum'),default='referans',
                   help='tum=referans+Togg kütlesi+Tesla kütlesi; gerçek araç kalibrasyonu değil')
    p.add_argument('--etiket',required=True)
    a=p.parse_args()
    if not a.etiket.replace('_','').isalnum():
        p.error('Etiket yalnızca harf/rakam/alt çizgi içerebilir')
    stem=f'p2_2_2_{a.ad}_sigma{a.sigma}_{a.etiket}_n{a.n_od}'
    klasor=ROOT/'reports'
    csv_file=klasor/(stem+'_sonuc.csv')
    json_file=klasor/(stem+'_ozet.json')
    if csv_file.exists() or json_file.exists():
        raise FileExistsError(f'Önceden rapor mevcut: {stem}; farklı etiket kullanın')
    G=graf_ac(ROOT/'data'/'processed'/f'{a.ad}_enerji_dem{a.sigma}.pkl')
    od=ornek_odler(G,ana_bilesen_dugumleri(G),n=a.n_od)
    profiller=('referans',) if a.kutle_profilleri=='referans' else ('referans','tesla','togg')
    satirlar, rapor=fizik_taramasi(G,od,profiller=profiller,ilce=a.ad)
    rapor.update({'ilce':a.ad,'sigma_m':a.sigma,'ornekler':[x[0] for x in od],
                  'kutle_profilleri':list(profiller)})
    klasor.mkdir(exist_ok=True)
    with csv_file.open('x',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(satirlar[0]))
        writer.writeheader();writer.writerows(satirlar)
    rapor['sonuc_sha256']=sha256(csv_file.read_bytes()).hexdigest()
    with json_file.open('x',encoding='utf-8') as f:
        json.dump(rapor,f,ensure_ascii=False,indent=2)
    print(f'TAMAMLANDI: {a.ad}, {len(od)} OD × {len(profiller)} kütle profili × 11 varyant = {len(satirlar)} kayıt')
    for item in rapor['ozetler']:
        if item['varyant'] in ('l1_baz','crr_alt','crr_ust','cda_alt','cda_ust'):
            print(f"{item['kutle_profili']:8s} {item['varyant']:16s} medyan={item['medyan_optimum_wh']:.2f} Wh "+
                  f"değişen={item['rota_degisen_od']} eşik üstü={item['esik_ustu_fark_od']}")
    print('SONUC:',csv_file)
    print('OZET:',json_file)
    print('UYARI: Gerçek marka tüketimi/SoC; model kalibrasyonu veya katsayıların beraber değişimi DEĞİL.')


if __name__=='__main__': main()
