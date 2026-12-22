"""P2.3 iki ilçe toplu şarjsız SoC/kapasite deneyleri + SENTETIK şarj doğrulaması.

   python -u scripts/p2_3_batarya_kapasite_soc_deneyi.py --etiket toplu1
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import networkx as nx

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))

from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
from evroute.p2_3_kapasite_senaryolari import soc_kapasite_taramasi,ozetle,kapasite_kayitlari
from evroute.p2_3_sarj_prototip import SarjIstasyonu,tek_durak_sarj_planla


def sarj_sentetik_ornek():
    G=nx.DiGraph()
    for i in range(3): G.add_node(i,yukseklik_m=0.)
    G.add_edge(0,1,batarya_j=350.*3600,sure_s=60.)
    G.add_edge(1,2,batarya_j=350.*3600,sure_s=60.)
    res=tek_durak_sarj_planla(G,0,2,
        istasyonlar=[SarjIstasyonu('SENTETIK_SARJ_1',1,50.,kaynak='TAMAMEN_SENTETIK')],
        kapasite_kwh=50.,baslangic_soc=21.,rezerv_soc=20.,kutle_kg=1800.,
        hedef_soclar=(21.,22.,25.,30.,40.,60.,80.,100.))
    if res['durum']!='ADAY_PLAN':raise AssertionError('Sentetik şarj demosu çalışmadı')
    return {'tur':'YALNIZCA_SENTETIK_DEMO','sonuc':res,
      'uyari':'Bu istasyon gerçekte yoktur. İlçe sonuçlarına karıştırmayın.'}


def dosya_sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def calistir(root:Path,etiket:str,n_od:int=6,soclar=(21.2,25.,50.,100.),rezerv=20.,adlar=('uskudar','kadikoy')):
    root=Path(root);output_dir=root/'reports';output_dir.mkdir(parents=True,exist_ok=True)
    zip_path=output_dir/f'p2_3_iki_ilce_{etiket}_n{n_od}.zip'
    if zip_path.exists():raise FileExistsError(zip_path)
    paths=[];ozetler={}
    for ilce in adlar:
        stem=f'p2_3_{ilce}_{etiket}_n{n_od}'
        csvpath=output_dir/f'{stem}_sonuc.csv'
        jsonpath=output_dir/f'{stem}_ozet.json'
        if csvpath.exists() and jsonpath.exists():
            try:
                onceki=json.loads(jsonpath.read_text(encoding='utf-8'))
                if (onceki.get('ilce')==ilce and onceki.get('n_kayit')==
                    n_od*len(kapasite_kayitlari())*len(soclar) and
                    onceki['sonuc_sha256']==dosya_sha(csvpath)):
                    print(f'ATLANDI (SHA256 doğrulandı): {ilce}',flush=True)
                    ozetler[ilce]=onceki; paths.extend((csvpath,jsonpath))
                    continue
            except (KeyError,ValueError,OSError,TypeError):
                pass
        if csvpath.exists() or jsonpath.exists():
            raise FileExistsError(f'Eksik/uyuşmayan mevcut rapor; yeni etiket seçin: {stem}')
        G=graf_ac(root/'data'/'processed'/f'{ilce}_enerji_dem30.pkl')
        odler=ornek_odler(G,ana_bilesen_dugumleri(G),n=n_od)
        if len(odler)!=n_od:raise ValueError('Örneklem boyu istenenden farklı')
        print(f'ÇALIŞIYOR: {ilce}, {n_od} OD x 6 kapasite x {len(soclar)} SoC',flush=True)
        rows=soc_kapasite_taramasi(G,odler,soclar,rezerv)
        if len(rows)!=n_od*len(kapasite_kayitlari())*len(soclar):
            raise AssertionError('Eksik SoC kaydı')
        # JSON/CSV çiftinin doğru sürüm olması için her dosyayı yalnız bir kez yazarız.
        with csvpath.open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        report=ozetle(rows)
        report.update(asama='P2.3',ilce=ilce,dem_sigma=30,kapasite_bilgisi='HİPOTETİK / ÜRETİCİ VERİSİ DEĞİL',
                      odler=[a for a,_,_ in odler],soclar=list(soclar),rezerv=rezerv,
                      sonuc_sha256=dosya_sha(csvpath))
        jsonpath.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        ozetler[ilce]=report;paths.extend((csvpath,jsonpath))
        print(f"  TAMAMLANDI {ilce}: {len(rows)} senaryo, "
              f"uygun {sum(r['soc_opt_durum']=='UYGUN' for r in rows)}",flush=True)
    demo=output_dir/f'p2_3_sarj_sentetik_{etiket}.json'
    if demo.exists():
        if json.loads(demo.read_text(encoding='utf-8')).get('tur')!='YALNIZCA_SENTETIK_DEMO':
            raise FileExistsError('Mevcut demo raporu uyuşmuyor')
    else:
        demo.write_text(json.dumps(sarj_sentetik_ornek(),ensure_ascii=False,indent=2),encoding='utf-8')
    paths.append(demo)
    report_path=output_dir/f'p2_3_iki_ilce_{etiket}_n{n_od}_rapor.md'
    if report_path.exists(): raise FileExistsError(report_path)
    lines=['# P2.3 — SoC ve senaryo kapasiteleri',
      '', '> Togg/Tesla kullanılabilir batarya kapasiteleri **hipotetik deney seçenekleridir**. '+
      'Bu rapor gerçek araç tüketimi veya şarj istasyonu listesi değildir.', '',
      '| İlçe | Koşul | Uygun SoC rotası | Temel eko yol uygun |','|---|---:|---:|---:|']
    for city,r in ozetler.items():
        groups=r['gruplar'];n=sum(g['n_od'] for g in groups)
        lines.append(f"| {city} | {n} | {sum(g['soc_opt_uygun'] for g in groups)} | "
                     f"{sum(g['temel_eko_uygun'] for g in groups)} |")
    lines+=['','## Kısıtlar', '- Araç kütleleri katalog senaryosudur; CdA, Crr, verimler ortak L1.',
           '- Referans 50 kWh varsayımdır; Togg 70/80 kWh ve Tesla 55/65 kWh varsayımları gerçek değer değildir.',
           '- Hesaplamalar şarjsız ve kenar sonu SoC kısıtlıdır.',
           '- `p2_3_sarj_sentetik_*.json` dosyasındaki istasyon gerçekte yoktur; yalnız testtir.',
           '- Şarj durakları için gerçek koordinat, soket uyumluluğu, müsaitlik ve güç eğrisi daha sonra doğrulanmalıdır.',
           '- Bu deneylerin SoC yüzde değerleri farklı batarya kapasitesi senaryolarında doğrudan araç verimliliği kıyası değildir.', '']
    report_path.write_text('\n'.join(lines),encoding='utf-8');paths.append(report_path)
    with zipfile.ZipFile(zip_path,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in paths:z.write(p,arcname=p.name)
    print('TAMAMLANDI — TEK ZIP:',zip_path,flush=True)
    return zip_path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--etiket',required=True)
    p.add_argument('--n-od',type=int,choices=(1,2,3,4,5,6),default=6)
    p.add_argument('--soclar',type=float,nargs='+',default=[21.2,25.,50.,100.])
    p.add_argument('--rezerv',type=float,default=20.)
    a=p.parse_args()
    if not a.etiket or not a.etiket.replace('_','').isalnum() or len(set(a.soclar))!=len(a.soclar):
        p.error('Etiket veya SoC seviyeleri geçersiz')
    calistir(ROOT,a.etiket,a.n_od,tuple(a.soclar),a.rezerv)

if __name__=='__main__':main()
