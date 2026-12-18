"""P2.2.3: bir seferde ortak-fizik + üç-DEM çapraz dayanıklılık."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))

from evroute.pilot_servis import graf_ac, ornek_odler, ana_bilesen_dugumleri
from evroute.p2_2_ortak_senaryolar import (
    ortak_senaryolar, ortak_fizik_dene, ortak_ozet, dem_minimax_karsilastir, faktoriyel_etkilesimler)


def yaz_csv(yol, rows):
    if not rows: raise ValueError('Yazılacak kayıt yok')
    with yol.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    return hashlib.sha256(yol.read_bytes()).hexdigest()


def calistir(graflar,odler,*,ad,profiller):
    rows=[]
    for sigma,G in sorted(graflar.items()):
        rows.extend(ortak_fizik_dene(G,odler,profiller=profiller,ilce=ad,sigma=sigma))
    robust=dem_minimax_karsilastir(graflar,odler,profiller=profiller,ilce=ad)
    interaction=faktoriyel_etkilesimler(rows)
    report=dict(asama='P2.2.3',ilce=ad,n_od=len(odler),n_profiller=len(profiller),
        n_sigma=len(graflar),n_ortak_varyant=len(ortak_senaryolar()),
        n_fizik_satir=len(rows),n_dem_satir=len(robust),
        n_etkilesim_satir=len(interaction),
        katsayi_senaryolari=[dict(kod=s.kod,degisiklikler=dict(s.degisiklikler),notu=s.notu)
                             for s in ortak_senaryolar()],
        fizik_ozetleri=ortak_ozet(rows),
        degisen_rota=sum(r['rota_degisti'] for r in rows),
        yakin_esdeger=sum(r['sinif']=='YAKIN_ESDEGER' for r in rows),
        esik_ustu=sum(r['sinif']=='ESIK_USTU_MODEL_FARKI' for r in rows),
        dem_rota_degisen=sum(r['dem_optimumleri_ayri_yol']>1 for r in robust),
        max_dem_pismanlik_wh=max(r['en_iyi_en_kotu_pismanlik_wh'] for r in robust),
        uyari='Deneysel ortak L1 varsayımları. Togg/Tesla üretici kalibrasyonu değil; '
              'yer tutucu 50 kWh SoC için kullanılamaz. Trafik, şarj, saha ölçümü yok. '
              'DEM minimax sonuçları ölçülmüş gerçek enerji değildir.')
    return rows,robust,interaction,report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ad',required=True,choices=('uskudar','kadikoy'))
    p.add_argument('--sigmalar',type=int,choices=(0,30,45),nargs='+',default=[0,30,45])
    p.add_argument('--n-od',type=int,choices=(1,2,3,4,5,6),default=6)
    p.add_argument('--kutle-profilleri',choices=('referans','tum'),default='tum')
    p.add_argument('--etiket',required=True)
    p.add_argument('--sadece-plan',action='store_true')
    a=p.parse_args()
    if not a.etiket.replace('_','').isalnum() or len(set(a.sigmalar))!=len(a.sigmalar):
        p.error('Etiket yalnızca harf/rakam/alt çizgi; sigmalar tekrar etmemeli')
    profiller=('referans',) if a.kutle_profilleri=='referans' else ('referans','tesla','togg')
    expected=a.n_od*len(profiller)*len(a.sigmalar)*len(ortak_senaryolar())
    if a.sadece_plan:
        print(f'PLAN {a.ad}: {a.n_od} OD × {len(profiller)} kütle × '
              f'{len(a.sigmalar)} DEM × {len(ortak_senaryolar())} senaryo = {expected} kayıt; '
              f'{a.n_od*len(profiller)} DEM dayanıklılık kaydı')
        return
    stem=f'p2_2_3_{a.ad}_{a.etiket}_n{a.n_od}'
    target=ROOT/'reports';target.mkdir(exist_ok=True)
    out=[target/f'{stem}_ortak.csv',target/f'{stem}_dem.csv',
         target/f'{stem}_etkilesim.csv',target/f'{stem}_ozet.json']
    if any(x.exists() for x in out):
        raise FileExistsError(f'Rapor zaten mevcut: {stem}; yeni etiket kullanın')
    graflar={s:graf_ac(ROOT/'data'/'processed'/f'{a.ad}_enerji_dem{s}.pkl') for s in a.sigmalar}
    G0=graflar[a.sigmalar[0]]
    od=ornek_odler(G0,ana_bilesen_dugumleri(G0),n=a.n_od)
    if len(od)!=a.n_od: raise ValueError(f'İstenen {a.n_od} OD graf üzerinde bulunamadı')
    rows,robust,interaction,summary=calistir(graflar,od,ad=a.ad,profiller=profiller)
    summary.update(sigmalar=sorted(graflar),kutle_profilleri=list(profiller),
                   ornekler=[o[0] for o in od])
    if len(rows)!=expected or len(robust)!=a.n_od*len(profiller):
        raise AssertionError('Beklenenden farklı kayıt sayısı')
    summary['ortak_sha256']=yaz_csv(out[0],rows)
    summary['dem_sha256']=yaz_csv(out[1],robust)
    summary['etkilesim_sha256']=yaz_csv(out[2],interaction)
    with out[3].open('x',encoding='utf-8') as f:
        json.dump(summary,f,ensure_ascii=False,indent=2)
    print(f'TAMAMLANDI: {a.ad}: {len(rows)} fizik + {len(robust)} DEM + {len(interaction)} etkileşim kaydı')
    print(f"Rota değişimi {summary['degisen_rota']}; yakın-eşdeğer {summary['yakin_esdeger']}; "
          f"eşik üstü {summary['esik_ustu']}; DEM'de rota değişen {summary['dem_rota_degisen']}")
    for f in out:print('DOSYA:',f)

if __name__=='__main__': main()
