"""P2.5 toplu SoC, aday istasyon ve şarj eğrisi karşılaştırması.

Gerçek istasyon indirimi açıkça --osm-indir gerektirir. İstasyon CSV yoksa
sentetik istasyon deneyine geçer; raporda bu mutlaka görünür.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import zipfile
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path:sys.path.insert(0,str(ROOT/'src'))

from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
from evroute.p2_4_entegrasyon import (arac_olustur,trafik_senaryosu_grafi,TRAFIK,
                                    senaryo_grafi_od,istasyon_eslestir,osm_indir)
from evroute.p2_5_sarj_karar import (sarj_ve_direkt_karsilastir,sentetik_demo_istasyonu,
                                     sarj_suresi_dk,sarj_modeli_degistir)


def _bytes_json(obj):return (json.dumps(obj,ensure_ascii=False,indent=2,default=str)+'\n').encode('utf-8')


def _bytes_csv(rows):
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return out.getvalue().encode('utf-8-sig')


def calistir(root=ROOT,*,etiket='ilk',adlar=('uskudar','kadikoy'),n_od=6,
             osm_indirilsin=False,trafikler=('serbest','orta','yogun'),
             soclar=(21.2,25.0)):
    root=Path(root)
    if (not etiket.replace('_','').isalnum() or not 1<=len(etiket)<=32 or
        not 1<=n_od<=6 or not adlar or any(a not in ('uskudar','kadikoy') for a in adlar)
        or any(k not in TRAFIK for k in trafikler) or any(not 20<=s<=100 for s in soclar)):
        raise ValueError('Geçersiz toplu test ayarları')
    reports=root/'reports';reports.mkdir(parents=True,exist_ok=True)
    output=reports/f'p2_5_{etiket}_sonuclar.zip'
    if output.exists():raise FileExistsError(f'Üzerine yazmamak için işlem durdu: {output}')
    files={};ozet={'asama':'P2.5','zaman_utc':datetime.now(timezone.utc).isoformat(),
        'trafik':'SENTETIK','batarya':'L1_REFERANS_50KWH','sarj_modelleri':'SENARYO',
        'gercek_istasyon_dogrulandi':False,'ilceler':{}}
    for ad in adlar:
        print(f'P2.5 {ad}: başlangıç',flush=True)
        G=graf_ac(root/'data'/'processed'/f'{ad}_enerji_dem30.pkl')
        odler=ornek_odler(G,ana_bilesen_dugumleri(G),n=n_od)
        p=root/'data'/'charging'/f'{ad}_osm_sarj.csv'
        if osm_indirilsin and not p.exists():
            try:
                n=osm_indir(ad,p)
                print(f'  OSM adayı indirildi: {n}',flush=True)
            except Exception as exc:
                print(f'  OSM sorgusu başarısız; sentetik demoyla devam: {exc}',flush=True)
        adaylar=();snapshot={'dosya':str(p.relative_to(root)),'var':p.exists(),
                             'sha256':None,'kayit':0,'durumlar':{}}
        if p.exists():
            try:
                snapshot['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
                adaylar=istasyon_eslestir(G,p.read_text(encoding='utf-8-sig'))
                snapshot['kayit']=len(adaylar)
                snapshot['durumlar']=dict(Counter(a.durum for a in adaylar))
            except Exception as exc:
                snapshot['hata']=str(exc);adaylar=()
        rows=[]
        arac=arac_olustur('referans',50.)
        for trafik in trafikler:
            H=trafik_senaryosu_grafi(G,arac,trafik)
            for ad_od,s,t in odler:
                for soc in soclar:
                    temel=senaryo_grafi_od(H,s,t,arac,soc,20.)
                    if temel['durum']!='TAMAMLANDI':continue
                    if any(a.durum=='OSM_ADAYI_DOGRULANMAMIS' for a in adaylar):
                        stations=adaylar
                        tur='OSM_DOGRULANMAMIS_ADAY'
                    else:
                        fake=sentetik_demo_istasyonu(H,temel['eko']['yol'])
                        stations=(fake,) if fake else ()
                        tur='SENTETIK_DEMO'
                    temel_plan=sarj_ve_direkt_karsilastir(H,s,t,kapasite_kwh=50.,
                        soc=soc,rezerv=20.,kutle_kg=arac.kutle_kg,
                        istasyonlar=stations,baz_yol=temel['eko']['yol'],
                        model='sabit',azami_istasyon=3,
                        on_hesaplanmis_soc=temel['soc_opt'],
                        direkt_alternatifler=({'tur':'en_hizli','uygun':temel['hizli']['uygun'],
                                               'yol':temel['hizli']['yol'],
                                               'varis_soc_yuzde':temel['hizli']['varis_soc']},
                                              {'tur':'eko','uygun':temel['eko']['uygun'],
                                               'yol':temel['eko']['yol'],
                                               'varis_soc_yuzde':temel['eko']['varis_soc']}))
                    for model in ('sabit','kademeli'):
                        k=sarj_modeli_degistir(temel_plan,50.,model=model)
                        sec=k['secim']
                        rows.append({'ilce':ad,'guzergah':ad_od,'kaynak':s,'hedef':t,
                            'trafik':trafik,'soc':soc,'kapasite_kwh':50.,
                            'sarj_kaynagi':tur,'sarj_modeli':model,
                            'sarjsiz_uygun':k['direkt']['uygun'],
                            'sarjsiz_sure_dk':k['direkt']['sure_dk'],
                            'karar':k['durum'],'sarjli_aday_var':bool(sec),
                            'istasyon_kimligi':sec['istasyon'] if sec else '',
                            'istasyon_koridor_m':round(sec['koridor_mesafesi_m'],2) if sec else '',
                            'sarj_hedef_soc':round(sec['sarj_hedef_soc'],3) if sec else '',
                            'sarj_dk':round(sec['sarj_dakika'],4) if sec else '',
                            'sarjli_toplam_dk':round(sec['toplam_dakika'],4) if sec else '',
                            'sarjli_varis_soc':round(sec['hedefe_varis_soc'],4) if sec else ''})
                print(f'  {trafik} / {ad_od}: hesaplandı',flush=True)
        if not rows:raise RuntimeError(f'{ad}: sonuç satırı üretilemedi')
        files[f'p2_5_{ad}_{etiket}.csv']=_bytes_csv(rows)
        files[f'p2_5_{ad}_{etiket}_istasyon.json']=_bytes_json(snapshot)
        ozet['ilceler'][ad]={'satir':len(rows),'model_sayilari':dict(Counter(r['sarj_modeli'] for r in rows)),
            'sarjsiz_uygun':sum(r['sarjsiz_uygun'] for r in rows),
            'sarjli_aday_var':sum(r['sarjli_aday_var'] for r in rows),
            'yalniz_sarjli_aday':sum(r['karar']=='YALNIZ_SARJLI_ADAY' for r in rows),
            'istasyon_turu':dict(Counter(r['sarj_kaynagi'] for r in rows)),
            'snapshot':snapshot}
    files[f'p2_5_{etiket}_ozet.json']=_bytes_json(ozet)
    files[f'p2_5_{etiket}_manifest.json']=_bytes_json({
        'sha256':{k:hashlib.sha256(b).hexdigest() for k,b in files.items()},
        'not':'İstasyonun gerçek müsaitliği bilinmiyor. Sentetik istasyon gerçeği temsil etmez.'})
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for k,b in sorted(files.items()):z.writestr(k,b)
    print('TAMAMLANDI',output,flush=True)
    return output


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--etiket',default='ilk')
    parser.add_argument('--n-od',type=int,default=6)
    parser.add_argument('--osm-indir',action='store_true')
    a=parser.parse_args()
    calistir(etiket=a.etiket,n_od=a.n_od,osm_indirilsin=a.osm_indir)


if __name__=='__main__':main()
