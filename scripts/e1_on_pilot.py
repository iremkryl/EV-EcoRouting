"""E1'in tekrarlanabilir ÖN-PİLOTU: referans araç, Model A, TOPLAMSAL.

BİLİMSEL UYARI: Bu script E1'in nihai istatistiksel deneyi DEĞİLDİR.
- OD örneklemi pilot amaçlıdır; veri/süre/tasarruf popülasyonu temsil etmez.
- Negatif maliyet ve SOC doyumu ayrı ele alınır; yüzde yalnızca uygun koşullarda.
- Düz-dünya denetimi dh=0 senaryosunu yeniden optimize eder, nedensel ayrıştırma değildir.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import pickle
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.e1_oncul import (ortak_guclu_bilesen, od_ornekle, duz_dunya_kontrolu)
from evroute.rota_motoru import RotaMotoru, rota_ozeti, yol_maliyeti
from evroute.rota_olcutleri import tasarruf_olcutleri
from evroute.yol_algoritmalari import bellman_ford


def sha256(p: Path):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def yuzdelik(vals, pct):
    if not vals: return None
    s = sorted(float(x) for x in vals)
    k = (len(s)-1)*pct/100
    i = int(k)
    return s[i] if i == len(s)-1 else s[i]*(1-(k-i)) + s[i+1]*(k-i)


def rapor(graflar, n_od: int, tohum: int, n_oracle: int = 2, min_m: float = 800):
    """Ön pilotu işletir. Yalnızca saf Python veri döndürür, dosya yazmaz."""
    scc=ortak_guclu_bilesen(graflar)
    G0=next(iter(graflar.values()))
    odler=od_ornekle(G0,scc,n_od,tohum,min_m)
    satirlar=[]; oracle_toplam=oracle_hata=0
    for sigma, G in sorted(graflar.items()):
        if G.graph.get('arac') != REFERANS_ARAC.ad:
            raise ValueError(f"sigma={sigma}: araç profili farklı ({G.graph.get('arac')})")
        motor=RotaMotoru(G, REFERANS_ARAC)
        for i,(tur,s,t) in enumerate(odler):
            h=motor.en_hizli(s,t)
            k=motor.en_kisa(s,t)
            e=motor.en_ekonomik(s,t)
            if any(x is None for x in (h,k,e)):
                raise ValueError(f"OD erişim sorunu: {s}->{t}")
            oh,ok,oe=(rota_ozeti(G,x.yol) for x in (h,k,e))
            v=tasarruf_olcutleri(G,h.yol,e.yol,REFERANS_ARAC)
            duz=duz_dunya_kontrolu(G,s,t,h.yol)
            fazla=oe['sure_s']-oh['sure_s']
            if fazla < -1e-5 or v['tasarruf_j'] < -1e-5:
                raise AssertionError(f"Optimum sıralaması tutarsız {s}->{t}")
            if i < n_oracle:
                b=bellman_ford(G,s,t,'batarya_j')
                oracle_toplam+=1
                if b is None or not math.isclose(b.maliyet,yol_maliyeti(G,e.yol,'batarya_j'),rel_tol=1e-9,abs_tol=1e-4):
                    oracle_hata+=1
            satirlar.append({
                'ilce':G.graph.get('ilce',''), 'sigma_m':sigma, 'tohum':tohum,
                'od_no':i, 'od_tur':tur, 'kaynak':s,'hedef':t,
                'kus_ucusu_m':math.hypot(float(G.nodes[s]['x'])-float(G.nodes[t]['x']),float(G.nodes[s]['y'])-float(G.nodes[t]['y'])),
                'hizli_mesafe_km':oh['mesafe_m']/1000, 'hizli_sure_dk':oh['sure_s']/60,
                'hizli_enerji_wh':oh['batarya_j']/3600,
                'kisa_mesafe_km':ok['mesafe_m']/1000,'kisa_sure_dk':ok['sure_s']/60,
                'kisa_enerji_wh':ok['batarya_j']/3600,
                'eko_mesafe_km':oe['mesafe_m']/1000,'eko_sure_dk':oe['sure_s']/60,
                'eko_enerji_wh':oe['batarya_j']/3600,
                'eko_negatif_kenar':oe['n_negatif_enerjili_kenar'],
                'tasarruf_wh':v['tasarruf_wh'],'tasarruf_norm':v['tasarruf_norm'],
                'tasarruf_yuzde_kosullu':v['tasarruf_yuzde'] if v['tasarruf_yuzde'] is not None else '',
                'eko_ek_sure_dk':fazla/60,
                'duz_dunya_tasarruf_wh':duz['duz_tasarruf_wh'],
                'hizli_eko_ayni':int(tuple(h.yol)==tuple(e.yol)),
                'eko_yol_ozet_hash':hashlib.sha256(repr(tuple(e.yol)).encode('utf-8')).hexdigest()[:16],
                'optimizasyon':'TOPLAMSAL','enerji_modeli':'A-UC_NOKTA',
            })
    if oracle_hata:
        raise ValueError(f"Oracle uyumsuzluğu {oracle_hata}/{oracle_toplam}")
    grupla={}
    for sigma in sorted(graflar):
        r=[x for x in satirlar if x['sigma_m']==sigma]
        saves=[float(x['tasarruf_wh']) for x in r]
        times=[float(x['eko_ek_sure_dk']) for x in r]
        grupla[str(sigma)]={
            'n_od':len(r),
            'tasarruf_wh_medyan':statistics.median(saves),
            'tasarruf_wh_p90':yuzdelik(saves,90),
            'ek_sure_dk_medyan':statistics.median(times),
            'hizli_eko_ayni_pay':sum(x['hizli_eko_ayni'] for x in r)/len(r),
            'kosullu_tasarruf_orani_hesaplanabilir_od':sum(x['tasarruf_yuzde_kosullu']!='' for x in r),
        }
    return satirlar,{
        'n_od':len(odler),'n_sigma':len(graflar), 'en_buyuk_guclu_bilesen_dugum':len(scc),
        'oracle_uyum':oracle_toplam-oracle_hata,'oracle_test':oracle_toplam,
        'sigma_ozetleri':grupla,'uyari':'KEŞİFSEL E1 ÖN-PİLOT. Saha ölçümü değildir. Model A, TOPLAMSAL; SoC ve şarj kısıtı optimize edilmedi.',
    }


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ad',choices=('uskudar','kadikoy'),required=True)
    ap.add_argument('--n-cift',type=int,default=12)
    ap.add_argument('--tohum',type=int,default=42)
    ap.add_argument('--sigmalar',nargs='+',type=int,choices=(0,30,45),default=[0,30,45])
    ap.add_argument('--oracle',type=int,default=2)
    ap.add_argument('--min-m',type=float,default=800)
    ap.add_argument('--etiket',default='ilk')
    a=ap.parse_args()
    if a.n_cift<1 or a.oracle<0 or not a.etiket.replace('_','').isalnum():
        ap.error('Geçerli n-cift, oracle ve kısa etiket girin')
    indir=ROOT/'data'/'processed'
    graph_paths={s:indir/f'{a.ad}_enerji_dem{s}.pkl' for s in sorted(set(a.sigmalar))}
    for path in graph_paths.values():
        if not path.is_file():
            ap.error(f'Önceden hazırlanmış enerji grafı yok: {path.name}')
    graflar={}
    for sigma,p in graph_paths.items():
        with p.open('rb') as f: g=pickle.load(f)
        if not isinstance(g,nx.DiGraph) or g.is_multigraph():
            raise ValueError(f'Güvenilir DiGraph bekleniyor: {p.name}')
        graflar[sigma]=g
    satirlar,ozet=rapor(graflar,a.n_cift,a.tohum,a.oracle,a.min_m)
    out=ROOT/'reports'
    out.mkdir(parents=True,exist_ok=True)
    prefix=f'e1_onpilot_{a.ad}_{a.etiket}_s{a.tohum}'
    hedefler=[out/f'{prefix}_{name}' for name in ('rotalar.csv','ozet.json','manifest.json')]
    if any(p.exists() for p in hedefler):
        raise SystemExit('Bu etiketle rapor zaten var; kayıp önlemek için --etiket değiştirin')
    csv_path, ozet_path, manifest_path=hedefler
    with csv_path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(satirlar[0]));writer.writeheader();writer.writerows(satirlar)
    ozet_path.write_text(json.dumps(ozet,ensure_ascii=False,indent=2),encoding='utf-8')
    manifest={
        'asama':'E1 ön-pilot', 'etiket':a.etiket,'ad':a.ad,'tohum':a.tohum,
        'n_cift':a.n_cift,'sigmalar':list(graph_paths),
        'arac':REFERANS_ARAC.ad,'model':'A-UC_NOKTA','optimizasyon':'TOPLAMSAL',
        'kaynaklar_sha256':{p.name:sha256(p) for p in graph_paths.values()},
        'kod_sha256':sha256(Path(__file__).resolve()),
        'csv_sha256':sha256(csv_path),'rapor_sha256':sha256(ozet_path),
        'olusturuldu_utc':datetime.now(timezone.utc).isoformat(),
    }
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"TAMAMLANDI: {a.ad}, {ozet['n_od']} OD x {ozet['n_sigma']} DEM = {len(satirlar)} ön-pilot rota karşılaştırması")
    print(f"ORACLE: {ozet['oracle_uyum']}/{ozet['oracle_test']}")
    for s,d in ozet['sigma_ozetleri'].items():
        print(f"sigma={s}: tasarruf medyan {d['tasarruf_wh_medyan']:.2f} Wh, ek süre medyan {d['ek_sure_dk_medyan']:.2f} dk")
    print('DOSYALAR:',*[str(p) for p in hedefler],sep='\n - ')
    print('UYARI: E1 nihai sonuçları değildir; saha tüketim doğrulaması yoktur.')

if __name__=='__main__':
    main()
