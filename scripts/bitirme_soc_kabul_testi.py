"""Bitirme SoC / trafik uçtan uca kontrolü. Harici API erişimi gerekmez.

Önce sentetik ağda hız, enerji, rezerv, yeniden hesaplama ve yönlülük;
--gercek-graf ile ayrıca yerel pilot verilere bağlı üç trafik senaryosu.
"""
from __future__ import annotations
import argparse
import math
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import networkx as nx

from evroute.p2_4_entegrasyon import (arac_olustur,trafik_senaryosu_grafi,
                                     senaryo_grafi_od)
from evroute.soc_kolay_ui import rota_hizlari_dogrula,trafik_anlatimi
from evroute.soc_simulasyon import yol_soc_kontrolu


def ornek_graf():
    G=nx.DiGraph()
    for n in (0,1,2):
        G.add_node(n,yukseklik_m=0.,enlem=41.0+n*.001,boylam=29.+n*.001,
                   x=n*100.,y=n*100.)
    for u,v,dist,typ,hiz in ((0,1,500,'residential',30.),
                            (1,2,500,'residential',30.),
                            (0,2,1450,'primary',50.),
                            (2,0,1450,'primary',50.),
                            (1,0,500,'residential',30.),
                            (2,1,500,'residential',30.)):
        G.add_edge(u,v,uzunluk_m=dist,dh_m=0.,hiz_kmh=hiz,
                   highway=typ,sure_s=0.,batarya_j=0.,oklid_m=500. if (u,v) != (0,2) and (u,v) != (2,0) else 1400.)
    return G


def sentetik_kontrol():
    G=ornek_graf();arac=arac_olustur('referans',50.)
    speeds=[]; times=[];energy=[]
    for trafik in ('serbest','orta','yogun'):
        H=trafik_senaryosu_grafi(G,arac,trafik)
        denetim=rota_hizlari_dogrula(G,H,trafik,arac)
        assert denetim['dogrulanan_kenar']==6
        speeds.append((H[0][2]['hiz_kmh'],H[0][1]['hiz_kmh']))
        times.append(H[0][1]['sure_s']);energy.append(H[0][1]['batarya_j'])
        assert H[0][1]['sure_s']>0
        print(f'  {trafik:<8}: ana yol {speeds[-1][0]:6.2f} km/sa; '
              f'yerel yol {speeds[-1][1]:6.2f} km/sa; '
              f'yerel 500 m {times[-1]:6.1f} sn')
    assert speeds==[(50.,30.),(42.5,21.),(32.5,13.5)]
    assert times[0]<times[1]<times[2]
    assert len(set(round(e,3) for e in energy))==3
    # Trafik katsayısı iki kez uygulanmamalı; önceki senaryo ile özgün graf değişmez.
    orta=trafik_senaryosu_grafi(G,arac,'orta')
    tekrar=trafik_senaryosu_grafi(orta,arac,'orta')
    yogun=trafik_senaryosu_grafi(orta,arac,'yogun')
    assert math.isclose(tekrar[0][1]['hiz_kmh'],21.)
    assert math.isclose(yogun[0][1]['hiz_kmh'],13.5)
    assert G[0][1]['hiz_kmh']==30.
    print('  ✓ Trafik hızı, süre, enerji tekrar-hesabı, kaynak grafı koruma')
    # İlk deneme yüksek pil: uygun SoC; ikinci deneme rezervde pil: pozitif tüketim -> uygun değil.
    H=trafik_senaryosu_grafi(G,arac,'serbest')
    r=senaryo_grafi_od(H,0,2,arac,25.,20.)
    assert r['durum']=='TAMAMLANDI' and r['soc_opt']['durum']=='UYGUN'
    low=senaryo_grafi_od(H,0,2,arac,20.,20.)
    assert low['soc_opt']['durum']!='UYGUN'
    assert low['hizli']['uygun'] is False and low['eko']['uygun'] is False
    print('  ✓ %25 dolu bataryayla uygun yol; %20 pil + %20 rezervde rota elendi')
    # Dolu bataryada inişin model negatif kenar maliyeti depolanamaz (saturasyon).
    S=nx.DiGraph()
    S.add_edge('a','b',batarya_j=-36000.,sure_s=60.,uzunluk_m=100.)
    c=yol_soc_kontrolu(S,('a','b'),kullanilabilir_kapasite_kwh=50.,
                       baslangic_soc_yuzde=100.,rezerv_soc_yuzde=20.)
    assert c.tamamlandi and math.isclose(c.varis_soc_yuzde,100.)
    assert math.isclose(c.toplam_depolanan_rejen_kaybi_wh,10.)
    print('  ✓ %100 bataryada 10 Wh geri kazanım depolanmıyor')
    return True


def gercek_graf_kontrol(ilceler=('uskudar','kadikoy')):
    from evroute.pilot_servis import (graf_ac,ana_bilesen_dugumleri,ornek_odler)
    for ad in ilceler:
        path=ROOT/'data'/'processed'/f'{ad}_enerji_dem30.pkl'
        if not path.exists():
            raise FileNotFoundError(f'{ad}: gerçek pilot grafı bulunamadı: {path}')
        G=graf_ac(path)
        examples=ornek_odler(G,ana_bilesen_dugumleri(G))
        if not examples:raise AssertionError(f'{ad}: seçilebilir rota bulunamadı')
        name,s,t=examples[0]
        times=[]
        for trafik in ('serbest','orta','yogun'):
            a=arac_olustur('referans',50.)
            H=trafik_senaryosu_grafi(G,a,trafik)
            audit=rota_hizlari_dogrula(G,H,trafik,a)
            r=senaryo_grafi_od(H,s,t,a,25.,20.)
            if r['durum']!='TAMAMLANDI':raise AssertionError('Yönlü yol yok')
            times.append(float(r['hizli']['sure_dk']))
            print(f'  {ad:8s} {trafik:7s} | {audit["dogrulanan_kenar"]} kenar | '
                  f'en hızlı {times[-1]:6.2f} dk | '
                  f'eko {r["eko"]["enerji_wh"]:7.1f} Wh | '
                  f'SoC {r["soc_opt"]["durum"]}')
        # Her kenarda süre ağırlaşırken en kısa süre artmamalı değil, AZALMAMALI.
        if not times[0]<=times[1]+1e-7<=times[2]+1e-7:
            raise AssertionError(f'{ad}: trafik senaryolarında en kısa zaman sırası yanlış')
        print(f'  ✓ {ad}: boş <= orta <= yoğun trafik süreleri; tutarlı')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--gercek-graf',action='store_true',help='Mevcut Üsküdar/Kadıköy verilerini de denetle')
    ap.add_argument('--ilce',choices=('uskudar','kadikoy'),default=None)
    args=ap.parse_args()
    print('1/2 — Otomatik trafik ve SoC kontrolleri (sentetik ağ):')
    sentetik_kontrol()
    if args.gercek_graf:
        print('2/2 — Gerçek işlenmiş pilot graflarında denetim:')
        gercek_graf_kontrol((args.ilce,) if args.ilce else ('uskudar','kadikoy'))
    print('BAŞARILI: Kodun model içi tutarlılık testleri geçti; canlı trafik/gerçek tüketim doğrulanmadı.')

if __name__=='__main__':main()
