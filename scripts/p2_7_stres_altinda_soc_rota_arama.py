"""P2.7: iki ilcede stres altinda SoC rotasini yeniden optimize et.

Ornek:
 python -u scripts/p2_7_stres_altinda_soc_rota_arama.py --etiket robust1 --girdi reports/p2_6_toplu_kalite_ve_stres.zip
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

from evroute.p2_7_robust_plan import stres_altinda_yeniden_rota,istasyon_csv_kalite


def _csv(rows):
    if not rows:raise ValueError('Bos tablo')
    buf=io.StringIO(newline='');w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return buf.getvalue()


def _kaynak_kontrol(p):
    """Mevcut P2.6 stres raporunun okunabilir/butun kaynak oldugunu kontrol et."""
    if p is None:return None,None
    p=Path(p)
    if not p.is_file():raise FileNotFoundError(p)
    with zipfile.ZipFile(p) as z:
        name='p2_6_gercek_graf_soc_stres.csv'
        names=z.namelist()
        if len(names)!=len(set(names)) or name not in names:
            raise ValueError('P2.6 ZIP eksik/tekrarli dosya')
        old=list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
    bykey={}
    for r in old:
        key=(r['ilce'],r['guzergah'],r['trafik'],float(r['baslangic_soc']))
        if key in bykey:raise ValueError('P2.6 tekrarli kosul')
        bykey[key]=r
    return bykey,hashlib.sha256(p.read_bytes()).hexdigest()


def _bool(s):
    if s in (True,'True','true','1'):return True
    if s in (False,'False','false','0'):return False
    if s in ('',None):return None
    raise ValueError('Gecersiz boolean: '+str(s))


def _karsilastir_p26(all_rows,source,n_od=6):
    if source is None:return None
    # Kaynagin tam alt kumesi olmali; n_od<6 durumunda kaynak 6 OD'yi de icerir.
    per={}
    for row in all_rows:
        key=(row['ilce'],row['guzergah'],row['trafik'],row['baslangic_soc'])
        if key not in source:raise ValueError('P2.6 kaynak grafi ile OD uyusmuyor: '+str(key))
        old=source[key]
        if row['sapma_yuzde']==0:
            per[key]=row['nominal_uygun']
            if _bool(old['opt_uygun'])!=row['nominal_uygun']:
                raise ValueError('P2.6 nominal dogrulama uyusmazligi: '+str(key))
        elif row['nominal_uygun']:
            col='stres10_uygun' if row['sapma_yuzde']==10 else 'stres20_uygun'
            if _bool(old[col])!=row['nominal_yol_streste_uygun']:
                raise ValueError('P2.6 sabit yol stres sonucu uyusmuyor: '+str(key))
    return {'eslesen_kosul':len(per),'kaynak_karsilastirma':'GECTI'}


def gercek_tarama(*,root=ROOT,adlar=('uskudar','kadikoy'),n_od=6,
                    trafikler=('serbest','orta','yogun'),soclar=(21.2,25.),rezerv=20.,sigma=30):
    from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
    from evroute.p2_4_entegrasyon import arac_olustur,trafik_senaryosu_grafi
    from evroute.p2_1_soc_rota import soc_en_iyi_rota
    if not 1<=n_od<=6 or not adlar or any(x not in ('uskudar','kadikoy') for x in adlar):
        raise ValueError('Ilce/n-od gecersiz')
    rows=[]
    for ad in adlar:
        p=Path(root)/'data'/'processed'/f'{ad}_enerji_dem{sigma}.pkl'
        G=graf_ac(p)
        odler=ornek_odler(G,ana_bilesen_dugumleri(G),n=n_od)
        arac=arac_olustur('referans',50.)
        for trafik in trafikler:
            H=trafik_senaryosu_grafi(G,arac,trafik)
            for adi,s,t in odler:
                for soc in soclar:
                    nominal=soc_en_iyi_rota(H,s,t,kapasite_kwh=50.,
                        baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv,
                        kutle_kg=arac.kutle_kg)
                    r=stres_altinda_yeniden_rota(H,s,t,kapasite_kwh=50.,
                        baslangic_soc=soc,rezerv_soc=rezerv,kutle_kg=arac.kutle_kg,
                        nominal_sonuc=nominal)
                    for x in r['sonuclar']:
                        rows.append({'ilce':ad,'guzergah':adi,'trafik':trafik,
                            'baslangic_soc':soc,'rezerv_soc':rezerv,'sigma_m':sigma,
                            **x})
            print(f'P2.7 {ad} / {trafik}: {len(odler)*len(soclar)} OD-SoC / 3 stres',flush=True)
    ozet={'od_soc_kosulu':len(rows)//3,'stres_kaydi':len(rows),
          'nominal_uygun':sum(x['yeniden_opt_uygun'] for x in rows if x['sapma_yuzde']==0),
          'stres10_yeniden_uygun':sum(x['yeniden_opt_uygun'] for x in rows if x['sapma_yuzde']==10),
          'stres20_yeniden_uygun':sum(x['yeniden_opt_uygun'] for x in rows if x['sapma_yuzde']==20),
          'stres10_sabit_yol_uygun':sum(x['nominal_yol_streste_uygun'] is True for x in rows if x['sapma_yuzde']==10),
          'stres20_sabit_yol_uygun':sum(x['nominal_yol_streste_uygun'] is True for x in rows if x['sapma_yuzde']==20),
          'stres10_kurtarilan':sum(x['yeniden_yol_kurtardi'] for x in rows if x['sapma_yuzde']==10),
          'stres20_kurtarilan':sum(x['yeniden_yol_kurtardi'] for x in rows if x['sapma_yuzde']==20),
          'yol_degisen_stres20':sum(x['nominal_yoldan_farkli'] is True for x in rows if x['sapma_yuzde']==20),
          'uyari':'Yuzde sapmalar kalibre edilmis belirsizlik degil. Yeniden rota sonucu senaryo-bilgili, '
                  'sadece enerji-optimal ve dugum sonu SoC kısıtlı; gerçek şarjli ulaşılabilirlik degil.'}
    for ad in adlar:
        sub=[x for x in rows if x['ilce']==ad]
        ozet.setdefault('ilceler',{})[ad]={
            'od_soc_kosulu':len(sub)//3,
            'nominal_uygun':sum(x['yeniden_opt_uygun'] for x in sub if x['sapma_yuzde']==0),
            'stres20_sabit_uygun':sum(x['nominal_yol_streste_uygun'] is True for x in sub if x['sapma_yuzde']==20),
            'stres20_yeniden_uygun':sum(x['yeniden_opt_uygun'] for x in sub if x['sapma_yuzde']==20),
            'stres20_kurtarilan':sum(x['yeniden_yol_kurtardi'] for x in sub if x['sapma_yuzde']==20)}
    return rows,ozet


def calistir(*,root=ROOT,etiket='robust1',girdi=None,cikti=None,n_od=6):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,35}',etiket):raise ValueError('Gecersiz etiket')
    root=Path(root)
    out=Path(cikti) if cikti else root/'reports'/f'p2_7_toplu_{etiket}_n{n_od}.zip'
    if out.exists():raise FileExistsError(f'Cikti zaten var: {out}')
    source,hash_in=_kaynak_kontrol(girdi)
    rows,ozet=gercek_tarama(root=root,n_od=n_od)
    kontrol=_karsilastir_p26(rows,source,n_od=n_od)
    ozet.update({'kaynak_p26_sha256':hash_in,'p26_kontrol':kontrol})
    audits=[]
    for ad in ('uskudar','kadikoy'):
        c=root/'data'/'charging'/f'{ad}_osm_sarj.csv'
        if c.is_file():
            quality=istasyon_csv_kalite(c.read_text(encoding='utf-8-sig'))
            audits.append({'ilce':ad,'dosya':str(c.relative_to(root)),**quality})
        else:
            audits.append({'ilce':ad,'dosya':None,'kayit':0,
                'uyari':'OSM snapshot yok; gercek istasyon adaylari bu deneyde dogrulanmadi.'})
    ozet['istasyon_snapshot'] = audits
    payload={'p2_7_robust_yeniden_rota.csv':_csv(rows),
             'p2_7_robust_ozet.json':json.dumps(ozet,ensure_ascii=False,indent=2)+'\n'}
    payload['p2_7_manifest.json']=json.dumps({'sha256':{
        n:hashlib.sha256(v.encode('utf8')).hexdigest() for n,v in payload.items()},
        'yontem':'P2.6 sabit yol stresine karsilik stres altinda yeniden SoC-optimum rota',
        'baslangic_arac':'50 kWh L1 referans; gercek Togg/Tesla kalibrasyonu degil'},ensure_ascii=False,indent=2)+'\n'
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,raw in sorted(payload.items()):z.writestr(name,raw)
    print('P2.7 —',ozet['od_soc_kosulu'],'kosul,',ozet['stres_kaydi'],'stres kaydi')
    print('Nominal:',ozet['nominal_uygun'],'Stres20 sabit:',ozet['stres20_sabit_yol_uygun'],
          'Stres20 yeniden:',ozet['stres20_yeniden_uygun'], 'Kurtarilan:',ozet['stres20_kurtarilan'])
    print('TAMAMLANDI',out)
    return out

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--girdi',default=str(ROOT/'reports'/'p2_6_toplu_kalite_ve_stres.zip'))
    a.add_argument('--etiket',default='robust1')
    a.add_argument('--cikti')
    a.add_argument('--n-od',type=int,default=6)
    q=a.parse_args()
    calistir(etiket=q.etiket,girdi=q.girdi,cikti=q.cikti,n_od=q.n_od)
