"""P3.0 toplu SoC-Pareto, dengeli rota, %20 stres kontrolü ve P2.9 denetimi.

Varsayılan: 2 ilçe × 3 OD × 2 trafik × 2 SoC = 24 temel koşul.
Yalnızca tam Pareto bulunan koşullarda uç noktalar optimum olarak sunulur.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path:sys.path.insert(0,str(ROOT/'src'))

from evroute.p3_0_soc_pareto import soc_pareto_rotalari
from evroute.p2_7_robust_plan import enerji_stres_grafi
from evroute.soc_simulasyon import yol_soc_kontrolu


def _payload_csv(rows):
    if not rows:raise ValueError('Rapor boş olamaz')
    buffer=io.StringIO(newline='')
    writer=csv.DictWriter(buffer,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader();writer.writerows(rows)
    return buffer.getvalue()


def p29_referansi(yol):
    if yol is None:return {},None
    yol=Path(yol)
    with zipfile.ZipFile(yol) as z:
        names=z.namelist()
        required={'p2_9_astar_karsilastirma.csv','p2_9_astar_ozet.json','p2_9_manifest.json'}
        if len(names)!=len(set(names)) or not required.issubset(names):
            raise ValueError('P2.9 referans ZIP içeriği eksik/tekrarlı')
        manifest=json.loads(z.read('p2_9_manifest.json'))
        for n,h in manifest['sha256'].items():
            if hashlib.sha256(z.read(n)).hexdigest()!=h:raise ValueError('P2.9 SHA256 uyuşmazlığı: '+n)
        records=list(csv.DictReader(io.StringIO(z.read('p2_9_astar_karsilastirma.csv').decode('utf-8-sig'))))
    ref={}
    for item in records:
        key=(item['ilce'],item['guzergah'],item['trafik'],float(item['baslangic_soc']))
        if abs(float(item['sapma_yuzde']))>1e-9:continue
        if key in ref:raise ValueError('P2.9 benzersiz koşul ihlali')
        ref[key]=item
    return ref,hashlib.sha256(yol.read_bytes()).hexdigest()


def tek_kosul(G,s,t,*,ilce,guzergah,trafik,soc,rezerv,kapasite,
              max_labels=50000,max_expansions=40000,zaman_onceligi=0.5,ref=None):
    result=soc_pareto_rotalari(G,s,t,kapasite_kwh=kapasite,
        baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv,
        max_labels=max_labels,max_expansions=max_expansions,
        zaman_onceligi=zaman_onceligi)
    row={'ilce':ilce,'guzergah':guzergah,'trafik':trafik,'baslangic_soc':soc,
         'rezerv_soc':rezerv,'kapasite_kwh':kapasite,'durum':result['durum'],
         'pareto_adet':result['pareto_adet'],
         'uretilen_etiket':result['uretilen_etiket'],
         'genisleyen_etiket':result['genisleyen_etiket'],
         'hizli_dk':None,'hizli_varis_soc':None,
         'dengeli_dk':None,'dengeli_varis_soc':None,
         'ekonomik_dk':None,'ekonomik_varis_soc':None,
         'dengeli_stres20_uygun':None,'dengeli_stres20_min_marj_wh':None,
         'p29_hizli_eslesti':None,'p29_enerji_soc_eslesti':None}
    if result['durum']!='TAMAMLANDI':return row
    if not result['rotalar']:
        if ref and (ref['hizli_durum']=='UYGUN' or ref['enerji_durum']=='UYGUN'):
            raise AssertionError('P2.9 uygun rota bildirdi, P3.0 boş tam Pareto buldu')
        return row
    fast=result['en_hizli'];balanced=result['secim'];eco=result['en_ekonomik']
    row.update({'hizli_dk':fast['sure_dk'],
                'hizli_varis_soc':fast['varis_soc_yuzde'],
                'dengeli_dk':balanced['sure_dk'],
                'dengeli_varis_soc':balanced['varis_soc_yuzde'],
                'ekonomik_dk':eco['sure_dk'],
                'ekonomik_varis_soc':eco['varis_soc_yuzde']})
    if not (fast['sure_dk']<=balanced['sure_dk']+1e-7 and
            balanced['sure_dk']<=eco['sure_dk']+1e-7 and
            eco['varis_soc_yuzde']+1e-7>=balanced['varis_soc_yuzde']>=fast['varis_soc_yuzde']-1e-7):
        raise AssertionError('SoC-Pareto uç/denge sıralaması uyuşmuyor')
    H=enerji_stres_grafi(G,.2)
    control=yol_soc_kontrolu(H,balanced['yol'],
         kullanilabilir_kapasite_kwh=kapasite,
         baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv)
    row['dengeli_stres20_uygun']=control.durum=='UYGUN'
    row['dengeli_stres20_min_marj_wh']=((control.en_dusuk_soc_yuzde-rezerv)*kapasite*10.
        if control.durum=='UYGUN' else None)
    if ref is not None:
        if ref['enerji_durum']=='UYGUN':
            row['p29_enerji_soc_eslesti']=abs(float(ref['enerji_varis_soc'])-eco['varis_soc_yuzde'])<=1e-6
            if not row['p29_enerji_soc_eslesti']:
                raise AssertionError('Tam SoC-Pareto enerji ucu P2.9 ile uyuşmuyor')
        elif ref['enerji_durum']=='ROTA_YOK':
            raise AssertionError('P2.9 enerji-opt ROTA_YOK ama P3.0 uygun rota buldu')
        if ref['hizli_durum']=='UYGUN':
            row['p29_hizli_eslesti']=abs(float(ref['hizli_dk'])-fast['sure_dk'])<=1e-6
            if not row['p29_hizli_eslesti']:raise AssertionError('Tam Pareto süre ucu P2.9 optimumuyla uyuşmuyor')
        elif ref['hizli_durum']=='ROTA_YOK':
            raise AssertionError('P2.9 ROTA_YOK fakat SoC-Pareto uygun rota buldu')
    return row


def gercek_tarama(*,root=ROOT,n_od=3,adlar=('uskudar','kadikoy'),
                   trafikler=('serbest','orta'),soclar=(25.,100.),
                   sigma=30,rezerv=20.,kapasite=50.,
                   max_labels=50000,max_expansions=40000,
                   zaman_onceligi=.5,ref=None):
    from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
    from evroute.p2_4_entegrasyon import arac_olustur,trafik_senaryosu_grafi
    if not 1<=n_od<=6:raise ValueError('n_od 1..6 olmalı')
    rows=[]
    for ad in adlar:
        G=graf_ac(Path(root)/'data'/'processed'/f'{ad}_enerji_dem{sigma}.pkl')
        odler=ornek_odler(G,ana_bilesen_dugumleri(G),n=n_od)
        if len(odler)!=n_od:raise ValueError('OD sayısı yetersiz')
        for trafik in trafikler:
            H=trafik_senaryosu_grafi(G,arac_olustur('referans',kapasite),trafik)
            for label,s,t in odler:
                for soc in soclar:
                    old=ref.get((ad,label,trafik,float(soc))) if ref is not None else None
                    rows.append(tek_kosul(H,s,t,ilce=ad,guzergah=label,trafik=trafik,
                         soc=soc,rezerv=rezerv,kapasite=kapasite,
                         max_labels=max_labels,max_expansions=max_expansions,
                         zaman_onceligi=zaman_onceligi,ref=old))
            print(f'P3.0 {ad}/{trafik}: {len(odler)*len(soclar)} koşul',flush=True)
    return rows


def ozet(rows,*,ref_sha=None):
    complete=[r for r in rows if r['durum']=='TAMAMLANDI']
    feasible=[r for r in complete if r['pareto_adet'] and r['pareto_adet']>0]
    return {'toplam_kosul':len(rows),
        'tamamlanan':len(complete),
        'arama_limiti':sum(r['durum']=='LIMIT_ASILDI' for r in rows),
        'uygun_pareto':len(feasible),
        'uygun_yol_yok':len(complete)-len(feasible),
        'birden_cok_pareto':sum(r['pareto_adet']>1 for r in feasible),
        'denge_stres20_rezerv_koruyor':sum(r['dengeli_stres20_uygun'] is True for r in feasible),
        'p29_hizli_eslesen':sum(r['p29_hizli_eslesti'] is True for r in feasible),
        'p29_enerji_eslesen':sum(r['p29_enerji_soc_eslesti'] is True for r in feasible),
        'p29_kaynak_sha256':ref_sha,
        'ilceler':{ad:{'kosul':sum(r['ilce']==ad for r in rows),
                        'tamamlanan':sum(r['ilce']==ad and r['durum']=='TAMAMLANDI' for r in rows),
                        'limit':sum(r['ilce']==ad and r['durum']=='LIMIT_ASILDI' for r in rows)}
                  for ad in sorted(set(r['ilce'] for r in rows))},
        'sinir':'Yalnızca TAMAMLANDI durumunda tam süre/varış SoC Pareto iddiası. '
                'Model A, L1 varsayım, şarjsız düğüm-sonu SoC; %20 stres bilinen '
                'güzergâhı yeniden simüle eder, gerçek güvenilirlik ölçümü değildir.'}


def calistir(*,root=ROOT,etiket='pareto1',girdi=None,n_od=3,
             max_labels=50000,max_expansions=40000,
             cikti=None):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,35}',etiket):raise ValueError('Geçersiz etiket')
    root=Path(root)
    out=Path(cikti) if cikti else root/'reports'/f'p3_0_soc_pareto_{etiket}_n{n_od}.zip'
    if out.exists():raise FileExistsError('Rapor zaten mevcut: '+str(out))
    ref,sha=p29_referansi(girdi)
    rows=gercek_tarama(root=root,n_od=n_od,max_labels=max_labels,
        max_expansions=max_expansions,ref=ref)
    summary=ozet(rows,ref_sha=sha)
    payload={'p3_0_soc_pareto.csv':_payload_csv(rows),
             'p3_0_ozet.json':json.dumps(summary,ensure_ascii=False,indent=2)+'\n'}
    manifest={'sha256':{n:hashlib.sha256(x.encode('utf8')).hexdigest() for n,x in payload.items()},
              'model':'L1; SoC-yüzünden doyumlu, zaman/varış SoC Pareto',
              'sinir':'Arama limiti halinde eksik Pareto raporlanmaz'}
    payload['p3_0_manifest.json']=json.dumps(manifest,ensure_ascii=False,indent=2)+'\n'
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,raw in sorted(payload.items()):z.writestr(n,raw)
    print('P3.0 —',summary['toplam_kosul'],'koşul;',summary['uygun_pareto'],
          'tam Pareto uygun;',summary['arama_limiti'],'limit',flush=True)
    print('TAMAMLANDI',out,flush=True)
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--etiket',default='pareto1')
    ap.add_argument('--girdi',default=str(ROOT/'reports'/'p2_9_toplu_astar1_n6.zip'))
    ap.add_argument('--n-od',type=int,default=3)
    ap.add_argument('--max-labels',type=int,default=50000)
    ap.add_argument('--max-expansions',type=int,default=40000)
    ap.add_argument('--cikti')
    a=ap.parse_args()
    calistir(etiket=a.etiket,girdi=a.girdi,n_od=a.n_od,
        max_labels=a.max_labels,max_expansions=a.max_expansions,cikti=a.cikti)
