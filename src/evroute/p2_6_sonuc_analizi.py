"""P2.6: P2.5 ZIP deneyinin model tekrarlarını tekilleştiren veri kalite raporu.

Girdi ZIP'teki SHA256, CSV satırları ve eşlenmiş şarj modelleri doğrulanır.
Bu, gerçek istasyon / şarj uygunluğu doğrulaması değildir.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

KIMLIK=('ilce','guzergah','kaynak','hedef','trafik','soc','kapasite_kwh')


def rapor_ozeti(girdi):
    girdi=Path(girdi)
    with ZipFile(girdi) as z:
        names=set(z.namelist())
        if len(names)!=len(z.namelist()):
            raise ValueError('ZIP içinde aynı dosyanın tekrarı var')
        mans=[n for n in names if n.endswith('_manifest.json')]
        if len(mans)!=1:raise ValueError('Tam bir P2.5 manifest bekleniyor')
        manifest=json.loads(z.read(mans[0]))
        for ad,ozet in manifest.get('sha256',{}).items():
            if ad not in names or hashlib.sha256(z.read(ad)).hexdigest()!=ozet:
                raise ValueError('Eksik/değişmiş rapor dosyası: '+ad)
        csvler=sorted(n for n in names if n.startswith('p2_5_') and n.endswith('.csv'))
        if not csvler:raise ValueError('P2.5 sonuç CSV bulunamadı')
        rows=[]
        for n in csvler:
            current=list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
            if not current:raise ValueError('Boş CSV: '+n)
            rows.extend(current)
        ana={}
        for row in rows:
            if any(k not in row for k in KIMLIK):raise ValueError('Senaryo anahtarı eksik')
            k=tuple(row[x] for x in KIMLIK)
            model=row['sarj_modeli']
            ana.setdefault(k,{})
            if model in ana[k]:raise ValueError('Aynı senaryo/model tekrarlanmış')
            ana[k][model]=row
        for k,r in ana.items():
            if set(r)!={'sabit','kademeli'}:
                raise ValueError('Eşleştirilmemiş şarj model çiftleri var: '+str(k))
            a,b=r['sabit'],r['kademeli']
            if (a['sarjsiz_uygun'],a['sarj_kaynagi']) != (b['sarjsiz_uygun'],b['sarj_kaynagi']):
                raise ValueError('Şarj modelinden bağımsız alanlar uyuşmuyor')
        karar=Counter(v['kademeli']['karar'] for v in ana.values())
        ilceler={}
        for k,v in ana.items():
            ad=k[0];ilceler.setdefault(ad,Counter())[v['kademeli']['karar']]+=1
        fark=[]
        for k,v in ana.items():
            a,b=v['sabit'],v['kademeli']
            if a['sarjli_aday_var']=='True' and b['sarjli_aday_var']=='True':
                t0=float(a['sarjli_toplam_dk']);t1=float(b['sarjli_toplam_dk'])
                fark.append({'ilce':k[0],'guzergah':k[1],'trafik':k[4],
                    'soc':float(k[5]),'sabit_dk':t0,'kademeli_dk':t1,
                    'fark_dk':round(t1-t0,6)})
        return {'kaynak':girdi.name,'sha256':hashlib.sha256(girdi.read_bytes()).hexdigest(),
            'kayit_sayisi':len(rows),'benzersiz_senaryo':len(ana),
            'model_cifti_tam':True,'kararlar':dict(karar),
            'ilceler':{ad:dict(v) for ad,v in sorted(ilceler.items())},
            'iki_modelde_aday_bulunan_senaryo':len(fark),
            'model_suresi_farkli_senaryo':sum(abs(x['fark_dk'])>1e-5 for x in fark),
            'en_yuksek_kademeli_ek_dk':max((x['fark_dk'] for x in fark),default=None),
            'model_farklari':fark,
            'sinirlar':'Trafik/şarj eğrisi sentetik; kullanılan istasyonlar OSM onaylı gerçek istasyon değildir.'}


def sarj_esikleri_deneyi(kapasite_kwh=50.,guc_kw=75.,baglanti_dk=4.):
    from evroute.p2_5_sarj_karar import sarj_suresi_dk
    return [{'baslangic_soc':a,'hedef_soc':b,
             'sabit_dk':round(sarj_suresi_dk(kapasite_kwh,a,b,guc_kw,model='sabit',baglanti_dk=baglanti_dk),4),
             'kademeli_dk':round(sarj_suresi_dk(kapasite_kwh,a,b,guc_kw,model='kademeli',baglanti_dk=baglanti_dk),4)}
            for a,b in [(20.,40.),(40.,70.),(70.,90.),(10.,100.)]]
