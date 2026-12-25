"""EV-EcoRouting v0.12.2: nihai model içi kabul ve rapor verileri.
Yalnızca mevcut yerel graf/snapshot okunur; hiçbir ağ isteği yapılmaz.
"""
from __future__ import annotations
import argparse
import csv
import gc
import hashlib
import io
import json
import math
import platform
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import networkx as nx
import scipy
from evroute.pilot_servis import graf_ac, DugumIndeksi, ana_bilesen_dugumleri, rota_hesapla, ornek_odler
from evroute.istanbul_kapsam import sehir_ornekleri, konum_cifti
from evroute.hizli_rota_motoru import HizliRotaMotoru
from evroute.hizli_dengeli import hizli_dengeli_rota
from evroute.rota_motoru import RotaMotoru, rota_ozeti, yol_gecerli_mi
from evroute.algoritma_karsilastirma import enerji_algoritmalarini_karsilastir
from evroute.pilot_kapsam_denetimi import graf_ozeti
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.p2_4_entegrasyon import KAPASITELER, arac_olustur, istasyon_eslestir, senaryo_grafi_od
from evroute.p2_9_karsilastirma import uc_hedef_stres_karsilastir
from evroute.kavsak_modeli import dur_kalk_senaryosu_grafi
from evroute.p2_5_sarj_karar import koridor_sirasi, sarj_ve_direkt_karsilastir
from p3_3_final_kabul import arac_kaynak_denetimi, sentetik_sarj_kabul, sarj_kaynak_denetimi, rota_denetle
from bitirme_soc_kabul_testi import sentetik_kontrol

KAPSAM='istanbul'
LIMITLER=[
    'Seçili 7 İstanbul güzergâhı amaçlı örneklemdir; İstanbul geneli istatistiksel tahmin değildir. Trafik kıyası ayrıca Kadıköy pilot grafında yapılır.',
    'Ana rota: referans araç, serbest akış, DEM30 yumuşatma; SoC ayrı senaryo.',
    'Dengeli: en fazla beş ağırlıklı arama ve iki uç optimum; tam Pareto optimumu iddiası yok.',
    'Gerçek yol ağı üzerinde model doğrulaması; gerçek araç tüketimi, canlı trafik veya saha doğrulaması değil.',
    'OSM istasyonu adaydır, erişim, soket, güç ve müsaitlik saha doğrulaması değildir.',
    'SoC düğüm sonunda denetlenir; şarj eğrisi ve araç kapasitesi deneysel.',
    'Algoritma süreleri tek çalıştırma, donanıma bağlı; harita çizimi ve web arayüzü dahil değil.',
    'CSR tüm erişilebilir düğümleri sayar; A* genişletilenleri sayar. Doğrudan ziyaret sayısı kıyası yapılmaz.',
]
def kontrol(ok,mesaj):
    if not ok:raise AssertionError(mesaj)

def yakin(a,b,abs_tol=1e-6):
    return math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=abs_tol)

def ms(t):return (time.perf_counter()-t)*1000.

def csv_bytes(rows):
    if not rows:return b''
    fields=list(dict.fromkeys(k for row in rows for k in row))
    f=io.StringIO(newline='')
    w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return f.getvalue().encode('utf-8-sig')

def snapshot(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return {'dosya':path.name,'bayt':path.stat().st_size,'sha256':h.hexdigest()}

def dosya_yaz(path,report,tables):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    # Yeni dosya oluştur; önceki deney çıktısını asla ezme.
    tmp=path.with_suffix('.part')
    if path.exists() or tmp.exists():raise FileExistsError(path if path.exists() else tmp)
    try:
        with zipfile.ZipFile(tmp,'x',zipfile.ZIP_DEFLATED) as z:
            z.writestr('ozet.json',json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
            for name,rows in tables.items():
                z.writestr(name+'.csv',csv_bytes(rows) if rows else 'kayit_yok\n'.encode('utf-8-sig'))
        if path.exists():raise FileExistsError(path)
        tmp.rename(path)
    finally:
        if tmp.exists():tmp.unlink()

def rota_satirlari(G,etiket,s,t,temel,dengeli):
    rr={**temel['rotalar'],'denge':dengeli['rota']}
    kontrol(dengeli['durum']=='HIZLI_ADAY','Dengeli rota aday durumu eksik')
    h,e,k,d=(rr[n] for n in ('hizli','eko','kisa','denge'))
    kontrol(h['sure_s']<=min(e['sure_s'],k['sure_s'],d['sure_s'])+1e-6,'Süre optimumu ihlali')
    kontrol(e['batarya_j']<=min(h['batarya_j'],k['batarya_j'],d['batarya_j'])+1e-4,'Enerji optimumu ihlali')
    kontrol(k['mesafe_m']<=min(h['mesafe_m'],e['mesafe_m'],d['mesafe_m'])+1e-6,'Mesafe optimumu ihlali')
    kontrol(d['sure_s']<=e['sure_s']+1e-6 and d['batarya_j']<=h['batarya_j']+1e-4,
            'Dengeli aday uç sınırları dışında')
    kontrol(any(yakin(p['Süre (dk)'],d['sure_s']/60) and yakin(p['Enerji (Wh)'],d['batarya_j']/3600)
                for p in dengeli['noktalar']),'Seçili denge adayı aday listesinde yok')
    rows=[]
    for name,r in rr.items():
        yol=tuple(r['yol'])
        kontrol(yol_gecerli_mi(G,yol,s,t),'Geçersiz yönlü yol')
        independent=rota_ozeti(G,yol)
        for key in ('mesafe_m','sure_s','batarya_j'):
            kontrol(yakin(independent[key],r[key],1e-5),f'Yol toplamı uyuşmuyor: {key}')
        wh=independent['batarya_j']/3600
        kontrol(yakin(wh,r['enerji_wh']),'Wh birimi uyuşmuyor')
        base=h['batarya_j']/3600
        # Projedeki orijinal yüzde payda eşiği (hızlı düz eşdeğer enerjinin %25'i).
        percent_valid=temel['tasarruf']['tasarruf_yuzde'] is not None
        rows.append(dict(guzergah=etiket,kaynak=str(s),hedef=str(t),rota=name,
            mesafe_km=independent['mesafe_m']/1000,sure_dk=independent['sure_s']/60,
            enerji_wh=wh,wh_km=wh/(independent['mesafe_m']/1000),
            cikis_m=r['cikis_m'],inis_m=r['inis_m'],negatif_kenar=independent['n_negatif_enerjili_kenar'],
            hizliya_gore_tasarruf_wh=base-wh,
            hizliya_gore_tasarruf_yuzde=100*(base-wh)/base if percent_valid and base>0 else None,
            hizliya_gore_ek_dk=(independent['sure_s']-h['sure_s'])/60,
            hizli_ile_ayni_yol=tuple(yol)==tuple(h['yol']),
            eko_ile_ayni_yol=tuple(yol)==tuple(e['yol']),
            denge_aday_sayisi=dengeli['pareto_adet'] if name=='denge' else None,
            optimalite='ADAY_KUMESI' if name=='denge' else 'TEK_AMAC_OPTIMUM'))
    return rows

def rota_karsilastir(G,etiket,s,t,csr,astar):
    bas=time.perf_counter()
    r=rota_hesapla(G,s,t,motor=csr)
    csr_ms=ms(bas)
    bas=time.perf_counter()
    denge=hizli_dengeli_rota(G,s,t,csr,temel=r['rotalar'])
    denge_ms=ms(bas)
    bas=time.perf_counter()
    old=rota_hesapla(G,s,t,motor=astar)
    astar_ms=ms(bas)
    rows=rota_satirlari(G,etiket,s,t,r,denge)
    objects={'hizli':'sure_s','kisa':'mesafe_m','eko':'batarya_j'}
    checks=[]
    for name,key in objects.items():
        a=r['rotalar'][name][key];b=old['rotalar'][name][key]
        same=yakin(a,b,1e-5)
        checks.append(dict(guzergah=etiket,hedef_turu=name,birim={'sure_s':'s','mesafe_m':'m','batarya_j':'J'}[key],
                           csr_maliyet=a,astar_maliyet=b,fark=abs(a-b),esit=same))
    perf=dict(guzergah=etiket,csr_uc_rota_ms=csr_ms,astar_uc_rota_ms=astar_ms,
              dengeli_ek_ms=denge_ms,astar_csr_orani=astar_ms/csr_ms if csr_ms>0 else None)
    return rows,checks,perf,r

def soc_satirlari(H,etiket,s,t,arac,trafik,soc,motor):
    k=arac.kullanilabilir_kapasite_kwh;rez=20.
    bas=time.perf_counter()
    r=senaryo_grafi_od(H,s,t,arac,soc,rez,motor=motor)
    kontrol(r['durum']=='TAMAMLANDI','Senaryo temel yol yok')
    opt=r['soc_opt']
    fast=uc_hedef_stres_karsilastir(H,s,t,kapasite_kwh=k,baslangic_soc=soc,rezerv_soc=rez,
                                    kutle_kg=arac.kutle_kg,sapmalar=(0.,),enerji_nominal=opt)
    f=fast['sonuclar'][0];rows=[]
    for name,status,yol,varis,cert in (
        ('eko',opt['durum'],opt.get('yol'),opt.get('varis_soc_yuzde'),opt.get('kanit','SOC_DIKSTRA')),
        ('hizli',f['hizli_durum'],fast['hizli_yollar'].get(0.),f['hizli_varis_soc'],f['hizli_kanit'])):
        row=dict(guzergah=etiket,arac=arac.ad,kutle_kg=arac.kutle_kg,kapasite_kwh=k,
                 trafik=trafik,kavsak=True,baslangic_soc=soc,rezerv_soc=rez,rota=name,durum=status,kanit=cert)
        if status=='UYGUN':
            c=rota_denetle(H,yol,s,t,k,soc,rez,varis)
            d=rota_ozeti(H,yol)
            row.update(mesafe_km=d['mesafe_m']/1000,sure_dk=d['sure_s']/60,
                       enerji_wh=c.toplam_model_net_enerji_wh,soc_kontrol='dugum_sonu',
                       varis_soc=varis,min_soc=c.en_dusuk_soc_yuzde,
                       depolanamayan_rejen_wh=c.toplam_depolanan_rejen_kaybi_wh)
        rows.append(row)
    kontrol(opt['durum']!='UYGUN' or f['hizli_durum']!='ROTA_YOK','SoC çelişkisi')
    if f['hizli_durum']=='UYGUN':kontrol(f['hizli_optimal_kanitli'],'Süre optimumu kanıtsız')
    return rows,ms(bas),r

def algoritma_satirlari(G,s,t,etiket,scope):
    m=HizliRotaMotoru(G)
    result=m.en_ekonomik(s,t)
    kontrol(result is not None,'Ekonomik yol yok')
    r=enerji_algoritmalarini_karsilastir(G,s,t,ekrandaki_yol=result.yol,bellman_ford_dahil=True)
    rows=[{**{k:v for k,v in row.items() if k!='yol'},'kapsam':scope,'guzergah':etiket,
           'kaynak':str(s),'hedef':str(t),'ortak_hazirlik_ms':r['hazirlik_ms'],'esit':r['esit']} for row in r['satirlar']]
    return rows,r['durum']=='DOGRULANDI'

def run(root=ROOT,out=None,tam_sehir=False):
    root=Path(root)
    now=datetime.now(timezone.utc)
    out=Path(out) if out else root/'reports'/('p4_1_nihai_kabul_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.zip')
    if out.exists() or out.with_suffix('.part').exists():raise FileExistsError(out)
    report={'asama':'P4.1','surum':'v0.12.2','utc':now.isoformat(),
            'python':platform.python_version(),'platform':platform.platform(),
            'networkx':nx.__version__,'scipy':scipy.__version__,
            'sinirlar':LIMITLER,'kontroller':[],'kaynaklar':{},'hazirlik_ms':{}}
    tables={n:[] for n in ('rotalar','optimum_karsilastirma','performans','algoritmalar','soc','soc_performans','sarj_adaylari','sarj_planlari')}
    def step(label,fn):
        print(f'\n>> {label}',flush=True);start=time.perf_counter()
        try:
            status,detail=fn()
        except Exception as exc:status,detail='HATA',f'{type(exc).__name__}: {exc}'
        report['kontroller'].append(dict(ad=label,durum=status,detay=detail,saniye=ms(start)/1000))
        print(f'   {status}: {detail}',flush=True)
        return status
    start=time.perf_counter();completed=False
    try:
        def sentetik():
            arac_kaynak_denetimi();sentetik_kontrol();sentetik_sarj_kabul()
            return 'BASARILI','Araç profilleri, trafik, SoC doyum/rezerv ve sentetik zorunlu şarj'
        step('Sentetik kabul',sentetik)
        gpath=root/'data'/'processed'/'istanbul_enerji_dem30.pkl'
        cpath=root/'data'/'charging'/'istanbul_osm_sarj.csv'
        if not gpath.is_file() or not cpath.is_file():raise FileNotFoundError('İstanbul enerji grafı veya OSM şarj CSV eksik.')
        report['kaynaklar']['istanbul_graf']=snapshot(gpath)
        report['kaynaklar']['istanbul_sarj']=snapshot(cpath)
        t0=time.perf_counter();G=graf_ac(gpath);report['hazirlik_ms']['graf_yukleme']=ms(t0)
        def quality():
            q=graf_ozeti(G);report['graf_kalite']=q
            return ('BASARILI' if q['eksik_veya_gecersiz_kenar']==0 else 'HATA'),str(q)
        step('İstanbul graf kalite',quality)
        t0=time.perf_counter();scc=ana_bilesen_dugumleri(G);idx=DugumIndeksi.olustur(G,scc)
        pairs=sehir_ornekleri(idx)
        kontrol(len(pairs)==6,'Altı hazır İstanbul güzergâhı bulunamadı')
        # Kullanıcının önceki kısa koordinat denemesi; adres iddiası yok.
        s,t,ds,dt=konum_cifti(idx,(40.89524,29.18133),(40.90080,29.20604))
        pairs.append(('Serbest koordinat / kısa',s,t))
        report['serbest_eslesme_m']=[ds,dt];report['hazirlik_ms']['scc_ve_konum']=ms(t0)
        t0=time.perf_counter();csr=HizliRotaMotoru(G);report['hazirlik_ms']['csr_motor']=ms(t0)
        t0=time.perf_counter();astar=RotaMotoru(G);report['hazirlik_ms']['astar_motor']=ms(t0)
        base={}
        for label,s,t in pairs:
            def route(label=label,s=s,t=t):
                rows,checks,perf,r=rota_karsilastir(G,label,s,t,csr,astar)
                tables['rotalar'].extend(rows);tables['optimum_karsilastirma'].extend(checks)
                tables['performans'].append(perf);base[label]=r
                return ('BASARILI' if all(x['esit'] for x in checks) else 'HATA'),f"4 rota; CSR {perf['csr_uc_rota_ms']:.0f} ms, A* {perf['astar_uc_rota_ms']:.0f} ms"
            step('Rota / '+label,route)
        adaylar=[]
        def charging_data():
            nonlocal adaylar
            metin=cpath.read_text(encoding='utf-8-sig')
            audit=sarj_kaynak_denetimi(G,metin);report['sarj_kaynak']=audit
            adaylar=istasyon_eslestir(G,metin)
            tables['sarj_adaylari'].extend(dict(kod=a.kod,dugum=str(a.dugum) if a.dugum is not None else None,
               durum=a.durum,mesafe_m=a.mesafe_m,guc_kw=a.guc_kw,kaynak=a.kaynak,osm_link=a.osm_link) for a in adaylar)
            ok=audit['kayit']>0 and not audit['izlenebilirlik_eksik'] and not audit['eksik_kolonlar']
            return ('BASARILI' if ok else 'HATA'),str(audit)
        step('OSM şarj snapshot',charging_data)
        label,s,t=pairs[-1]
        for kod in ('referans','tesla','togg'):
            def scenario(kod=kod):
                a=arac_olustur(kod,KAPASITELER[kod][0]);t0=time.perf_counter()
                H=dur_kalk_senaryosu_grafi(G,a,'orta',etkin=True);m=HizliRotaMotoru(H,a);prep=ms(t0)
                rows,elapsed,r=soc_satirlari(H,label,s,t,a,'orta',50.,m)
                for row in rows:row.update(arac_kodu=kod,kapsam='istanbul')
                tables['soc'].extend(rows)
                tables['soc_performans'].append(dict(arac=kod,senaryo='orta_50',hazirlik_ms=prep,hesap_ms=elapsed))
                ok=all(x['durum']=='UYGUN' for x in rows)
                if kod=='referans':
                    # Pozitif minimum enerji varsa rezervde başlayan hiçbir şarjsız yol uygun olamaz.
                    if r['eko']['enerji_wh']>1e-5:
                        low=senaryo_grafi_od(H,s,t,a,20.,20.,motor=m)['soc_opt']
                        tables['soc'].append(dict(guzergah=label,kapsam='istanbul',arac=a.ad,arac_kodu=kod,kutle_kg=a.kutle_kg,kapasite_kwh=a.kullanilabilir_kapasite_kwh,
                            trafik='orta',kavsak=True,baslangic_soc=20.,rezerv_soc=20.,rota='eko',durum=low['durum'],
                            kanit='POZITIF_MIN_ENERJI_REZERVDE_BASLANGIC'))
                        ok=ok and low['durum']=='ROTA_YOK'
                        report['dusuk_soc']='UYGUN_ROTA_YOK' if low['durum']=='ROTA_YOK' else 'BEKLENMEYEN'
                    else:
                        report['dusuk_soc']='SECILI_ROTADA_POZITIF_MIN_ENERJI_YOK; sentetik kontrol mevcut'
                        ok=False
                return ('BASARILI' if ok else 'EKSIK'),f"{kod}: "+', '.join(x['rota']+'='+x['durum'] for x in rows)
            step('SoC / '+kod+' / orta trafik',scenario);gc.collect()
        def real_charge():
            l,ss,tt=pairs[0];r=base.get(l)
            if not r:return 'EKSIK','Temel güzergâh sonucu yok'
            # Tek aday: ana SCC içinde, baz ekonomik yola en yakın. Model içi, saha değil.
            allowed=[a for a in adaylar if a.dugum in scc]
            ranked=koridor_sirasi(G,ss,tt,allowed,baz_yol=r['rotalar']['eko']['yol'],azami_aday=1)
            if not ranked:return 'EKSIK','Ana bileşende koridor adayı bulunamadı'
            a=ranked[0][0]
            res=sarj_ve_direkt_karsilastir(G,ss,tt,kapasite_kwh=50.,soc=50.,rezerv=20.,
                kutle_kg=REFERANS_ARAC.kutle_kg,istasyonlar=[a],baz_yol=r['rotalar']['eko']['yol'],
                model='kademeli',azami_istasyon=1,hedef_soclar=(65.,))
            sec=res.get('secim')
            row=dict(guzergah=l,istasyon=a.kod,kaynak=a.kaynak,durum=res['durum'],
                     aday_sayisi=res['aday_sayisi'],denenen_hedef_sayisi=res['denenen_hedef_sayisi'],
                     baslangic_soc=50.,rezerv_soc=20.,kapasite_kwh=50.,trafik='serbest',kavsak=False,
                     dogrudan_uygun=res['direkt']['uygun'],dogrudan_dk=res['direkt']['sure_dk'])
            if sec:
                c1=rota_denetle(G,sec['rota1'],ss,a.dugum,50.,50.,20.,sec['istasyona_varis_soc'])
                c2=rota_denetle(G,sec['rota2'],a.dugum,tt,50.,sec['sarj_hedef_soc'],20.,sec['hedefe_varis_soc'])
                kontrol(sec['sarj_dakika']>0 and yakin(sec['toplam_dakika'],sec['yol_dakika']+sec['sarj_dakika']),
                        'Şarj süre toplamı uyuşmuyor')
                row.update({k:v for k,v in sec.items() if k not in ('rota1','rota2','istasyon_dugumu')})
                row.update(min_soc_bacak1=c1.en_dusuk_soc_yuzde,min_soc_bacak2=c2.en_dusuk_soc_yuzde)
            tables['sarj_planlari'].append(row)
            return ('BASARILI' if sec else 'EKSIK'),f"{res['durum']}; gerçek OSM adayı, saha doğrulanmadı"
        step('OSM tek duraklı rota adayı',real_charge)
        if tam_sehir:
            def full_city():
                rows,ok=algoritma_satirlari(G,s,t,label,'istanbul')
                tables['algoritmalar'].extend(rows)
                return ('BASARILI' if ok else 'HATA'),'Dört algoritma, İstanbul kısa rota'
            step('İstanbul tam dört algoritma (isteğe bağlı)',full_city)
        del base,csr,astar,idx,scc,G;gc.collect()
        def full_pilot():
            p=root/'data'/'processed'/'kadikoy_enerji_dem30.pkl'
            if not p.is_file():return 'EKSIK','Kadıköy 30 m grafı yok'
            report['kaynaklar']['kadikoy_graf']=snapshot(p)
            P=graf_ac(p);ids=ana_bilesen_dugumleri(P)
            name,ss,tt=ornek_odler(P,ids)[0]
            rows,ok=algoritma_satirlari(P,ss,tt,name,'kadikoy')
            tables['algoritmalar'].extend(rows)
            return ('BASARILI' if ok else 'HATA'),'Dört algoritma; Kadıköy pilot grafı'
        step('Kadıköy tam dört algoritma',full_pilot)
        def traffic_pilot():
            P=graf_ac(root/'data'/'processed'/'kadikoy_enerji_dem30.pkl')
            name,ss,tt=ornek_odler(P,ana_bilesen_dugumleri(P))[0]
            a=arac_olustur('referans',KAPASITELER['referans'][0])
            ok=True
            for trafik in ('serbest','orta','yogun'):
                t0=time.perf_counter()
                H=dur_kalk_senaryosu_grafi(P,a,trafik,etkin=True);m=HizliRotaMotoru(H,a)
                prep=ms(t0)
                rows,elapsed,_=soc_satirlari(H,'Kadıköy / '+name,ss,tt,a,trafik,50.,m)
                for row in rows:row.update(arac_kodu='referans',kapsam='kadikoy')
                tables['soc'].extend(rows)
                tables['soc_performans'].append(dict(arac='referans',senaryo='kadikoy_'+trafik+'_50',hazirlik_ms=prep,hesap_ms=elapsed))
                ok=ok and all(r['durum']=='UYGUN' for r in rows)
                del H,m
            return ('BASARILI' if ok else 'EKSIK'),'Aynı araç ve güzergâh: serbest, orta, yoğun trafik'
        step('Kadıköy trafik senaryosu karşılaştırması',traffic_pilot)
        completed=True
    except Exception as exc:
        report['kontroller'].append(dict(ad='Genel hazırlık',durum='HATA',detay=f'{type(exc).__name__}: {exc}'))
        print('HATA:',exc,flush=True)
    finally:
        report['toplam_saniye']=ms(start)/1000
        report['sonuc']='BASARILI' if completed and report['kontroller'] and all(x['durum']=='BASARILI' for x in report['kontroller']) else 'EKSIK_VEYA_HATA'
        report['tablo_satir_sayilari']={k:len(v) for k,v in tables.items()}
        dosya_yaz(out,report,tables)
        print('\nP4.1:',report['sonuc'],'| Rapor:',out,flush=True)
    return report,out

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cikti',type=Path)
    ap.add_argument('--sehir-tam-algoritma',action='store_true',help='Ek olarak İstanbul kısa rotasında dört algoritma; uzun sürebilir.')
    a=ap.parse_args()
    r,_=run(out=a.cikti,tam_sehir=a.sehir_tam_algoritma)
    if r['sonuc']!='BASARILI':raise SystemExit(1)
if __name__=='__main__':main()
