"""P2.8: İki ilçede SoC kısıtlı en hızlı rota + enerji-optimum yol karşılaştırması.

Örnek:
 python -u scripts/p2_8_soc_kisitli_en_hizli_rota_deneyi.py --etiket hiz1 --girdi reports/p2_7_toplu_robust1_n6.zip
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path:sys.path.insert(0,str(ROOT/'src'))
from evroute.p2_8_karsilastirma import iki_hedef_stres_karsilastir


def _csv(rows):
    if not rows:raise ValueError('Boş sonuç tablosu')
    b=io.StringIO(newline='');w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return b.getvalue()


def _p27_kaynak(p):
    if p is None:return None,None
    p=Path(p)
    if not p.is_file():raise FileNotFoundError(p)
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or not {'p2_7_manifest.json','p2_7_robust_yeniden_rota.csv'}.issubset(names):
            raise ValueError('P2.7 kaynak rapor eksik/tekrarlı')
        manifest=json.loads(z.read('p2_7_manifest.json'))
        for n,sha in manifest['sha256'].items():
            if hashlib.sha256(z.read(n)).hexdigest()!=sha:raise ValueError('P2.7 bütünlük kontrolü başarısız: '+n)
        rows=list(csv.DictReader(io.StringIO(z.read('p2_7_robust_yeniden_rota.csv').decode('utf-8-sig'))))
    keyed={}
    for r in rows:
        key=(r['ilce'],r['guzergah'],r['trafik'],float(r['baslangic_soc']),float(r['sapma_yuzde']))
        if key in keyed:raise ValueError('P2.7 tekrar eden koşul')
        keyed[key]=r
    return keyed,hashlib.sha256(p.read_bytes()).hexdigest()


def gercek_tarama(*,root=ROOT,adlar=('uskudar','kadikoy'),n_od=6,
                  trafikler=('serbest','orta','yogun'),soclar=(21.2,25.),rezerv=20.,sigma=30,
                  max_labels=50000,max_expansions=40000):
    from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
    from evroute.p2_4_entegrasyon import arac_olustur,trafik_senaryosu_grafi
    if n_od not in range(1,7) or not adlar or any(x not in ('uskudar','kadikoy') for x in adlar):
        raise ValueError('ilçe/n-od geçersiz')
    rows=[]
    for ad in adlar:
        G=graf_ac(Path(root)/'data'/'processed'/f'{ad}_enerji_dem{sigma}.pkl')
        odler=ornek_odler(G,ana_bilesen_dugumleri(G),n=n_od)
        arac=arac_olustur('referans',50.)
        for trafik in trafikler:
            H=trafik_senaryosu_grafi(G,arac,trafik)
            for adi,s,t in odler:
                for soc in soclar:
                    r=iki_hedef_stres_karsilastir(H,s,t,kapasite_kwh=50.,baslangic_soc=soc,
                        rezerv_soc=rezerv,kutle_kg=arac.kutle_kg,
                        max_labels=max_labels,max_expansions=max_expansions)
                    for x in r['sonuclar']:
                        rows.append({'ilce':ad,'guzergah':adi,'trafik':trafik,
                                     'baslangic_soc':soc,'rezerv_soc':rezerv,'sigma_m':sigma,**x})
            print(f'P2.8 {ad} / {trafik}: {len(odler)*len(soclar)} OD-SoC / 3 stres',flush=True)
    return rows


def _kaynak_dogrula(rows,old):
    if old is None:return None
    for x in rows:
        k=(x['ilce'],x['guzergah'],x['trafik'],float(x['baslangic_soc']),float(x['sapma_yuzde']))
        if k not in old:raise ValueError('P2.7 raporuyla eşleşmeyen koşul: '+str(k))
        expected=old[k]['yeniden_opt_uygun']=='True'
        if (x['enerji_durum']=='UYGUN')!=expected:
            raise ValueError('P2.7 enerji-optimum sonucu uyumsuz: '+str(k))
    return {'dogrulanan_kayit':len(rows),'p27_enerji_sonuclari':'ESLESTI'}


def ozet_uret(rows):
    valid=[r for r in rows if r['hizli_durum']=='UYGUN' and r['enerji_durum']=='UYGUN']
    gains=sorted(float(r['kazanilan_dakika']) for r in valid)
    summary={'kayit':len(rows), 'temel_kosul':len(rows)//3,
      'hizli_uygun':sum(r['hizli_durum']=='UYGUN' for r in rows),
      'enerji_uygun':sum(r['enerji_durum']=='UYGUN' for r in rows),
      'limit_asildi':sum(r['hizli_durum']=='LIMIT_ASILDI' for r in rows),
      'rota_yok':sum(r['hizli_durum']=='ROTA_YOK' for r in rows),
      'zaman_kazanci_var':sum(r['kazanilan_dakika'] is not None and r['kazanilan_dakika']>1e-6 for r in rows),
      'medyan_zaman_kazanci_dk':(gains[len(gains)//2] if len(gains)%2 else (gains[len(gains)//2-1]+gains[len(gains)//2])/2) if gains else None,
      'max_zaman_kazanci_dk':max(gains) if gains else None,
      'ilceler':{},
      'sinir':'Referans L1, düğüm sonu SoC; stres senaryo bilgisi önceden biliniyor. Küresel şarjlı süre optimumu değil. Limit aşımı ROTA_YOK değildir.'}
    for ad in sorted({x['ilce'] for x in rows}):
        sub=[x for x in rows if x['ilce']==ad]
        summary['ilceler'][ad]={
            'kayit':len(sub),
            'hizli_uygun':sum(x['hizli_durum']=='UYGUN' for x in sub),
            'limit_asildi':sum(x['hizli_durum']=='LIMIT_ASILDI' for x in sub),
            'kazancli':sum(x['kazanilan_dakika'] is not None and x['kazanilan_dakika']>1e-6 for x in sub)}
    return summary


def calistir(*,root=ROOT,etiket='hiz1',girdi=None,cikti=None,n_od=6,
             max_labels=50000,max_expansions=40000):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,35}',etiket):raise ValueError('Etiket geçersiz')
    root=Path(root)
    out=Path(cikti) if cikti else root/'reports'/f'p2_8_toplu_{etiket}_n{n_od}.zip'
    if out.exists():raise FileExistsError(f'Rapor zaten var: {out}')
    source,src_sha=_p27_kaynak(girdi)
    rows=gercek_tarama(root=root,n_od=n_od,max_labels=max_labels,max_expansions=max_expansions)
    check=_kaynak_dogrula(rows,source)
    summary=ozet_uret(rows)
    summary.update({'p27_kontrol':check,'p27_kaynak_sha256':src_sha})
    payload={'p2_8_zaman_soc_karsilastirma.csv':_csv(rows),
             'p2_8_zaman_soc_ozet.json':json.dumps(summary,ensure_ascii=False,indent=2)+'\n'}
    payload['p2_8_manifest.json']=json.dumps({'sha256':{
        n:hashlib.sha256(raw.encode('utf-8')).hexdigest() for n,raw in payload.items()},
        'model':'L1 deneysel, düğüm sonu SoC, şarjsız; stress deterministik',
        'not':'Bütçe aşılırsa optimumluk veya yokluk kanıtlanmış sayılmaz'},ensure_ascii=False,indent=2)+'\n'
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,raw in sorted(payload.items()):z.writestr(n,raw)
    print('P2.8:',summary['kayit'],'kayıt, zaman kazancı olan',summary['zaman_kazanci_var'],
          'limit aşılan',summary['limit_asildi'])
    print('TAMAMLANDI',out)
    return out

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--etiket',default='hiz1')
    a.add_argument('--girdi',default=str(ROOT/'reports'/'p2_7_toplu_robust1_n6.zip'))
    a.add_argument('--cikti')
    a.add_argument('--n-od',type=int,default=6)
    a.add_argument('--max-labels',type=int,default=50000)
    a.add_argument('--max-expansions',type=int,default=40000)
    q=a.parse_args()
    calistir(etiket=q.etiket,girdi=q.girdi,cikti=q.cikti,n_od=q.n_od,
        max_labels=q.max_labels,max_expansions=q.max_expansions)
