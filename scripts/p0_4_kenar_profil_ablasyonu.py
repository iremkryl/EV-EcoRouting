"""P0.4: OSM yol geometrisi + gerçek Copernicus DEM boyunca enerji profil ablasyonu.

Örnek:
 python scripts/p0_4_kenar_profil_ablasyonu.py --ad uskudar --sigma 0 --n-cift 8 --etiket pilot
 python scripts/p0_4_kenar_profil_ablasyonu.py --ad kadikoy --sigma 30

Model gerçek tüketim doğrulaması DEĞİLDİR. Çıktılar TOPLAMSAL (SoC yok).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import pickle
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from evroute.dem_ornekleme import dem_gauss_yumusat
from evroute.dem_karolari import gerekli_karolar, karo_dosyasi_bul
from evroute.dizinler import DATA_PROCESSED, DATA_RAW, REPORTS, PROJECT_ROOT
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.gercek_dem import dem_yukle_graf_icin, graf_siniri
from evroute.kenar_profili import (ham_geometri_indeksi, profili_ekle, uzunluk_raporu)
from evroute.rota_motoru import RotaMotoru
from evroute.rota_olcutleri import duz_esdeger_enerji_j, yol_enerjisi_j
from evroute.sentetik_ikiz import rastgele_yollar


def sha256(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for part in iter(lambda: f.read(1024*1024),b''):
            h.update(part)
    return h.hexdigest()


def _sayilar(x):
    return {"medyan": float(np.median(x)),"p90":float(np.percentile(x,90)),
            "max":float(np.max(x))} if x else None


def ana_ablasyon(G, referanslar, arac=REFERANS_ARAC):
    """Batarya_j mevcut uç-nokta modeli, profil_batarya_j profil tahmini olmalı."""
    Gp=copy.deepcopy(G)
    for _,_,d in Gp.edges(data=True):
        d['batarya_j']=d['profil_batarya_j']
    m_end,m_prof=RotaMotoru(G,arac),RotaMotoru(Gp,arac)
    satirlar=[]
    for s,t in referanslar:
        old,new=m_end.en_ekonomik(s,t),m_prof.en_ekonomik(s,t)
        if old is None or new is None:
            raise ValueError('Seçilen OD erişilemiyor')
        a=old.yol
        b=new.yol
        e_end=yol_enerjisi_j(G,a)
        e_prof_old=yol_enerjisi_j(Gp,a)
        e_prof_opt=yol_enerjisi_j(Gp,b)
        normal=duz_esdeger_enerji_j(G,a,arac)
        if normal<=0:
            raise ValueError('Düz enerji normalizatörü <=0')
        regret=e_prof_old-e_prof_opt
        if regret < -1e-5:
            raise ValueError('Profil altında optimal çözümden daha düşük maliyet çıktı')
        special=any(G[u][v].get('tunnel',False) or G[u][v].get('bridge',False)
                    for u,v in zip(a[:-1],a[1:])) or any(
                    G[u][v].get('tunnel',False) or G[u][v].get('bridge',False)
                    for u,v in zip(b[:-1],b[1:]))
        satirlar.append({"kaynak":str(s),"hedef":str(t),
                        "end_yol_enerji_j":float(e_end),"profil_ayni_yol_enerji_j":float(e_prof_old),
                        "profil_opt_enerji_j":float(e_prof_opt),
                        "enerji_farki_normalize":float(abs(e_prof_old-e_end)/normal),
                        "profil_pisman_norm":float(max(0,regret)/normal),
                        "rota_degisti":bool(tuple(a)!=tuple(b)),
                        "ozel_koprulu_tunelli":bool(special),
                        "end_yol_kenar":len(a)-1,"profil_yol_kenar":len(b)-1})
    return satirlar


def _ozet(satirlar):
    clean=[r for r in satirlar if not r['ozel_koprulu_tunelli']]
    def stats(x):
        return {"n":len(x),
                "enerji_farki":_sayilar([r['enerji_farki_normalize'] for r in x]),
                "profil_pisman_norm":_sayilar([r['profil_pisman_norm'] for r in x]),
                "rota_degisimi_pay":sum(r['rota_degisti'] for r in x)/len(x) if x else None}
    return {"tum":stats(satirlar),"ozel_yol_haric":stats(clean),
            "ozel_yol_icerme_payi":1-len(clean)/len(satirlar)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ad',choices=('uskudar','kadikoy','besiktas','kartal'),required=True)
    ap.add_argument('--sigma',type=int,choices=(0,30),required=True)
    ap.add_argument('--tohum',type=int,default=0)
    ap.add_argument('--n-cift',type=int,default=100)
    ap.add_argument('--aralik-m',type=float,default=20.0)
    ap.add_argument('--etiket',default='tam')
    ap.add_argument('--uzerine-yaz',action='store_true')
    a=ap.parse_args()
    if a.tohum<0 or a.n_cift<1 or a.aralik_m<=0 or not a.etiket.replace('_','').isalnum():
        ap.error('Geçersiz parametreler')
    model_path=DATA_PROCESSED/f'{a.ad}_enerji_dem{a.sigma}.pkl'
    ham_path=DATA_RAW/f'{a.ad}_yol_agi.graphml'
    if not model_path.is_file():
        raise SystemExit(f'Eksik enerji grafı: {model_path}. Önce gercek_enerji_grafi_olustur.py')
    if not ham_path.is_file():
        raise SystemExit(f'Eksik ham yol grafı: {ham_path}')
    REPORTS.mkdir(parents=True,exist_ok=True)
    pref=f'p0_4_{a.ad}_sigma{a.sigma}_{a.etiket}'
    summary_path=REPORTS/f'{pref}.json'
    details_path=REPORTS/f'{pref}_od.csv'
    if not a.uzerine_yaz and (summary_path.exists() or details_path.exists()):
        raise SystemExit(f'Önceden sonuç var: {pref}; başka --etiket kullan veya --uzerine-yaz')
    print(f'{a.ad} sigma={a.sigma}: graf yükleniyor',flush=True)
    with open(model_path,'rb') as f:
        G=pickle.load(f)
    uzunluk=uzunluk_raporu(G)
    karolar = []
    for la, lo in gerekli_karolar(*graf_siniri(G)):
        k = karo_dosyasi_bul(la, lo)
        if k is None:
            raise SystemExit(f'Copernicus DEM karosu eksik: {(la,lo)}')
        karolar.append(k)
    dem=dem_yukle_graf_icin(G)
    lat0=float(np.mean([d['enlem'] for _,d in G.nodes(data=True)]))
    if a.sigma:
        dem=dem_gauss_yumusat(dem,a.sigma,lat0)
    print('Ham geometri indeksi okunuyor...',flush=True)
    idx=ham_geometri_indeksi(ham_path)
    print('Kenar boyunca DEM profili örnekleniyor...',flush=True)
    prof=profili_ekle(G,idx,dem,REFERANS_ARAC,a.aralik_m)
    if prof['indirgeyici_ihlal_sayisi']:
        raise RuntimeError('Profil indirgenmiş maliyet negatif: '+str(prof))
    # Deney OD örneklemesi, P0.4 aşamasının kendi kayıtlı tohumuyla tekrarlanabilir.
    yollar=rastgele_yollar(G,n_cift=3*a.n_cift,tohum=a.tohum,min_uzunluk_m=1000.0)
    od=[]
    for r in yollar:
        pair=(r[0],r[-1])
        if pair not in od:
            od.append(pair)
        if len(od)==a.n_cift:
            break
    if len(od)<a.n_cift:
        raise RuntimeError(f'Yeterli OD üretilmedi: {len(od)}/{a.n_cift}')
    print(f'{len(od)} OD için iki rota modeli karşılaştırılıyor...',flush=True)
    detay=ana_ablasyon(G,od)
    ozet=_ozet(detay)
    # Ön-yazılı karar kuralı, özel yol içeren durumlar dahil TAM sonuçta uygulanır;
    # ayrıca sadece yüzey yolları içeren alt küme raporlanır.
    fark_med=ozet['tum']['enerji_farki']['medyan']
    degisme=ozet['tum']['rota_degisimi_pay']
    karar=('UC_NOKTA_KALSIN' if fark_med<0.01 and degisme<0.02 else 'PROFIL_ONER')
    veri={"ilce":a.ad,"asama":"P0.4","optimizasyon":"TOPLAMSAL",
          "sigma_m":a.sigma,"tohum":a.tohum,"n_cift":a.n_cift,
          "aralik_m":a.aralik_m,"olusturma_utc":datetime.now(timezone.utc).isoformat(),
          "karar_predefined":karar,"kural":"medyan |E_profil(P_end)-E_end(P_end)|/D_end <0.01 ve rota degisimi <0.02",
          "uzunluk_raporu":uzunluk,"profil_hesabi":prof,"ablasyon":ozet,
          "girdiler_sha256":{str(x.relative_to(PROJECT_ROOT)):sha256(x)
                             for x in (model_path,ham_path,*karolar)},
          "kod_sha256":{"scripts/p0_4_kenar_profil_ablasyonu.py":sha256(Path(__file__)),
                         "src/evroute/kenar_profili.py":sha256(PROJECT_ROOT/'src'/'evroute'/'kenar_profili.py')},
          "sinirlamalar":["OSM ham geometri yalnızca profile örnekleme için kullanılır; işlemli graf topolojisi değiştirilmedi.",
                         "Köprü ve tünellerde raster yüzeyi gerçek yol yüksekliği olmayabilir.",
                         "DEM bir yer yüzeyi ölçümü, doğrulanmış yol merkez hattı yüksekliği değildir.",
                         "SoC/şarj/doyma etkileri optimizasyonda yoktur.",
                         "Enerji farkı model değişikliğidir; gerçek enerji hatası değildir."]}
    import csv
    with open(details_path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(detay[0]))
        w.writeheader()
        w.writerows(detay)
    summary_path.write_text(json.dumps(veri,ensure_ascii=False,indent=2),encoding='utf-8')
    print('KARAR:',karar,'| median fark %',round(100*fark_med,3),
          '| rota değişimi %',round(100*degisme,3),flush=True)
    print('KAYDEDILDI:',summary_path,details_path,sep='\n',flush=True)


if __name__=='__main__':
    main()
