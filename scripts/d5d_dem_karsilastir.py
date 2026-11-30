"""D5d: SRTM ve Copernicus DEM'i AYNI OSM grafındaki düğümlerde karşılaştır.

Gerçek hata/ground-truth veya son sigma seçimi üretmez; yalnızca uyumsuzluk ölçer.
"""
import argparse
import json
import pickle

from evroute.dem_karolari import KOK
from evroute.dem_karsilastirma import dem_karsilastir
from evroute.dem_ornekleme import dem_oku
from evroute.dizinler import REPORTS
from evroute.gercek_dem import graf_siniri, dem_yukle_graf_icin
from evroute.srtm_karolari import SRTM_DIZINI, gerekli_srtm_karolari, karo_metasini_kontrol_et


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ad', choices=['uskudar', 'kadikoy', 'besiktas', 'kartal'], required=True)
    ap.add_argument('--dizin', default=str(SRTM_DIZINI))
    a = ap.parse_args()
    with open(KOK / 'data' / 'processed' / f'{a.ad}_yuksek.pkl', 'rb') as f:
        G = pickle.load(f)
    sinir = graf_siniri(G)
    srtm_yollar, eksik = gerekli_srtm_karolari(sinir, a.dizin)
    if eksik:
        raise SystemExit('Eksik SRTM karosu: ' + ', '.join(eksik) + '; önce d5d_karo_kontrol.py')
    kayit = karo_metasini_kontrol_et(srtm_yollar)
    cop = dem_yukle_graf_icin(G)
    srtm = dem_oku(srtm_yollar, sinir)
    r = dem_karsilastir(G, cop, srtm)
    r['ilce'] = a.ad
    r['kaynak_karolar'] = kayit
    REPORTS.mkdir(parents=True, exist_ok=True)
    yol = REPORTS / f'd5d_dem_karsilastirma_{a.ad}.json'
    yol.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding='utf-8')
    d = r['yukseklik_farki_cop_eksi_srtm']
    print(a.ad, '| ortak dugum:', r['n_ortak_dugum'], '/', r['n_dugum'])
    print(' Yukseklik farki RMSE [m] (HAM, datum farki dahil):', round(d['ham']['rmse'], 4))
    print(' Medyan ofset [m] (datum duzeltmesi DEGIL):', round(d['medyan_ofset_m'], 4))
    print(' Medyan ofset cikmis RMSE [m]:', round(d['medyan_ofset_cikarilmis']['rmse'], 4))
    print(' Duzlem cikmis RMSE [m]:', round(d['duzlem_cikarilmis']['rmse'], 4))
    print(' Egim farki RMSE (tum):', r['kenar']['egim_farki_tum']['rmse'])
    print(' Egim farki RMSE (tunel/kopru haric):', r['kenar']['egim_farki_ozel_haric']['rmse'])
    print(' Kisa/uzun oranlari Cop:', r['kenar']['cop_egim_oranlari'])
    print(' Kisa/uzun oranlari SRTM:', r['kenar']['srtm_egim_oranlari'])
    print(' Yazildi:', yol)
    print('UYARI: Bu karşılaştırma GERCEK HATA ve optimum sigma belirlemez.')


if __name__ == '__main__':
    main()
