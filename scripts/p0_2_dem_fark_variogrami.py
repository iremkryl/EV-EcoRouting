"""P0.2: Copernicus-SRTM fark alanının uzamsal uyuşmazlık analizi.

Mevcut verileri kullanır. İndirme yapmaz, pickle/DEM dosyalarını değiştirmez.
Çıktılar: reports/p0_2_<ilce>.json, *_semivariogram.csv, *_manifest.json
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import pickle

import numpy as np

from evroute.dem_karolari import KOK, gerekli_karolar, karo_dosyasi_bul
from evroute.dem_ornekleme import dem_oku
from evroute.dizinler import REPORTS
from evroute.gercek_dem import graf_siniri, dem_yukle_graf_icin
from evroute.srtm_karolari import SRTM_DIZINI, gerekli_srtm_karolari
from evroute.uzamsal_fark_analizi import (fark_istatistikleri, coklu_tohum_degerlendir)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ad', choices=('uskudar', 'kadikoy', 'besiktas', 'kartal'), required=True)
    ap.add_argument('--en-cok-dugum', type=int, default=1600)
    ap.add_argument('--en-cok-cift', type=int, default=250000)
    ap.add_argument('--tohumlar', nargs='+', type=int, default=[0, 1, 2])
    a = ap.parse_args()
    if len(set(a.tohumlar)) != len(a.tohumlar):
        ap.error('--tohumlar tekrarsız olmalı')
    graf_yol = KOK / 'data' / 'processed' / f'{a.ad}_yuksek.pkl'
    with open(graf_yol, 'rb') as f:
        G = pickle.load(f)
    sinir = graf_siniri(G)
    srtm_yollar, eksik = gerekli_srtm_karolari(sinir, SRTM_DIZINI)
    if eksik:
        raise SystemExit('SRTM dosyası eksik: ' + ', '.join(eksik))
    cop_yollar = []
    for la, lo in gerekli_karolar(*sinir):
        p = karo_dosyasi_bul(la, lo)
        if p is None:
            raise SystemExit(f'Copernicus karosu eksik: enlem={la} boylam={lo}')
        cop_yollar.append(p)

    # DemDizisi.ornekle, daha önce D5d'de kullanılanın aynısıdır.
    cop_dem = dem_yukle_graf_icin(G)
    srtm_dem = dem_oku(srtm_yollar, sinir)
    nodes = list(G.nodes)
    lon = np.array([G.nodes[n]['boylam'] for n in nodes], float)
    lat = np.array([G.nodes[n]['enlem'] for n in nodes], float)
    hc = np.asarray(cop_dem.ornekle(lon, lat), float)
    hs = np.asarray(srtm_dem.ornekle(lon, lat), float)
    stats = fark_istatistikleri(hc, hs)
    ok = np.isfinite(hc) & np.isfinite(hs)
    if stats['ortak_pay'] < 0.95:
        raise ValueError('Ortak yükseklik kapsamı %95 altında: analiz durduruldu')
    fark = hc[ok]-hs[ok]
    veri = coklu_tohum_degerlendir(lon[ok], lat[ok], fark, tohumlar=a.tohumlar,
                                  en_cok_dugum=a.en_cok_dugum, en_cok_cift=a.en_cok_cift)
    r = {'ilce': a.ad, 'fark_tanimi': 'Copernicus yukseklik eksi SRTM yukseklik',
         'yukseklik_farki': stats, 'uzamsal_uyusmazlik': veri,
         'gorulen_standart_sapma_m': stats['ortalama_ofset_cikmis_rmse_m'],
         'senaryo_olcekleri_m': {
             'yukseklik_gurultusu': [1, 3, 6], 'korelasyon': [15, 30, 90],
             'etiket': 'ONCEDEN BELIRLENMIS DUYARLILIK SENARYOLARI; veriyle doğrulanmış sınırlar değil',
         },
         'sinirlamalar': [
             'EGM2008 ve EGM96 düşey datum dönüşümü yapılmadı; sabit ofset diferanslardan yok olur.',
             'Ortalama ofseti çıkarmak datum dönüşümünün yerini tutmaz.',
             'İki ürün farklı tarih, radar/işleme ve bazı bölgelerde ortak kaynak içeriyor.',
             'Semivariogram iki ürün FARKININ uzamsal yapısını ölçer, ayrı ürünlerin gerçek hatasını değil.',
             'OSM düğümleri uzamsal olarak homojen örneklenmez; sonuç yol düğüm dağılımına bağlıdır.',
             '400 m mesafe aralığı dışında korelasyon tanımlanamaz.',
             'Farkın korelasyonu, D5b sentetik hata modelindeki kernel parametresine eşit sayılamaz.',
         ]}
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f'p0_2_{a.ad}.json'
    path.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding='utf-8')
    csvpath = REPORTS / f'p0_2_{a.ad}_semivariogram.csv'
    with csvpath.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=['tohum', 'alt_m', 'ust_m', 'merkez_m',
                                           'ortalama_uzaklik_m', 'n_cift', 'semivaryans_m2'])
        w.writeheader()
        for item in veri['tekrarlar']:
            for row in item['deney']['bantlar']:
                w.writerow({'tohum': item['tohum'], **row})
    manifest = {
        'uretim_utc': datetime.now(timezone.utc).isoformat(),
        'betik': 'scripts/p0_2_dem_fark_variogrami.py',
        'konfigurasyon': {'ad': a.ad, 'tohumlar': a.tohumlar,
                          'en_cok_dugum': a.en_cok_dugum, 'en_cok_cift': a.en_cok_cift,
                          'mesafe_ust_siniri_m': 400},
        'girdi_sha256': {str(p.relative_to(KOK)): sha256_file(p)
                         for p in [graf_yol, *cop_yollar, *srtm_yollar]},
    }
    manifest_path = REPORTS / f'p0_2_{a.ad}_manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{a.ad} | ortak dugum {stats["n_ortak"]}/{stats["n_toplam"]}')
    print(' Cop-SRTM ham RMSE [m]:', round(stats['ham_rmse_m'], 4))
    print(' Ortalama ofset cikarilmis RMSE [m]:', round(stats['ortalama_ofset_cikmis_rmse_m'], 4))
    print(' Medyan ofset cikarilmis RMSE [m]:', round(stats['medyan_ofset_cikmis_rmse_m'], 4))
    print(' Uyumu 400m icinde belirlenebilen tohum sayisi:', veri['guvenilir_uyum_sayisi'])
    print(' Deneysel range95 medyan [m]:', veri['range95_m_medyan'])
    for item in veri['tekrarlar']:
        print('  tohum', item['tohum'], 'fit:', item['fit']['durum'],
              '| range95_m:', item['fit'].get('range95_m'))
    print('YAZILDI:', path, csvpath, manifest_path, sep='\n ')
    print('UYARI: DEM farki gercek DEM hatasi veya tekil sigma degildir.')


if __name__ == '__main__':
    main()
