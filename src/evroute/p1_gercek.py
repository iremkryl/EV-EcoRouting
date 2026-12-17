"""P1 gerçek ağ: OD seçimi ve iki amaçlı rota doğrulama yardımcıları.

E1 ana deneyindeki aynı başlangıç/hedef çiftlerini kullanır. Tüm hesaplar
TOPLAMSAL Model A'dır; SoC, şarj, trafik ve saha kalibrasyonu içermez.
"""
from __future__ import annotations

from collections import defaultdict
import math
import statistics
import time
from typing import Iterable, Mapping

from evroute.enerji_modeli import REFERANS_ARAC
from evroute.pareto_rota import (ParetoKapasiteHatasi, ParetoZamanAsimi,
                                 pareto_rotalari, dengeli_rota_sec, ParetoRota)
from evroute.rota_motoru import RotaMotoru, yol_maliyeti, yol_gecerli_mi


def e1_ciftlerini_sec(e1_satirlari: Iterable[Mapping], n_cift: int):
    """E1 σ30'un gidiş/dönüş eşli kısa-orta mesafe OD'lerinden deterministik seçim.

    Bu bir performans *duman testi*dir, rastgele veya temsili bir örneklem değildir.
    """
    if n_cift < 1:
        raise ValueError('n_cift >= 1 olmalı')
    gruplar = defaultdict(list)
    for satir in e1_satirlari:
        if int(satir['sigma_m']) != 30:
            continue
        gruplar[str(satir['cift_grubu'])].append(satir)
    aday = []
    for key, vals in gruplar.items():
        if len(vals) != 2 or {v['yon'] for v in vals} != {'ileri','donus'}:
            raise ValueError(f'E1 cift grubu eksik/tekrarlı: {key}')
        if str(vals[0]['kaynak']) != str(vals[1]['hedef']) or str(vals[0]['hedef']) != str(vals[1]['kaynak']):
            raise ValueError(f'E1 ters yonler uyumsuz: {key}')
        d=float(vals[0]['kus_ucusu_m'])
        if not math.isfinite(d) or d < 0:
            raise ValueError('E1 mesafe degeri gecersiz')
        aday.append((d,key,sorted(vals,key=lambda r: 0 if r['yon']=='ileri' else 1)))
    aday.sort(key=lambda x:(x[0],x[1]))
    if len(aday) < n_cift:
        raise ValueError(f'Yetersiz gidiş/dönüş çift grubu: {len(aday)} < {n_cift}')
    # Küçük smoke için kısa ve orta güzergahlar. Büyük karşılaştırma ayrı tasarlanacak.
    indeksler=[]
    for i in range(n_cift):
        oran=min(0.20 + 0.15*i, 0.90)
        idx=round(oran*(len(aday)-1))
        # Aynı konuma denk gelirse sıradaki boş en yakın komşu.
        if idx in indeksler:
            idx=next((j for j in range(idx,len(aday)) if j not in indeksler),None)
            if idx is None: idx=next(j for j in range(len(aday)) if j not in indeksler)
        indeksler.append(idx)
    return [dict(row) for idx in indeksler for row in aday[idx][2]]


def analize_et(g, od, *, motor=None, max_etiket=25000, zaman_siniri_s=30.0):
    """Bir OD için Pareto kümesini A* hızlı/enerji uçlarıyla karşılaştırır.

    Kapasite veya süre sınırı dolarsa KISMİ sonuç üretmek yerine kontrollü
    durum döndürür. Gerçek optimallik uyuşmazlığında AssertionError yükseltir.
    """
    s,t=od['kaynak'],od['hedef']
    if s == t:
        raise ValueError('Başlangıç ve hedef aynı olamaz')
    motor = motor or RotaMotoru(g, REFERANS_ARAC)
    h=motor.en_hizli(s,t)
    e=motor.en_ekonomik(s,t)
    if h is None or e is None:
        raise ValueError(f'Erişilemeyen OD: {s}->{t}')
    stat={}
    bas=time.perf_counter()
    sonuc={
        'kaynak':str(s),'hedef':str(t),'cift_grubu':od.get('cift_grubu',''),
        'yon':od.get('yon',''),'hedef_budama_etkin':True,
        'hizli_sure_dk':yol_maliyeti(g,h.yol,'sure_s')/60,
        'hizli_enerji_wh':yol_maliyeti(g,h.yol,'batarya_j')/3600,
        'eko_sure_dk':yol_maliyeti(g,e.yol,'sure_s')/60,
        'eko_enerji_wh':yol_maliyeti(g,e.yol,'batarya_j')/3600,
    }
    # Mevcut A* uç çözümleri yalnızca tam, geçerli rota olarak kullanılır.
    # Hedefe kalan ayrı ayrı en iyi süre/enerji alt sınırları kesin budamadır.
    hazir_rotalar=(
        ParetoRota(tuple(h.yol), yol_maliyeti(g,h.yol,'sure_s'),
                   yol_maliyeti(g,h.yol,'batarya_j')),
        ParetoRota(tuple(e.yol), yol_maliyeti(g,e.yol,'sure_s'),
                   yol_maliyeti(g,e.yol,'batarya_j')),
    )
    try:
        rotalar=pareto_rotalari(g,s,t,potansiyel=motor.pi,
                               en_fazla_etiket=max_etiket,
                               zaman_siniri_s=zaman_siniri_s, istatistik=stat,
                               hedef_budama=True, bilinen_rotalar=hazir_rotalar)
    except (ParetoKapasiteHatasi,ParetoZamanAsimi) as exc:
        sonuc.update({'durum': ('ETIKET_SINIRI' if isinstance(exc,ParetoKapasiteHatasi)
                                 else 'ZAMAN_SINIRI'), 'hata':str(exc),
                      'pareto_adet':None,'dengeli_sure_dk':None,
                      'dengeli_enerji_wh':None,'pareto_saniye':round(time.perf_counter()-bas,4)})
        sonuc.update(stat)
        return sonuc, []
    sonuc['pareto_saniye']=round(time.perf_counter()-bas,4)
    sonuc.update(stat)
    if not rotalar:
        raise AssertionError('Erişilebilir OD için Pareto kümesi boş')
    for r in rotalar:
        if not yol_gecerli_mi(g,r.yol,s,t):
            raise AssertionError('Pareto rotası geçersiz')
        if not math.isclose(yol_maliyeti(g,r.yol,'sure_s'),r.sure_s,
                            rel_tol=1e-9,abs_tol=1e-5):
            raise AssertionError('Pareto süre hesaplaması tutarsız')
        if not math.isclose(yol_maliyeti(g,r.yol,'batarya_j'),r.enerji_j,
                            rel_tol=1e-9,abs_tol=0.05):
            raise AssertionError('Pareto enerji hesabı tutarsız')
    for a,b in zip(rotalar,rotalar[1:]):
        if b.sure_s < a.sure_s-1e-6 or b.enerji_j >= a.enerji_j+1e-4:
            raise AssertionError('Pareto kümesinde sıralama/baskınlık tutarsız')
    en_hizli=min(r.sure_s for r in rotalar)
    en_eko=min(r.enerji_j for r in rotalar)
    if not math.isclose(en_hizli, yol_maliyeti(g,h.yol,'sure_s'), rel_tol=1e-8,abs_tol=0.001):
        raise AssertionError('Pareto hızlı ucu ile A* süre optimumu uyuşmuyor')
    if not math.isclose(en_eko, yol_maliyeti(g,e.yol,'batarya_j'), rel_tol=1e-8,abs_tol=0.05):
        raise AssertionError('Pareto ekonomik ucu ile A* enerji optimumu uyuşmuyor')
    denge=dengeli_rota_sec(rotalar)
    sonuc.update({
        'durum':'DOGRULANDI','hata':'', 'pareto_adet':len(rotalar),
        'pareto_en_hizli_sure_dk':en_hizli/60,
        'pareto_en_eko_enerji_wh':en_eko/3600,
        'dengeli_sure_dk':denge.sure_s/60,
        'dengeli_enerji_wh':denge.enerji_j/3600,
        'dengeli_ek_sure_dk':(denge.sure_s-yol_maliyeti(g,h.yol,'sure_s'))/60,
        'dengeli_tasarruf_wh':(yol_maliyeti(g,h.yol,'batarya_j')-denge.enerji_j)/3600,
        'dengeli_yol':tuple(denge.yol),
    })
    return sonuc, rotalar


def ozetle(rows):
    n=len(rows)
    bas=[r for r in rows if r['durum']=='DOGRULANDI']
    kapi = n>0 and len(bas)==n
    return {
        'test_edilen_od':n,
        'dogrulanan_od':len(bas),
        'etiket_siniri':sum(r['durum']=='ETIKET_SINIRI' for r in rows),
        'zaman_siniri':sum(r['durum']=='ZAMAN_SINIRI' for r in rows),
        'tam_kume_kapisi': 'GECTI' if kapi else 'GECMEDI',
        'pareto_rota_sayisi_medyan':statistics.median(r['pareto_adet'] for r in bas) if bas else None,
        'pareto_sure_s_medyan':statistics.median(r['pareto_saniye'] for r in rows) if rows else None,
        'dengeli_ek_sure_dk_medyan':statistics.median(r['dengeli_ek_sure_dk'] for r in bas) if bas else None,
        'dengeli_tasarruf_wh_medyan':statistics.median(r['dengeli_tasarruf_wh'] for r in bas) if bas else None,
        'uyari': 'Model A, referans arac, TOPLAMSAL. SoC, sarj, trafik yok. Tam Pareto yalnızca sınır içinde doğrulanan OD için geçerli.'
    }
