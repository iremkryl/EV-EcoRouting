"""D5c: İstanbul (~41°K) 1 yay-saniye sentetik rasterda rampa koruma testi.

Sonuçlar saf sinüs frekans tepkisidir; gerçek yol eğimi ya da tasarruf değildir.
Çıktılar: reports/d5c_rampa_korunma_[etiket]_detay.csv ve _ozet.csv.
"""
import argparse
import csv
import math
from pathlib import Path
from statistics import median

from evroute.dizinler import REPORTS
from evroute.rampa_koruma import rampa_korunma_olc


def yaz(yol: Path, satirlar):
    with yol.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--dalga', type=float, nargs='+', default=[60, 100, 200, 400])
    p.add_argument('--sigma', type=float, nargs='+', default=[0, 20, 30, 45, 60, 80])
    p.add_argument('--yon', nargs='+', choices=['dogu_bati','kuzey_guney'], default=['dogu_bati','kuzey_guney'])
    p.add_argument('--faz', type=float, nargs='+', default=[0, 0.25, 0.5, 0.75], help='2π çarpanı')
    p.add_argument('--etiket', default='tam')
    p.add_argument('--uzerine-yaz', action='store_true')
    a = p.parse_args()
    if (not a.etiket.replace('_','').isalnum() or any(x <= 0 for x in a.dalga)
            or any(x < 0 for x in a.sigma) or any(not 0<=x<1 for x in a.faz)):
        p.error('Geçersiz parametre')
    REPORTS.mkdir(parents=True, exist_ok=True)
    detay_yol = REPORTS / f'd5c_rampa_korunma_{a.etiket}_detay.csv'
    ozet_yol = REPORTS / f'd5c_rampa_korunma_{a.etiket}_ozet.csv'
    if not a.uzerine_yaz and (detay_yol.exists() or ozet_yol.exists()):
        raise SystemExit('Önceki rapor korunuyor; --uzerine-yaz veya başka --etiket kullan')
    detay=[]
    for lam in a.dalga:
        for yon in a.yon:
            for faz in a.faz:
                for s in a.sigma:
                    detay.append(rampa_korunma_olc(lam, yon, 2*math.pi*faz, s))
        print(f'λ={lam:g}m bitti',flush=True)
    ozet=[]
    for lam in a.dalga:
        for s in a.sigma:
            rr=[d for d in detay if d['dalga_boyu_m']==lam and d['sigma_m']==s]
            ozet.append({
                'dalga_boyu_m':lam,'sigma_m':s,'n_faz_yon':len(rr),
                'teorik_korunma':rr[0]['teorik_korunma'],
                'raster_korunma_medyan':median(r['raster_genlik_korunma'] for r in rr),
                'raster_korunma_min':min(r['raster_genlik_korunma'] for r in rr),
                'raster_korunma_max':max(r['raster_genlik_korunma'] for r in rr),
                'bilinear_10m_korunma_medyan':median(r['bilinear_10m_genlik_korunma'] for r in rr),
                'bilinear_10m_korunma_min':min(r['bilinear_10m_genlik_korunma'] for r in rr),
                'bilinear_10m_korunma_max':max(r['bilinear_10m_genlik_korunma'] for r in rr),
            })
    yaz(detay_yol,detay)
    yaz(ozet_yol,ozet)
    print(f'TAMAMLANDI: {len(detay)} varyant, {len(ozet)} özet')
    print('Detay:', detay_yol)
    print('Özet:', ozet_yol)
    print('H7 denetimi (σ80, λ60–100):')
    sec=[r for r in ozet if r['sigma_m']==80 and r['dalga_boyu_m'] in (60,100)]
    for r in sec:
        print(f"  λ={r['dalga_boyu_m']:g}m, raster medyan={r['raster_korunma_medyan']:.3f}, "
              f"bilinear medyan={r['bilinear_10m_korunma_medyan']:.3f}")
    print('UYARI: Bu deneyde sinüzoidal rampa, gürültü YOK; gerçek DEM sigma seçimi YOK.')


if __name__=='__main__':
    main()
