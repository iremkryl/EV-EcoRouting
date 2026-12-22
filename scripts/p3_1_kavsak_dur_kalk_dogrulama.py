"""Kavşak modeli: önce sentetik ağ, sonra isteğe bağlı dört yerel pilot ilçe.

Canlı trafik/ölçülmüş tüketim değil. Yerel graf dosyalarına yazılmaz.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))

import networkx as nx
from evroute.kavsak_modeli import (dur_kalk_senaryosu_grafi, rota_kavsak_ozeti,
                                   KAVSAK_SENARYOLARI)
from evroute.p2_4_entegrasyon import arac_olustur, trafik_senaryosu_grafi, senaryo_grafi_od
from evroute.soc_kolay_ui import rota_hizlari_dogrula
from evroute.p2_9_karsilastirma import uc_hedef_stres_karsilastir
from evroute.pilot_kapsam_denetimi import ILCELER, topoloji_ayni
from evroute.pilot_servis import graf_ac, ana_bilesen_dugumleri, ornek_odler
from evroute.soc_simulasyon import yol_soc_kontrolu


def ornek_kavsak_grafi():
    G = nx.DiGraph()
    for n, x, y in ((0,0,0),(1,100,0),(2,200,0),(3,100,100)):
        G.add_node(n,x=x,y=y,enlem=41+y/100000,boylam=29+x/100000,yukseklik_m=0.)
    for u,v,L in ((0,1,100),(1,2,100),(0,2,210),(1,3,100)):
        G.add_edge(u,v,uzunluk_m=L,dh_m=0.,hiz_kmh=36.,highway='residential',
                   sure_s=0.,batarya_j=0.,oklid_m=math.hypot(
                       G.nodes[u]['x']-G.nodes[v]['x'],G.nodes[u]['y']-G.nodes[v]['y']))
    return G


def _dogrula(G, B, H, arac, trafik):
    """Kontrol: temel fizik + açık ek bileşenler ve değişmeyen topoloji."""
    assert topoloji_ayni(G,H) and topoloji_ayni(B,H)
    rota_hizlari_dogrula(G,B,trafik,arac)
    kavsakli=0
    for u,v,d in H.edges(data=True):
        eski=B[u][v]
        assert d['hiz_kmh']==eski['hiz_kmh'] and d['dh_m']==eski['dh_m']
        typ=d['kavsak_turu']
        p,wait=KAVSAK_SENARYOLARI[trafik].get(typ,(0.,0.))
        assert typ=='yok' or typ in KAVSAK_SENARYOLARI[trafik]
        dur_kalk = p*.5*arac.kutle_kg*(eski['hiz_kmh']/3.6)**2*(
            1./arac.tahrik_verimi-arac.rejen_verimi)
        bekleme=p*wait
        ek=dur_kalk+bekleme*arac.yardimci_guc_w
        for key,expected in (
            ('hareket_s',eski['sure_s']),('hareket_j',eski['batarya_j']),
            ('bekleme_s',bekleme),('dur_kalk_j',dur_kalk),
            ('bekleme_j',bekleme*arac.yardimci_guc_w),
            ('kavsak_ek_j',ek),('sure_s',eski['sure_s']+bekleme),
            ('batarya_j',eski['batarya_j']+ek)):
            assert math.isclose(d[key],expected,rel_tol=1e-9,abs_tol=1e-7),f'{u}->{v}: {key}'
        assert d['sure_s']>0 and ek>=0
        kavsakli+=typ!='yok'
    return kavsakli


def denetle(G, s, t, ad):
    arac=arac_olustur('referans',50.)
    out=[]
    onceki_hizli=None
    for trafik in ('serbest','orta','yogun'):
        B=trafik_senaryosu_grafi(G,arac,trafik)
        H=dur_kalk_senaryosu_grafi(G,arac,trafik)
        n=_dogrula(G,B,H,arac,trafik)
        baz=senaryo_grafi_od(B,s,t,arac,25.,20.)
        r=senaryo_grafi_od(H,s,t,arac,25.,20.)
        assert baz['durum']==r['durum']=='TAMAMLANDI'
        assert r['hizli']['sure_dk']+1e-8>=baz['hizli']['sure_dk']
        assert r['eko']['enerji_wh']+1e-7>=baz['eko']['enerji_wh']
        if onceki_hizli is not None:
            assert r['hizli']['sure_dk']+1e-7>=onceki_hizli
        onceki_hizli=r['hizli']['sure_dk']
        opt=r['soc_opt']
        fast=uc_hedef_stres_karsilastir(H,s,t,kapasite_kwh=50.,baslangic_soc=25.,
            rezerv_soc=20.,kutle_kg=arac.kutle_kg,sapmalar=(0.,),enerji_nominal=opt)
        f=fast['sonuclar'][0]
        for yol in ([opt['yol']] if opt['durum']=='UYGUN' else []) + (
                [fast['hizli_yollar'][0.]] if f['hizli_durum']=='UYGUN' else []):
            c=yol_soc_kontrolu(H,yol,kullanilabilir_kapasite_kwh=50.,
                baslangic_soc_yuzde=25.,rezerv_soc_yuzde=20.)
            assert c.tamamlandi and c.en_dusuk_soc_yuzde>=20.-1e-8
        # Sabit temel ekonomik güzergâhta fark; farklı rota sonuçlarını karıştırma.
        d=rota_kavsak_ozeti(H,baz['eko']['yol'])
        satir={'ilce':ad,'trafik':trafik,'kenar':G.number_of_edges(),
            'kavsak_etkili_kenar':n,'temel_hizli_dk':round(baz['hizli']['sure_dk'],3),
            'kavsakli_hizli_dk':round(r['hizli']['sure_dk'],3),
            'sabit_eko_yolda_ek_bekleme_dk':round(d['bekleme_dk'],3),
            'sabit_eko_yolda_ek_enerji_wh':round(d['ek_enerji_wh'],3),
            'soc_eko':opt['durum'],'soc_hizli':f['hizli_durum']}
        out.append(satir)
        print(f"  {ad:9s} {trafik:7s} | {n}/{G.number_of_edges()} etkili kenar | "
              f"hızlı {satir['temel_hizli_dk']:.2f} → {satir['kavsakli_hizli_dk']:.2f} dk | "
              f"sabit eko yolda +{d['bekleme_dk']:.2f} dk / +{d['ek_enerji_wh']:.1f} Wh | "
              f"SoC {opt['durum']}/{f['hizli_durum']}",flush=True)
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gercek-graf',action='store_true')
    p.add_argument('--ilce',choices=ILCELER)
    p.add_argument('--rapor',type=Path,help='İsteğe bağlı yeni JSON dosyası (üzerine yazılmaz)')
    a=p.parse_args()
    if a.ilce and not a.gercek_graf:
        p.error('--ilce için --gercek-graf gerekli')
    if a.rapor and a.rapor.exists():
        p.error(f'Rapor zaten mevcut: {a.rapor}')
    print('1/2 — Sentetik kavşak kontrolü')
    G=ornek_kavsak_grafi()
    sentetik=denetle(G,0,2,'sentetik')
    assert all(r['kavsak_etkili_kenar']>0 for r in sentetik)
    print('2/2 — Dört ilçe kontrolü' if a.gercek_graf else '2/2 — Yerel pilot kontrolü atlandı')
    rows=[]
    if a.gercek_graf:
        for ad in ((a.ilce,) if a.ilce else ILCELER):
            G=graf_ac(ROOT/'data'/'processed'/f'{ad}_enerji_dem30.pkl')
            od=ornek_odler(G,ana_bilesen_dugumleri(G))
            if not od:
                raise ValueError(f'{ad}: örnek rota yok')
            _,s,t=od[0]
            rows.extend(denetle(G,s,t,ad))
    if a.rapor:
        a.rapor.parent.mkdir(parents=True,exist_ok=True)
        with a.rapor.open('x',encoding='utf-8') as f:
            json.dump({'model':'Varsayımsal L1 kavşak senaryosu; saha ölçümü değil.',
                       'sentetik':sentetik,'pilot':rows},f,ensure_ascii=False,indent=2)
        print('Rapor:',a.rapor.resolve())
    print(f'BAŞARILI — {len(rows)} gerçek graf senaryosu; model içi kontrol.')

if __name__=='__main__':
    main()
