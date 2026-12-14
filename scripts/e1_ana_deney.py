"""E1 ana deney — odakli yol/enerji/sure karsilastirmasi (Model A/TOPLAMSAL).

Kullanim (on kontrol): python scripts/e1_ana_deney.py --ad uskudar --n-od 36 --sadece-orneklem
Kullanim (deney)     : python scripts/e1_ana_deney.py --ad uskudar --n-od 36 --etiket deneme
Nihai rapor sayilmaz: ne kalibrasyon ne de SoC/serbest trafik verisi vardir.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.e1_oncul import ortak_guclu_bilesen, duz_dunya_kontrolu
from evroute.e1_ana import (dengeli_od_ornekle, main_ozet,
                             onceden_kayitli_oracle_indeksleri)
from evroute.rota_motoru import RotaMotoru, rota_ozeti, yol_maliyeti
from evroute.rota_olcutleri import tasarruf_olcutleri
from evroute.yol_algoritmalari import bellman_ford


def sha256(p:Path):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def rota_hesapla(graflar, ad, odler, oracle_adet=8):
    satirlar=[]
    oracle_toplam=0
    oracle_hata=0
    oracle_indeksleri=onceden_kayitli_oracle_indeksleri(len(odler),oracle_adet)
    for sigma,g in sorted(graflar.items()):
        if g.graph.get('arac') != REFERANS_ARAC.ad:
            raise ValueError(f"sigma={sigma}: arac farkli: {g.graph.get('arac')}")
        motor=RotaMotoru(g,REFERANS_ARAC)
        for i,od in enumerate(odler):
            s,t=od['kaynak'],od['hedef']
            h,k,e=motor.en_hizli(s,t),motor.en_kisa(s,t),motor.en_ekonomik(s,t)
            if any(x is None for x in (h,k,e)):
                raise ValueError(f"Ulasilamayan OD: {s}->{t} sigma={sigma}")
            oh,ok,oe=(rota_ozeti(g,x.yol) for x in (h,k,e))
            v=tasarruf_olcutleri(g,h.yol,e.yol,REFERANS_ARAC)
            flat=duz_dunya_kontrolu(g,s,t,h.yol,REFERANS_ARAC)
            extra=(oe['sure_s']-oh['sure_s'])/60
            if extra<-1e-7 or v['tasarruf_j']<-1e-5:
                raise AssertionError(f"Optimallik tutarsiz: sigma={sigma}, {s}->{t}")
            if i in oracle_indeksleri:
                bf=bellman_ford(g,s,t,'batarya_j')
                oracle_toplam+=1
                optimum=yol_maliyeti(g,e.yol,'batarya_j')
                if bf is None or not math.isclose(bf.maliyet,optimum,rel_tol=1e-9,abs_tol=1e-4):
                    oracle_hata+=1
            satirlar.append({
                'ilce':ad,'sigma_m':sigma,'od_no':i,
                'cift_grubu':od['cift_grubu'],'orneklem_kati':od['orneklem_kati'],
                'yon':od['yon'],'kaynak':s,'hedef':t,
                'kus_ucusu_m':od['kus_ucusu_m'],
                'baslangic_hedef_kot_farki_m':od['baslangic_hedef_kot_farki_m'],
                'hizli_mesafe_km':oh['mesafe_m']/1000,'hizli_sure_dk':oh['sure_s']/60,
                'hizli_enerji_wh':oh['batarya_j']/3600,
                'kisa_mesafe_km':ok['mesafe_m']/1000,'kisa_sure_dk':ok['sure_s']/60,
                'kisa_enerji_wh':ok['batarya_j']/3600,
                'eko_mesafe_km':oe['mesafe_m']/1000,'eko_sure_dk':oe['sure_s']/60,
                'eko_enerji_wh':oe['batarya_j']/3600,
                'eko_negatif_kenar':oe['n_negatif_enerjili_kenar'],
                'tasarruf_wh':v['tasarruf_wh'],'tasarruf_norm':v['tasarruf_norm'],
                'tasarruf_yuzde_kosullu':v['tasarruf_yuzde'] if v['tasarruf_yuzde'] is not None else '',
                'eko_ek_sure_dk':max(extra,0.0),'duz_dunya_tasarruf_wh':flat['duz_tasarruf_wh'],
                'negatif_net_enerji':int(oh['batarya_j']<0 or oe['batarya_j']<0),
                'hizli_eko_ayni':int(tuple(h.yol)==tuple(e.yol)),
                'eko_yol_ozet_hash':hashlib.sha256(repr(tuple(e.yol)).encode()).hexdigest()[:16],
                'optimizasyon':'TOPLAMSAL','enerji_modeli':'A-UC_NOKTA',
            })
    if oracle_hata:
        raise ValueError(f"Bellman-Ford uyusmazligi {oracle_hata}/{oracle_toplam}")
    return satirlar,{'oracle_test':oracle_toplam,'oracle_uyum':oracle_toplam-oracle_hata}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ad',choices=('uskudar','kadikoy'),required=True)
    ap.add_argument('--n-od',type=int,default=36,help='Cift sayi; 36 duman testi, 300 ana calisma')
    ap.add_argument('--tohum',type=int,default=42)
    ap.add_argument('--min-m',type=float,default=800)
    ap.add_argument('--sigmalar',nargs='+',type=int,choices=(0,30,45),default=[0,30,45])
    ap.add_argument('--ana-sigma',type=int,choices=(0,30,45),default=30)
    ap.add_argument('--oracle',type=int,default=8,help='DEM basina Bellman Ford OD sayisi')
    ap.add_argument('--bootstrap',type=int,default=800)
    ap.add_argument('--etiket',default='on-deneme')
    ap.add_argument('--sadece-orneklem',action='store_true')
    a=ap.parse_args()
    if (a.n_od<=0 or a.n_od%2 or a.oracle<0 or a.min_m<0 or a.bootstrap<0
        or not a.etiket.replace('_','').replace('-','').isalnum()):
        ap.error('n-od pozitif cift, oracle/boot/min pozitif ve etiket gecerliligini kontrol edin')
    ss=sorted(set(a.sigmalar))
    if a.ana_sigma not in ss:
        ap.error('--ana-sigma --sigmalar icinde olmali')
    paths={s:ROOT/'data'/'processed'/f'{a.ad}_enerji_dem{s}.pkl' for s in ss}
    for p in paths.values():
        if not p.is_file():ap.error(f'Enerji grafi eksik: {p}')
    graflar={}
    for s,p in paths.items():
        with p.open('rb') as f: g=pickle.load(f)  # Yalnizca guvenilir proje kaynakli PKL!
        if not isinstance(g,nx.DiGraph) or g.is_multigraph():raise ValueError('DiGraph bekleniyor')
        graflar[s]=g
    izinli=ortak_guclu_bilesen(graflar)
    g0=graflar[ss[0]]
    odler,tasarim=dengeli_od_ornekle(g0,izinli,a.n_od,a.tohum,a.min_m)
    print(f"ORNEKLEM HAZIR: {a.ad} {len(odler)} OD = {len(odler)//2} ters yonlu cift; "
          f"{tasarim['ulasilda_kat_sayisi']}/{tasarim['hedeflenen_kat_sayisi']} tabaka")
    print('TABAKALAR:',json.dumps(tasarim['kat_dagilimi_cift'],ensure_ascii=False))
    if a.sadece_orneklem:return
    out=ROOT/'reports';out.mkdir(exist_ok=True)
    prefix=f'e1_ana_{a.ad}_{a.etiket}_s{a.tohum}_n{a.n_od}'
    csvp,ozp,map=(out/f'{prefix}_{suffix}' for suffix in ('rotalar.csv','ozet.json','manifest.json'))
    if any(x.exists() for x in (csvp,ozp,map)):
        raise SystemExit('Ayni etiketli rapor var; uzerine yazilmadi. --etiket degistirin')
    rows,oracle=rota_hesapla(graflar,a.ad,odler,a.oracle)
    ozet=main_ozet(rows,a.ana_sigma,a.bootstrap)
    ozet['orneklem_tasarimi']=tasarim
    ozet['oracle']=oracle
    with csvp.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    ozp.write_text(json.dumps(ozet,ensure_ascii=False,indent=2),encoding='utf-8')
    manifest={
        'asama':'E1 ana veri toplama (kesifsel tabakali)', 'ilce':a.ad,'etiket':a.etiket,
        'n_od':a.n_od,'tohum':a.tohum,'sigmalar':ss,'ana_sigma_m':a.ana_sigma,
        'model':'A-UC_NOKTA','optimizasyon':'TOPLAMSAL','arac':REFERANS_ARAC.ad,
        'kaynak_sha256':{p.name:sha256(p) for p in paths.values()},
        'kod_sha256':sha256(Path(__file__).resolve()),
        'orneklem_kod_sha256':sha256(ROOT/'src'/'evroute'/'e1_ana.py'),
        'csv_sha256':sha256(csvp),'ozet_sha256':sha256(ozp),
        'bitis_utc':datetime.now(timezone.utc).isoformat()
    }
    map.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('TAMAMLANDI:',f'{a.ad}, {a.n_od} OD x {len(ss)} sigma = {len(rows)} rota karsilastirmasi')
    print('ORACLE:',f"{oracle['oracle_uyum']}/{oracle['oracle_test']}")
    for sigma,d in ozet['sigma_ozetleri'].items():
        print(f"sigma={sigma}: medyan tasarruf={d['tasarruf_medyan_wh']:.2f} Wh, "
              f"medyan ek sure={d['ek_sure_medyan_dk']:.2f} dk, "
              f"negatif net OD={d['negatif_net_enerji_od_sayi']}")
    print('DOSYALAR:',csvp,ozp,map,sep='\n')
    print('UYARI: Sentetik referans arac, trafiksiz TOPLAMSAL model; temsili kent genellemesi YOK.')


if __name__=='__main__':main()
