"""P2.4: Üsküdar/Kadıköy trafik×araç×SoC deneyleri, OSM istasyon adayları, ZIP.

Çalıştır: python -u scripts/p2_4_trafik_soc_sarj_deneyi.py --etiket toplu1
İsteğe bağlı (Overpass/ağ): --osm-indir
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
import zipfile
from collections import Counter
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path:sys.path.insert(0,str(ROOT/'src'))

from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
from evroute.p2_4_entegrasyon import (KAPASITELER,TRAFIK,arac_olustur,
    trafik_senaryosu_grafi,senaryo_grafi_od,istasyon_eslestir,
    tek_durak_gercek_aday,osm_indir)

ADLAR=('uskudar','kadikoy')


def _csv_bytes(rows):
    import io
    out=io.StringIO(newline='')
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode('utf-8-sig')


def _json_bytes(d):return (json.dumps(d,ensure_ascii=False,indent=2,default=str)+'\n').encode('utf-8')


def calistir(root=ROOT,*,etiket='toplu1',n_od=6,adlar=ADLAR,
             soclar=(21.2,100.),rezerv=20.,osm_indir=False):
    root=Path(root)
    if (not etiket.replace('_','').isalnum() or not 1<=len(etiket)<=40 or
            not 1<=n_od<=6 or not all(rezerv<=s<=100 for s in soclar) or
            len(set(soclar))!=len(soclar) or any(a not in ADLAR for a in adlar)):
        raise ValueError('Geçersiz parametre')
    reports=root/'reports';reports.mkdir(exist_ok=True,parents=True)
    output=reports/f'p2_4_iki_ilce_{etiket}_n{n_od}.zip'
    if output.exists():raise FileExistsError(f'Bu etiketle rapor var: {output}')
    archive={}
    genel={'asama':'P2.4','uretim_utc':datetime.now(timezone.utc).isoformat(),
          'trafik':'TAMAMEN_SENTETIK_HIZ_CARPANI','araç_enerjisi':'L1_ORTAK_FIZIK_KUTLE_FARKLI',
          'kullanilabilir_batarya':'TAMAMEN_HIPOTETIK_SENARYO',
          'istasyon':'OSM_SNAPSHOT_VARSAYILAN_YOKSA_ATLANDI',
          'gercek_zamanli_trafik':False,'gercek_zamanli_istasyon':False,'ilceler':{}}
    for ad in adlar:
        print(f'P2.4 {ad}: enerji grafı açılıyor...',flush=True)
        G=graf_ac(root/'data'/'processed'/f'{ad}_enerji_dem30.pkl')
        scc=ana_bilesen_dugumleri(G)
        odler=ornek_odler(G,scc,n=n_od)
        records=[]
        for arac_kod in KAPASITELER:
            kapasite=KAPASITELER[arac_kod][0]
            arac=arac_olustur(arac_kod,kapasite)
            for trafik in TRAFIK:
                H=trafik_senaryosu_grafi(G,arac,trafik)
                for od,s,t in odler:
                    for soc in soclar:
                        r=senaryo_grafi_od(H,s,t,arac,soc,rezerv)
                        opt=r.get('soc_opt',{})
                        e=r.get('eko',{})
                        h=r.get('hizli',{})
                        records.append({'ilce':ad,'guzergah':od,'kaynak':str(s),'hedef':str(t),
                            'arac_senaryosu':arac_kod,'kutle_kg':arac.kutle_kg,
                            'hipotetik_kapasite_kwh':kapasite,'trafik_senaryosu':trafik,
                            'baslangic_soc_yuzde':soc,'rezerv_soc_yuzde':rezerv,
                            'ekonomik_enerji_wh':round(e.get('enerji_wh',0),6) if e else '',
                            'ekonomik_sure_dk':round(e.get('sure_dk',0),5) if e else '',
                            'ekonomik_uygun':e.get('uygun',''),
                            'hizli_sure_dk':round(h.get('sure_dk',0),5) if h else '',
                            'hizli_uygun':h.get('uygun',''),
                            'soc_opt_durum':opt.get('durum','YOL_YOK'),
                            'soc_opt_rezerv_marji_wh':round(opt['rezerv_marji_wh'],6)
                                if opt.get('durum')=='UYGUN' else '',
                            'soc_opt_marj_durumu':opt.get('marj_durumu',''),
                            'soc_opt_varis_yuzde':opt.get('varis_soc_yuzde',''),
                            'soc_opt_sure_dk':round(opt['sure_dk'],5) if 'sure_dk' in opt else '',
                            'soc_opt_eko_ile_ayni':opt.get('eko_yoluyla_ayni',''),
                            'soc_opt_kayip_rejen_wh':round(opt['depolanamayan_rejen_wh'],5)
                                if opt.get('durum')=='UYGUN' else ''})
                print(f'  {arac_kod}/{trafik}: {len(odler)*len(soclar)} koşul tamam',flush=True)
        csv_data=_csv_bytes(records)
        archive[f'p2_4_{ad}_{etiket}_sonuc.csv']=csv_data
        soc_counts=Counter(r['soc_opt_durum'] for r in records)
        alt_say=sum(r['soc_opt_durum']=='UYGUN' and r['ekonomik_uygun'] is False for r in records)
        rota_deg=sum(r['soc_opt_eko_ile_ayni'] is False for r in records)
        # OSM sorgulaması sadece açıkça istenirse; snapshot üzerine yazılmaz.
        station_path=root/'data'/'charging'/f'{ad}_osm_sarj.csv'
        if osm_indir and not station_path.exists():
            try:
                n=osm_indir(ad,station_path)
                print(f'  OSM istasyon snapshot: {n} kayıt',flush=True)
            except Exception as exc:
                print(f'  OSM indirme başarısız, deney sürüyor: {exc}',flush=True)
        istasyon_ozet={'snapshot_dosyasi':str(station_path.relative_to(root)),
            'snapshot_bulundu':station_path.exists(),
            'snapshot_sha256':hashlib.sha256(station_path.read_bytes()).hexdigest() if station_path.exists() else None,
            'snapshot_sayisi':0,
            'etiketler':{},'sarj_planlari':[]}
        if station_path.exists():
            try:
                metin=station_path.read_text(encoding='utf-8-sig')
                aday=istasyon_eslestir(G,metin)
                istasyon_ozet['snapshot_sayisi']=len(aday)
                istasyon_ozet['etiketler']=dict(Counter(a.durum for a in aday))
                # Şarj adayını 1 OD ve 3 araç için kontrol et; küresel zaman optimumu değil.
                if odler:
                    _,s,t=odler[0]
                    for arac_kod in KAPASITELER:
                        kapasite=KAPASITELER[arac_kod][0]
                        arac=arac_olustur(arac_kod,kapasite)
                        H=trafik_senaryosu_grafi(G,arac,'serbest')
                        r=tek_durak_gercek_aday(H,s,t,adaylar=aday,
                            kapasite_kwh=kapasite,soc=max(rezerv,21.2),rezerv=rezerv,
                            kutle_kg=arac.kutle_kg,en_fazla_istasyon=2)
                        sec=r.get('secim')
                        istasyon_ozet['sarj_planlari'].append({'arac':arac_kod,
                            'durum':r['durum'],'istasyon_kodu':sec['istasyon'] if sec else None,
                            'toplam_dakika':sec['toplam_dakika'] if sec else None,
                            'yol_dakika':sec['yol_dakika'] if sec else None,
                            'sarj_dakika':sec['sarj_dakika'] if sec else None,
                            'uyari':'Doğrulanmamış OSM aday; fiziksel erişim ve müsaitlik bilinmiyor.'})
            except Exception as exc:
                istasyon_ozet['hata']=f'{type(exc).__name__}: {exc}'
        archive[f'p2_4_{ad}_{etiket}_istasyon.json']=_json_bytes(istasyon_ozet)
        genel['ilceler'][ad]={'n_kayit':len(records),'n_od':len(odler),
            'soc_opt_durum':dict(soc_counts),'yalniz_soc_opt_uygun':alt_say,
            'ekonomik_yoldan_farkli':rota_deg,
            'csv_sha256':hashlib.sha256(csv_data).hexdigest(),
            'istasyon_snapshot':istasyon_ozet['snapshot_bulundu']}
    archive[f'p2_4_{etiket}_ozet.json']=_json_bytes(genel)
    archive[f'p2_4_{etiket}_manifest.json']=_json_bytes({
        'dosyalar_sha256':{k:hashlib.sha256(v).hexdigest() for k,v in archive.items()},
        'aciklama':'SHA kontrolü; üretici modeli veya canlı trafik/şarj verisi değildir.'})
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for k,v in sorted(archive.items()):z.writestr(k,v)
    print('TAMAMLANDI',output,flush=True)
    return output


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--etiket',default='toplu1')
    p.add_argument('--n-od',type=int,default=6)
    p.add_argument('--soclar',type=float,nargs='+',default=[21.2,100.])
    p.add_argument('--rezerv',type=float,default=20.)
    p.add_argument('--osm-indir',action='store_true',help='Ağ bağlantısıyla OSMnx/Overpass snapshot indir')
    a=p.parse_args()
    calistir(ROOT,etiket=a.etiket,n_od=a.n_od,soclar=tuple(a.soclar),
            rezerv=a.rezerv,osm_indir=a.osm_indir)

if __name__=='__main__':main()
