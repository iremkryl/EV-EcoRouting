"""Tek İstanbul il ağı: OSM, DEM, enerji, şarj ve gerçek rota kabulü.

Mevcut pilot verilerine dokunmaz. İndirme yalnız --hazirla veya --sadece-sarj ile başlar.
"""
from __future__ import annotations
import argparse
import gc
import json
import os
import pickle
import sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.istanbul_kapsam import (ISTANBUL_SORGU,il_siniri_dogrula,konum_esle,
    sehir_ornekleri,CAPALAR,veri_hazir)


def atomik_yaz(path, yaz):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    tmp=path.with_name(path.stem+'.part'+path.suffix)
    try:
        yaz(tmp)
        if path.exists():
            raise FileExistsError(path)
        os.replace(tmp,path)
    finally:
        if tmp.exists():
            tmp.unlink()


def sarj_hazirla(root=ROOT):
    from shapely import wkt
    from evroute.istanbul_sarj_indir import indir
    from evroute.p2_4_entegrasyon import csv_metni
    root=Path(root)
    path=root/'data'/'charging'/'istanbul_osm_sarj.csv'
    if path.exists():
        print(f'OSM şarj listesi zaten var: {path}',flush=True)
        return
    sinir=json.loads((root/'data'/'raw'/'istanbul_il_siniri.json').read_text(encoding='utf-8'))
    polygon=il_siniri_dogrula(wkt.loads(sinir['wkt']))
    rows,url=indir(sinir,polygon)
    atomik_yaz(path,lambda f:f.write_text(csv_metni(rows),encoding='utf-8-sig'))
    print(f'OSM: {len(rows)} kayıt | {url} | {path}',flush=True)
    print('Way/relation koordinatları yaklaşıktır; gerçek giriş, güç ve erişim doğrulaması değildir.',flush=True)


def hazirla(root=ROOT):
    import osmnx as ox
    from shapely import wkt
    from evroute.graf_hazirlama import cokluyu_tekle,utm_ekle,yukseklik_ekle,egim_ekle
    from evroute.dem_karolari import gerekli_karolar,indir,kaynak_kaydi_yaz,karo_dosyasi_bul
    from evroute.gercek_dem import graf_siniri,dem_yukle_graf_icin
    from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
    from evroute.enerji_modeli import REFERANS_ARAC
    from evroute.sentetik_ikiz import varyant_grafi
    import numpy as np
    root=Path(root)
    raw=root/'data'/'raw'/'istanbul_yol_agi.graphml'
    sinir=root/'data'/'raw'/'istanbul_il_siniri.json'
    yuksek=root/'data'/'processed'/'istanbul_yuksek.pkl'
    enerji=root/'data'/'processed'/'istanbul_enerji_dem30.pkl'
    sarj=root/'data'/'charging'/'istanbul_osm_sarj.csv'
    ox.settings.use_cache=True
    ox.settings.requests_timeout=600
    if not sinir.exists():
        if raw.exists() or yuksek.exists() or enerji.exists():
            raise ValueError('İstanbul grafı var ancak sınır kaynak kaydı yok; kökenini kontrol edin.')
        print('1/5 — İstanbul il sınırı alınıyor',flush=True)
        sorgu=ISTANBUL_SORGU
        try:
            geo=ox.geocode_to_gdf(sorgu).to_crs('EPSG:4326')
            p=il_siniri_dogrula(geo.geometry.iloc[0])
        except (ValueError,IndexError):
            sorgu='İstanbul, Türkiye'
            geo=ox.geocode_to_gdf(sorgu).to_crs('EPSG:4326')
            p=il_siniri_dogrula(geo.geometry.iloc[0])
        row=geo.iloc[0]
        data={'sorgu':sorgu,'osm_id':str(row.get('osm_id','')),
              'osm_type':str(row.get('osm_type','')),'wkt':p.wkt,
              'utc':datetime.now(timezone.utc).isoformat()}
        atomik_yaz(sinir,lambda f:f.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8'))
    p=il_siniri_dogrula(wkt.loads(json.loads(sinir.read_text(encoding='utf-8'))['wkt']))
    if not raw.exists():
        print('2/5 — OSM sürüş ağı indiriliyor; büyük ağ, uzun sürebilir',flush=True)
        M=ox.graph_from_polygon(p,network_type='drive',retain_all=True,simplify=True)
        atomik_yaz(raw,lambda f:ox.save_graphml(M,filepath=f))
        del M;gc.collect()
    if not yuksek.exists() and not enerji.exists():
        print('3/5 — DEM ve yükseklik hazırlanıyor',flush=True)
        M=ox.load_graphml(raw)
        G=cokluyu_tekle(M)
        for n,d in M.nodes(data=True):
            if d.get('highway') is not None:
                G.nodes[n]['highway']=d['highway']
        del M;gc.collect()
        for la,lo in gerekli_karolar(*graf_siniri(G)):
            if karo_dosyasi_bul(la,lo) is None:
                karo,url=indir(la,lo)
                kaynak_kaydi_yaz(karo,url)
        utm_ekle(G)
        dem=dem_yukle_graf_icin(G)
        yukseklik_ekle(G,dem);egim_ekle(G)
        atomik_yaz(yuksek,lambda f:_pickle(f,G))
        del G,dem;gc.collect()
    if not enerji.exists():
        print('4/5 — 30 m yumuşatılmış enerji grafı hazırlanıyor',flush=True)
        with yuksek.open('rb') as f:G=pickle.load(f)
        dem=dem_yukle_graf_icin(G)
        lat0=float(np.mean([d['enlem'] for _,d in G.nodes(data=True)]))
        V=varyant_grafi(G,dem,'dem',30.,lat0)
        V.graph['kapsam']='istanbul'
        enerji_ozniteliklerini_ekle(V,REFERANS_ARAC,1.)
        atomik_yaz(enerji,lambda f:_pickle(f,V))
        del G,V,dem;gc.collect()
    if not sarj.exists():
        print('5/5 — İl genelindeki OSM şarj kayıtları alınıyor',flush=True)
        try:
            sarj_hazirla(root)
        except Exception as exc:
            print(f'OSM şarj listesi hazırlanamadı: {exc}. Rota verileri korunuyor; --sadece-sarj ile yeniden deneyin.',flush=True)
    print('İstanbul veri hazırlığı tamamlandı; aşağıdaki kabul sonucu esas alınır.',flush=True)


def _pickle(path,obj):
    with path.open('wb') as f:pickle.dump(obj,f,protocol=pickle.HIGHEST_PROTOCOL)


def kabul(root=ROOT):
    from evroute.pilot_servis import graf_ac,DugumIndeksi,ana_bilesen_dugumleri,rota_hesapla
    from evroute.pilot_kapsam_denetimi import graf_ozeti
    from evroute.rota_motoru import yol_gecerli_mi
    from p3_3_final_kabul import gercek_kabul,sarj_kaynak_denetimi
    root=Path(root)
    if not veri_hazir(root,'istanbul'):
        raise FileNotFoundError('İstanbul enerji grafı eksik: --hazirla ile oluşturun.')
    G=graf_ac(root/'data'/'processed'/'istanbul_enerji_dem30.pkl')
    audit=graf_ozeti(G)
    print('Graf kalite:',audit,flush=True)
    assert not audit['eksik_veya_gecersiz_kenar']
    scc=ana_bilesen_dugumleri(G)
    idx=DugumIndeksi.olustur(G,scc)
    for ad,coord in CAPALAR.items():
        # Ayrı ada bileşenleri dahil; kara ana bileşeninden uzaktaki adalar hata değildir.
        if ad=='Adalar':continue
        _,d=konum_esle(idx,*coord)
        print(f'{ad}: ana yol ağına {d:.0f} m',flush=True)
    try:
        _,ada_d=konum_esle(DugumIndeksi.olustur(G),*CAPALAR['Adalar'])
        print(f'Adalar: tüm sürüş ağına {ada_d:.0f} m; ana kara bağlantısı varsayılmıyor.',flush=True)
    except ValueError as exc:
        print(f'Adalar konum kontrolü: {exc} (OSM drive erişim kısıtları olabilir).',flush=True)
    examples=sehir_ornekleri(idx)
    assert len(examples)==6,'Örnek şehir güzergâhları eksik'
    for label,s,t in (examples[0],examples[1],examples[2]):
        result=rota_hesapla(G,s,t)
        rr=result['rotalar']
        for rota in rr.values():
            assert yol_gecerli_mi(G,rota['yol'],s,t)
        assert rr['eko']['enerji_wh']<=rr['hizli']['enerji_wh']+1e-5
        assert rr['hizli']['sure_s']<=rr['eko']['sure_s']+1e-5
        print(f'{label}: eko {rr["eko"]["enerji_wh"]:.1f} Wh | hızlı {rr["hizli"]["sure_s"]/60:.1f} dk',flush=True)
    label,s,t=examples[0]
    res=gercek_kabul(G,s,t,'referans','orta')
    print(f'SoC / {label}: {res}',flush=True)
    f=root/'data'/'charging'/'istanbul_osm_sarj.csv'
    if f.exists():
        sarj=sarj_kaynak_denetimi(G,f.read_text(encoding='utf-8-sig'))
        print('OSM şarj:',sarj,flush=True)
    else:
        sarj=None
        print('OSM şarj listesi eksik; aday uydurulmadı.',flush=True)
    print('Şehir temel rota kabulü: 3/3. SoC ve OSM kaynak sonucu ayrıca değerlendirilir.')
    if not res.startswith('UYGUN') or sarj is None or sarj['izlenebilirlik_eksik'] or sarj['eksik_kolonlar']:
        raise SystemExit('Nihai şehir kabulü eksik: yukarıdaki ayrıntılara bakın.')
    print('ISTANBUL_KABUL_BASARILI — model içi kontrol; saha doğrulaması değildir.')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--hazirla',action='store_true')
    ap.add_argument('--sadece-hazirla',action='store_true')
    ap.add_argument('--sadece-sarj',action='store_true',help='Yalnız OSM şarj listesi; graf ve DEM değiştirilmez.')
    args=ap.parse_args()
    if args.sadece_sarj:
        if args.hazirla or args.sadece_hazirla:
            ap.error('--sadece-sarj tek başına kullanılmalı')
        try:
            sarj_hazirla()
        except Exception as exc:
            raise SystemExit(f'OSM şarj listesi hazırlanamadı: {exc}. Rota verileri korunuyor.') from None
        return
    if args.sadece_hazirla and not args.hazirla:ap.error('--sadece-hazirla için --hazirla gerekli')
    if args.hazirla:hazirla()
    if not args.sadece_hazirla:kabul()
if __name__=='__main__':main()
