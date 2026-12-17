"""P1 Pareto gerçek yol ağı duman doğrulaması (Model A, E1 OD çiftleri).

Örnek: python -u scripts/p1_gercek_dogrulama.py --ad uskudar --n-cift 2 --etiket duman1
Kapasite veya süre sınırı aşılırsa kontrollü başarısızlık raporlanır;
bu OD için eksik küme üzerinden dengeli rota seçilmez.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import pickle
import re
import sys
from pathlib import Path

import networkx as nx

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path:
    sys.path.insert(0,str(ROOT/'src'))

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.p1_gercek import e1_ciftlerini_sec, analize_et, ozetle
from evroute.p1_orneklem import tabakali_cift_sec
from collections import Counter
from evroute.rota_motoru import RotaMotoru


def hash_file(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(1048576),b''):
            h.update(data)
    return h.hexdigest()


def yaz_csv(p, satirlar):
    if not satirlar: raise ValueError('CSV boş olamaz')
    alanlar=sorted({k for d in satirlar for k in d})
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=alanlar)
        w.writeheader();w.writerows(satirlar)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ad',required=True,choices=['uskudar','kadikoy'])
    ap.add_argument('--n-cift',type=int,default=2,help='Her iki yön hesaplanır; varsayılan 2 grup = 4 OD')
    ap.add_argument('--etiket',default='duman1')
    ap.add_argument('--secim', choices=['duman', 'tabakali'], default='duman',
                    help='Varsayılan eski duman örneklemi; tabakali E1 18 tabakasını kapsar')
    ap.add_argument('--tohum-secim', type=int, default=42,
                    help='Tabakalı örnekleme için deterministik rastgele tohum')
    ap.add_argument('--max-etiket',type=int,default=25000)
    ap.add_argument('--saniye',type=float,default=30.,help='Her OD için süre bütçesi')
    a=ap.parse_args()
    if a.n_cift<1 or a.max_etiket<1 or not math.isfinite(a.saniye) or a.saniye<=0:
        ap.error('n-cift / max-etiket / saniye pozitif olmalı')
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',a.etiket):
        ap.error('Etiket yalnızca harf, sayı, _ veya - içermeli')

    e1_path=ROOT/'reports'/f'e1_ana_{a.ad}_ana_b1_s42_n300_rotalar.csv'
    graf_path=ROOT/'data'/'processed'/f'{a.ad}_enerji_dem30.pkl'
    for path in (e1_path,graf_path):
        if not path.is_file(): ap.error(f'Gerekli dosya bulunamadı: {path}')
    with e1_path.open('r',encoding='utf-8-sig',newline='') as f:
        e1_kayitlari=list(csv.DictReader(f))
        if a.secim=='tabakali':
            odler=tabakali_cift_sec(e1_kayitlari,a.n_cift,tohum=a.tohum_secim)
        else:
            odler=e1_ciftlerini_sec(e1_kayitlari,a.n_cift)
    with graf_path.open('rb') as f:
        g=pickle.load(f) # Yalnızca kendi projemizden, güvenilir PKL!
    if not isinstance(g,nx.DiGraph) or g.is_multigraph():
        raise ValueError('Gerçek enerji grafı yönlü DiGraph olmalı')
    if g.graph.get('arac') != REFERANS_ARAC.ad:
        raise ValueError('Graf referans araç profiliyle eşleşmiyor')
    dugumler={str(n):n for n in g.nodes}
    for od in odler:
        try:
            od['kaynak']=dugumler[str(od['kaynak'])]
            od['hedef']=dugumler[str(od['hedef'])]
        except KeyError as exc:
            raise ValueError(f'E1 OD düğümü enerji grafında yok: {exc}') from exc
    motor=RotaMotoru(g)

    out=ROOT/'reports';out.mkdir(exist_ok=True)
    prefix=f'p1_gercek_{a.ad}_{a.etiket}_n{len(odler)}'
    cp=out/f'{prefix}_sonuc.csv'
    jp=out/f'{prefix}_ozet.json'
    mp=out/f'{prefix}_manifest.json'
    pareto_path=out/f'{prefix}_pareto_noktalari.csv'
    if any(p.exists() for p in (cp,jp,mp,pareto_path)):
        raise SystemExit('Aynı rapor adı mevcut, üzerine yazılmadı. --etiket değiştirin.')

    satirlar=[]; pareto_satirlari=[]
    for i,od in enumerate(odler,1):
        r,rotalar=analize_et(g,od,motor=motor,max_etiket=a.max_etiket,zaman_siniri_s=a.saniye)
        denge_yol=r.pop('dengeli_yol',None)
        r.update({'ilce':a.ad,'sigma_m':30,'od_no':i,
                  'max_etiket':a.max_etiket,'zaman_siniri_s':a.saniye,
                  'orneklem_kati':od.get('orneklem_kati','')})
        satirlar.append(r)
        for j,pr in enumerate(rotalar):
            pareto_satirlari.append({
                'ilce':a.ad,'od_no':i,'pareto_no':j+1,
                'cift_grubu':r['cift_grubu'],'yon':r['yon'],
                'sure_dk':pr.sure_s/60,'enerji_wh':pr.enerji_j/3600,
                'dengeli':int(denge_yol==pr.yol),
                'yol_dugum_sayisi':len(pr.yol)})
        print(f"{a.ad} OD {i}/{len(odler)}: {r['durum']} | "
              f"Pareto={r['pareto_adet']} | {r['pareto_saniye']:.2f} sn",flush=True)

    ozet=ozetle(satirlar)
    kat_dagilimi = Counter(str(r.get('orneklem_kati','')) for r in odler if r['yon']=='ileri')
    basarisiz_katlar = Counter(str(r.get('orneklem_kati','')) for r in satirlar if r['durum']!='DOGRULANDI')
    ozet.update({'ilce':a.ad,'sigma_m':30,'n_cift':a.n_cift,'sinir_etiket':a.max_etiket,
                 'secim_turu':a.secim,'secim_tohum':a.tohum_secim if a.secim=='tabakali' else None,
                 'tabaka_sayisi':len(kat_dagilimi),
                 'tabaka_cift_dagilimi':dict(sorted(kat_dagilimi.items())),
                 'basarisiz_od_tabaka_dagilimi':dict(sorted(basarisiz_katlar.items())),
                 'sinir_saniye':a.saniye,
                 'toplam_pareto_yolu':len(pareto_satirlari)})
    yaz_csv(cp,satirlar)
    # Pareto noktalarını tek CSV'de sakla; OD yanıtında tüm yolların düğüm kimliklerini
    # gerekmedikçe saklamayarak çok büyük dosyalardan kaçınıyoruz.
    if pareto_satirlari:
        yaz_csv(pareto_path,pareto_satirlari)
    jp.write_text(json.dumps(ozet,indent=2,ensure_ascii=False),encoding='utf-8')
    manifest={
        'asama':'P1 gerçek ağ duman doğrulaması',
        'durum': 'TAMAMLANDI' if ozet['tam_kume_kapisi']=='GECTI' else 'SINIRLAR_ASILDI',
        'ilce':a.ad,'orneklem_turu': ('E1 18 tabakalı stres seçimi' if a.secim=='tabakali'
                                    else 'E1 300 OD içinden deterministik duman seçimi'),
        'secim_turu':a.secim,'secim_tohum':a.tohum_secim if a.secim=='tabakali' else None,
        'e1_csv_sha256':hash_file(e1_path),'enerji_graf_sha256':hash_file(graf_path),
        'kod_sha256':hash_file(Path(__file__)),
        'pareto_modul_sha256':hash_file(ROOT/'src'/'evroute'/'pareto_rota.py'),
        'sonuc_sha256':hash_file(cp),'ozet_sha256':hash_file(jp),
        'pareto_noktalar_sha256':hash_file(pareto_path) if pareto_satirlari else None,
        'zaman_utc':datetime.now(timezone.utc).isoformat(),
        'uyari':'SoC, şarj, trafik ve saha doğrulaması yok; dengeli kuralı danışman onayı bekliyor.'}
    mp.write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f"SONUC: {ozet['tam_kume_kapisi']} ({ozet['dogrulanan_od']}/{ozet['test_edilen_od']} OD)")
    print('DOSYALAR:',cp,jp,mp,sep='\n')
    if pareto_satirlari: print('PARETO NOKTALARI:',pareto_path)
    if ozet['tam_kume_kapisi']!='GECTI':
        print('UYARI: Sınır aşan OD için tam Pareto kümesi ve dengeli rota raporlanmadı;'
              ' sonraki aşamada performans stratejisi gerekli.')


if __name__=='__main__':main()
