"""P2.9 iki ilçe/216 koşul: A*+uygun üst sınır; P2.8 gerçek raporuyla çapraz kontrol.

python -u scripts/p2_9_astar_soc_zaman_karsilastirmasi.py --etiket astar1 --girdi reports/p2_8_toplu_hiz1_n6.zip
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path:sys.path.insert(0,str(ROOT/'src'))
from evroute.p2_9_karsilastirma import uc_hedef_stres_karsilastir


def _csv_text(rows):
    if not rows:raise ValueError('Rapor boş')
    f=io.StringIO(newline='')
    w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return f.getvalue()


def _key(r):
    return (str(r['ilce']),str(r['guzergah']),str(r['trafik']),
            float(r['baslangic_soc']),float(r['sapma_yuzde']))


def onceki_oku(path):
    if path is None:return None,None
    p=Path(path)
    if not p.is_file():raise FileNotFoundError(p)
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or not {'p2_8_manifest.json','p2_8_zaman_soc_karsilastirma.csv'}.issubset(names):
            raise ValueError('P2.8 ZIP eksik veya tekrar eden dosya var')
        manifest=json.loads(z.read('p2_8_manifest.json'))
        for n,sha in manifest['sha256'].items():
            if hashlib.sha256(z.read(n)).hexdigest()!=sha:
                raise ValueError('P2.8 SHA256 başarısız: '+n)
        old=list(csv.DictReader(io.StringIO(z.read('p2_8_zaman_soc_karsilastirma.csv').decode('utf-8-sig'))))
    keyed={}
    for r in old:
        k=_key(r)
        if k in keyed:raise ValueError('P2.8 tekrarlı koşul')
        keyed[k]=r
    return keyed,hashlib.sha256(p.read_bytes()).hexdigest()


def gerçek_tarama(*,root=ROOT,adlar=('uskudar','kadikoy'),n_od=6,
                   trafikler=('serbest','orta','yogun'),soclar=(21.2,25.),rezerv=20.,sigma=30,
                   max_labels=50000,max_expansions=40000):
    from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
    from evroute.p2_4_entegrasyon import arac_olustur,trafik_senaryosu_grafi
    if n_od not in range(1,7) or not adlar or any(x not in ('uskudar','kadikoy') for x in adlar):
        raise ValueError('İlçe/n_od geçersiz')
    results=[]
    for ad in adlar:
        G=graf_ac(Path(root)/'data'/'processed'/f'{ad}_enerji_dem{sigma}.pkl')
        odler=ornek_odler(G,ana_bilesen_dugumleri(G),n=n_od)
        arac=arac_olustur('referans',50.)
        for trafik in trafikler:
            H=trafik_senaryosu_grafi(G,arac,trafik)
            for ad_od,s,t in odler:
                for soc in soclar:
                    r=uc_hedef_stres_karsilastir(H,s,t,kapasite_kwh=50.,
                        baslangic_soc=soc,rezerv_soc=rezerv,kutle_kg=arac.kutle_kg,
                        max_labels=max_labels,max_expansions=max_expansions)
                    for x in r['sonuclar']:
                        results.append({'ilce':ad,'guzergah':ad_od,'trafik':trafik,
                             'baslangic_soc':soc,'rezerv_soc':rezerv,'sigma_m':sigma,**x})
            print(f'P2.9 {ad}/{trafik}: {len(odler)*len(soclar)*3} kayıt',flush=True)
    return results


def karsilastir(rows,prev):
    if prev is None:return None
    if len(rows)!=len(prev):raise ValueError('P2.8 ve P2.9 koşul sayıları farklı')
    limits=[];faster=[];same=[];worse=[]
    for r in rows:
        k=_key(r)
        if k not in prev:raise ValueError('P2.8 raporuyla eşleşmeyen koşul: '+str(k))
        old=prev[k]
        if r['enerji_durum']!=old['enerji_durum']:
            raise ValueError('P2.8 enerji-optimum durumu değişmiş: '+str(k))
        a=r['hizli_durum'];b=old['hizli_durum']
        if b=='UYGUN' and a=='UYGUN':
            dif=float(r['hizli_dk'])-float(old['hizli_dk'])
            if abs(dif)>1e-6:
                raise ValueError('P2.8 kanıtlı hızlı optimumla süre uyuşmuyor: '+str(k)+f' ({dif})')
            same.append(k)
        elif b=='LIMIT_ASILDI':
            limits.append({'ilce':r['ilce'],'guzergah':r['guzergah'],'trafik':r['trafik'],
                           'baslangic_soc':r['baslangic_soc'],'sapma_yuzde':r['sapma_yuzde'],
                           'yeni_durum':a,'yeni_sure_dk':r['hizli_dk'],
                           'enerji_sure_dk':r['enerji_dk'],
                           'zaman_kazanci_dk':r['kazanilan_dakika'],
                           'kanit':r['hizli_kanit']})
        elif b=='ROTA_YOK' and a=='ROTA_YOK':
            same.append(k)
        elif a=='UYGUN' and b=='ROTA_YOK':
            faster.append(k) # Old code said no route: possible correctness regression.
        else:
            worse.append({'key':k,'onceki':b,'yeni':a})
    if worse or faster:
        raise ValueError('P2.8/P2.9 durum uyumsuzluğu: '+str((worse,faster))[:700])
    return {'eslesen_kosul':len(rows),'onceki_limit':len(limits),
            'limit_kosullari':limits,'onceki_optimumlarla_eslesen':len(same),
            'onceki_sha_dogrulandi':True}


def ozet(rows,check):
    gains=sorted(float(r['kazanilan_dakika']) for r in rows if r['kazanilan_dakika'] is not None)
    return {'kayit':len(rows),'temel_kosul':len(rows)//3,
        'hizli_uygun':sum(x['hizli_durum']=='UYGUN' for x in rows),
        'enerji_uygun':sum(x['enerji_durum']=='UYGUN' for x in rows),
        'limit_asildi':sum(x['hizli_durum']=='LIMIT_ASILDI' for x in rows),
        'rota_yok':sum(x['hizli_durum']=='ROTA_YOK' for x in rows),
        'zaman_kazanci_var':sum(x['kazanilan_dakika'] is not None and x['kazanilan_dakika']>1e-6 for x in rows),
        'medyan_zaman_kazanci_dk': (gains[len(gains)//2] if len(gains)%2 else
                                   (gains[len(gains)//2-1]+gains[len(gains)//2])/2) if gains else None,
        'max_zaman_kazanci_dk':max(gains) if gains else None,
        'kanit_dagilimi':dict(Counter(str(x['hizli_kanit']) for x in rows if x['hizli_durum']=='UYGUN')),
        'ilceler':{ad:{'kayit':len(sub),'hizli_uygun':sum(x['hizli_durum']=='UYGUN' for x in sub),
          'limit_asildi':sum(x['hizli_durum']=='LIMIT_ASILDI' for x in sub),
          'kazancli':sum(x['kazanilan_dakika'] is not None and x['kazanilan_dakika']>1e-6 for x in sub)}
          for ad in sorted({r['ilce'] for r in rows})
          for sub in [[x for x in rows if x['ilce']==ad]]},
        'p28_kontrol':check,
        'sinir':'Deneysel L1/Model A, düğüm-sonu SoC, şarjsız; en hızlı doğrulaması yalnız tamamlanan A* aramalarda. '
                'Gerçek trafik ve araç profilleriyle doğrulanmadı.'}


def calistir(*,root=ROOT,etiket='astar1',girdi=None,cikti=None,n_od=6,
             max_labels=50000,max_expansions=40000):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,35}',etiket):raise ValueError('Geçersiz etiket')
    root=Path(root)
    out=Path(cikti) if cikti else root/'reports'/f'p2_9_toplu_{etiket}_n{n_od}.zip'
    if out.exists():raise FileExistsError('Rapor dosyası mevcut: '+str(out))
    old,old_sha=onceki_oku(girdi)
    rows=gerçek_tarama(root=root,n_od=n_od,max_labels=max_labels,max_expansions=max_expansions)
    audit=karsilastir(rows,old)
    summary=ozet(rows,audit)
    summary['p28_kaynak_sha256']=old_sha
    payload={'p2_9_astar_karsilastirma.csv':_csv_text(rows),
        'p2_9_astar_ozet.json':json.dumps(summary,ensure_ascii=False,indent=2)+'\n'}
    payload['p2_9_manifest.json']=json.dumps({'sha256':{
        n:hashlib.sha256(raw.encode('utf8')).hexdigest() for n,raw in payload.items()},
        'model':'L1 deneysel / ters-Dijkstra zaman alt sınırı + doğrulanmış A* + SoC',
        'not':'LIMIT_ASILDI durumunda kanıtlanmış en hızlı iddiası yok.'},ensure_ascii=False,indent=2)+'\n'
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,raw in sorted(payload.items()):z.writestr(n,raw)
    print('P2.9:',summary['kayit'],'kayıt; A* uygun',summary['hizli_uygun'],
        'limit',summary['limit_asildi'],flush=True)
    print('TAMAMLANDI',out,flush=True)
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--etiket',default='astar1')
    ap.add_argument('--girdi',default=str(ROOT/'reports'/'p2_8_toplu_hiz1_n6.zip'))
    ap.add_argument('--cikti')
    ap.add_argument('--n-od',type=int,default=6)
    ap.add_argument('--max-labels',type=int,default=50000)
    ap.add_argument('--max-expansions',type=int,default=40000)
    a=ap.parse_args()
    calistir(etiket=a.etiket,girdi=a.girdi,cikti=a.cikti,n_od=a.n_od,
        max_labels=a.max_labels,max_expansions=a.max_expansions)
