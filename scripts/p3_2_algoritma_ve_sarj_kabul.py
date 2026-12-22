"""Dört ilçede algoritma eşitliği ve varsa OSM şarj adaylarının kontrolü.

Yerel enerji grafları değiştirilmez. Yalnız --osm-indir verilirse eksik
istasyon listeleri ağdan indirilir; mevcut listelere dokunulmaz.
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.algoritma_karsilastirma import enerji_algoritmalarini_karsilastir
from evroute.pilot_kapsam_denetimi import ILCELER
from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
from evroute.p2_4_entegrasyon import osm_indir,istasyon_eslestir


def sarj_kontrol(G,ad,root=ROOT,*,indir=False):
    p=root/'data'/'charging'/f'{ad}_osm_sarj.csv'
    if indir and not p.exists():
        try:
            osm_indir(ad,p)
        except Exception as exc:
            return {'durum':'INDIRILEMEDI','hata':str(exc),'toplam':0,'uygun':0}
    if not p.exists():
        return {'durum':'LISTE_YOK','toplam':0,'uygun':0}
    try:
        adaylar=istasyon_eslestir(G,p.read_text(encoding='utf-8-sig'))
    except Exception as exc:
        return {'durum':'CSV_HATALI','hata':str(exc),'toplam':0,'uygun':0}
    counts=Counter(a.durum for a in adaylar)
    return {'durum':'OSM_LISTESI_OKUNDU','toplam':len(adaylar),
            'uygun':counts.get('OSM_ADAYI_DOGRULANMAMIS',0),'dagilim':dict(counts)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--osm-indir',action='store_true')
    p.add_argument('--ilce',choices=ILCELER,action='append')
    a=p.parse_args()
    ok=0
    citys=a.ilce or ILCELER
    for ad in citys:
        print(f'\n{ad.upper()} — 30 m DEM',flush=True)
        G=graf_ac(ROOT/'data'/'processed'/f'{ad}_enerji_dem30.pkl')
        od=ornek_odler(G,ana_bilesen_dugumleri(G),n=1)
        if not od:
            raise ValueError(f'{ad}: örnek rota yok')
        _,s,t=od[0]
        r=enerji_algoritmalarini_karsilastir(G,s,t)
        if r['durum']!='DOGRULANDI':
            raise AssertionError(f'{ad}: {r["durum"]}')
        for row in r['satirlar']:
            print(f"{row['algoritma']:17} {row['enerji_wh']:10.4f} Wh | "
                  f"{row['sure_ms']:9.2f} ms | {row['dugum']:6d} {row['dugum_turu']}",flush=True)
        print(f"ORTAK HAZIRLIK {r['hazirlik_ms']:.2f} ms — eşitlik doğrulandı",flush=True)
        ok+=1
        c=sarj_kontrol(G,ad,indir=a.osm_indir)
        print(f"Şarj: {c['durum']} | OSM kayıt: {c['toplam']} | "
              f"Filtreyi geçen doğrulanmamış aday: {c['uygun']}",flush=True)
        if c.get('hata'):
            print('  ',c['hata'])
        if c.get('dagilim'):
            print('  ',c['dagilim'])
    print(f'\nALGORİTMA KABULÜ: {ok}/{len(citys)} ilçe başarılı.')
    print('OSM adayı erişim, güç, soket ve müsaitlik garantisi değildir. Şarj listesi yoksa aday uydurulmaz.')


if __name__=='__main__':
    main()
