"""D5d: NASA'dan manuel indirilen SRTM karoları yerinde mi?"""
import argparse
import pickle
from pathlib import Path

from evroute.dem_karolari import KOK
from evroute.gercek_dem import graf_siniri
from evroute.srtm_karolari import (SRTM_DIZINI, gerekli_srtm_karolari,
                                  karo_metasini_kontrol_et)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ad', choices=['uskudar', 'kadikoy', 'besiktas', 'kartal'], default='uskudar')
    ap.add_argument('--dizin', type=Path, default=SRTM_DIZINI)
    a = ap.parse_args()
    with open(KOK / 'data' / 'processed' / f'{a.ad}_yuksek.pkl', 'rb') as f:
        G = pickle.load(f)
    yollar, eksik = gerekli_srtm_karolari(graf_siniri(G), a.dizin)
    print('D5d:', a.ad, '| SRTM dizini:', a.dizin)
    print('Bulunan karolar:', [p.name for p in yollar])
    if eksik:
        print('EKSIK:', ', '.join(eksik))
        print('NASA Earthdata: SRTMGL1 V003 1 arc-second HGT arşivlerini indirin; '
              'ZIP veya N40E028.hgt dosyalarını belirtilen klasöre koyun.')
        raise SystemExit(1)
    for x in karo_metasini_kontrol_et(yollar):
        print('DOGRU FORMAT:', x['dosya'], '|', x['width'], 'x', x['height'], '|', x['crs'])
    print('KAROLAR HAZIR')


if __name__ == '__main__':
    main()
