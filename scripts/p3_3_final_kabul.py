"""Araç/şarj kaynak denetimi ve nihai uçtan uca kabul; veri dosyalarını değiştirmez."""
from __future__ import annotations
import argparse
import csv
import math
import sys
from collections import Counter
from datetime import datetime
from io import StringIO
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import networkx as nx
from evroute.arac_profilleri import profil_getir, soc_icin_kapasite
from evroute.p2_4_entegrasyon import (KAPASITELER, PROFIL_KODLARI, KONUM_CSV_ALANLARI,
    arac_olustur, istasyon_eslestir, senaryo_grafi_od)
from evroute.p2_5_sarj_karar import sentetik_demo_istasyonu, sarj_ve_direkt_karsilastir
from evroute.p2_9_karsilastirma import uc_hedef_stres_karsilastir
from evroute.soc_simulasyon import yol_soc_kontrolu
from evroute.kavsak_modeli import dur_kalk_senaryosu_grafi
from evroute.pilot_kapsam_denetimi import ILCELER
from evroute.pilot_servis import graf_ac, ana_bilesen_dugumleri, ornek_odler
from bitirme_soc_kabul_testi import sentetik_kontrol


def arac_kaynak_denetimi():
    for kod,kapasiteler in KAPASITELER.items():
        p=profil_getir(PROFIL_KODLARI[kod])
        beklenen=p.bos_kutle_kg if p.bos_kutle_kg is not None else sum(p.bos_kutle_araligi_kg)/2
        if kod!='referans':
            assert p.kaynak.startswith('https://') and p.kullanilabilir_batarya_kwh is None
        for k in kapasiteler:
            a=arac_olustur(kod,k)
            assert a.kutle_kg==beklenen
            assert a.kullanilabilir_kapasite_kwh==soc_icin_kapasite(p,acik_kullanilabilir_kwh=k)
        print(f'{p.ad}: {beklenen:g} kg | deneysel kapasite: {kapasiteler} kWh')
        print(f'  Kaynak: {p.kaynak}')
    print('Araç kayıtları kaynaklarıyla tutarlı; fizik parametreleri ve kullanılabilir kapasite deneysel.')


def sarj_kaynak_denetimi(G,metin):
    reader=csv.DictReader(StringIO(metin.lstrip('\ufeff')))
    eksik=sorted(set(KONUM_CSV_ALANLARI)-set(reader.fieldnames or ()))
    rows=list(reader)
    adaylar=istasyon_eslestir(G,metin)
    meta_eksik=0
    for row in rows:
        url=urlparse(row.get('osm_link') or '')
        parca=url.path.strip('/').split('/')
        link_ok=(url.scheme=='https' and url.hostname=='www.openstreetmap.org'
                 and len(parca)==2 and parca[0] in ('node','way','relation')
                 and parca[1].isdigit()
                 and row.get('kimlik')==f'OSM_{parca[0]}_{parca[1]}')
        try:
            tarih=datetime.fromisoformat(row.get('indirme_utc') or '')
            tarih_ok=tarih.tzinfo is not None
        except ValueError:
            tarih_ok=False
        if not (link_ok and tarih_ok and row.get('kaynak')=='OPENSTREETMAP_DOGRULANMAMIS'):
            meta_eksik+=1
    say=Counter(a.durum for a in adaylar)
    return {'kayit':len(rows),'aday':say.get('OSM_ADAYI_DOGRULANMAMIS',0),
            'dagilim':dict(say),'izlenebilirlik_eksik':meta_eksik,'eksik_kolonlar':eksik}


def rota_denetle(G,yol,s,t,k,soc,rezerv,varis):
    assert yol[0]==s and yol[-1]==t
    assert all(G.has_edge(u,v) and G[u][v]['sure_s']>0 for u,v in zip(yol,yol[1:]))
    sonuc=yol_soc_kontrolu(G,yol,kullanilabilir_kapasite_kwh=k,
        baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv)
    assert sonuc.tamamlandi and sonuc.en_dusuk_soc_yuzde>=rezerv-1e-7
    assert math.isclose(sonuc.varis_soc_yuzde,varis,abs_tol=1e-6)
    assert sonuc.varis_soc_yuzde<=100+1e-7
    return sonuc


def sentetik_sarj_kabul():
    G=nx.DiGraph()
    for n in range(3):
        G.add_node(n,x=n*500.,y=0.,enlem=41.02,boylam=29.03+n*.006,yukseklik_m=0.)
    for u,v in ((0,1),(1,2)):
        G.add_edge(u,v,batarya_j=400*3600.,sure_s=50.,uzunluk_m=500.,oklid_m=500.,
                   dh_m=0.,hiz_kmh=36.,highway='residential')
    istasyon=sentetik_demo_istasyonu(G,(0,1,2))
    res=sarj_ve_direkt_karsilastir(G,0,2,kapasite_kwh=50,soc=21.2,rezerv=20,
        kutle_kg=1800,istasyonlar=(istasyon,),baz_yol=(0,1,2),model='kademeli')
    assert res['durum']=='YALNIZ_SARJLI_ADAY' and not res['direkt']['uygun']
    sec=res['secim']
    assert sec['istasyon_dugumu']==1 and sec['sarj_gucu_kw']==75
    rota_denetle(G,sec['rota1'],0,1,50,21.2,20,sec['istasyona_varis_soc'])
    rota_denetle(G,sec['rota2'],1,2,50,sec['sarj_hedef_soc'],20,sec['hedefe_varis_soc'])
    assert sec['sarj_dakika']>0 and sec['sarj_hedef_soc']>sec['istasyona_varis_soc']
    assert math.isclose(sec['toplam_dakika'],sec['yol_dakika']+sec['sarj_dakika'])
    print('Sentetik şarj: şarjsız yol elendi; iki bacak, rezerv ve şarj süresi doğrulandı.')


def gercek_kabul(G,s,t,kod,trafik):
    k=KAPASITELER[kod][0]
    a=arac_olustur(kod,k)
    H=dur_kalk_senaryosu_grafi(G,a,trafik,etkin=True)
    assert set(G.edges)==set(H.edges)
    assert all(d['sure_s']>0 and math.isfinite(d['batarya_j']) for _,_,d in H.edges(data=True))
    r=senaryo_grafi_od(H,s,t,a,50.,20.)
    assert r['durum']=='TAMAMLANDI'
    opt=r['soc_opt']
    fast=uc_hedef_stres_karsilastir(H,s,t,kapasite_kwh=k,baslangic_soc=50.,
        rezerv_soc=20.,kutle_kg=a.kutle_kg,sapmalar=(0.,),enerji_nominal=opt)
    f=fast['sonuclar'][0]
    if opt['durum']!='UYGUN' or f['hizli_durum']!='UYGUN':
        return f"EKSIK: eko {opt['durum']}, hızlı {f['hizli_durum']}"
    rota_denetle(H,opt['yol'],s,t,k,50.,20.,opt['varis_soc_yuzde'])
    rota_denetle(H,fast['hizli_yollar'][0.],s,t,k,50.,20.,f['hizli_varis_soc'])
    assert f['hizli_optimal_kanitli']
    assert f['hizli_dk']<=opt['sure_dk']+1e-7
    return f"UYGUN: eko {opt['sure_dk']:.2f} dk / hızlı {f['hizli_dk']:.2f} dk"


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--gercek-graf',action='store_true')
    args=ap.parse_args()
    print('1/3 — Araç kaynak kayıtları')
    arac_kaynak_denetimi()
    print('2/3 — Sentetik trafik, SoC ve şarj kabulü')
    sentetik_kontrol()
    sentetik_sarj_kabul()
    if not args.gercek_graf:
        print('Sentetik kabul başarılı. Gerçek veri denetimi için --gercek-graf kullanın.')
        return
    print('3/3 — Dört ilçe: yerel graf, rota ve OSM kaynak denetimi')
    ok=0; veri_eksik=0
    for ad,kod,trafik in zip(ILCELER,('referans','tesla','togg','referans'),
                             ('serbest','orta','yogun','yogun')):
        G=graf_ac(ROOT/'data'/'processed'/f'{ad}_enerji_dem30.pkl')
        od=ornek_odler(G,ana_bilesen_dugumleri(G),n=1)
        assert od, f'{ad}: seçilebilir rota yok'
        _,s,t=od[0]
        sonuc=gercek_kabul(G,s,t,kod,trafik)
        print(f'{ad}: {kod} / {trafik} — {sonuc}',flush=True)
        ok+=sonuc.startswith('UYGUN')
        p=ROOT/'data'/'charging'/f'{ad}_osm_sarj.csv'
        if p.is_file():
            audit=sarj_kaynak_denetimi(G,p.read_text(encoding='utf-8-sig'))
            print(f'  OSM: {audit}',flush=True)
            veri_eksik+=bool(audit['izlenebilirlik_eksik'] or audit['eksik_kolonlar'])
        else:
            print('  OSM listesi yok; gerçek istasyon iddiası yok.')
            veri_eksik+=1
    print(f'ROTA KABULÜ: {ok}/{len(ILCELER)} ilçe; OSM kaynak metaverisi eksik ilçe: {veri_eksik}.')
    print('OSM kaynak denetimi operatör erişimi, müsaitlik veya saha doğrulaması değildir.')
    if ok!=len(ILCELER):
        raise SystemExit('Kabul tamamlanmadı: rota arama sonuçlarını kontrol edin.')


if __name__=='__main__':
    main()
