"""P2.7: Deterministik enerji şoku altında yeniden yönlendirme ve tek durak kontrolü.

SoC/enerji sapmaları olasılık, model kalibrasyonu veya güven aralığı DEĞİLDİR.
Sadece yönlü grafa ve düğüm-sonu SoC'ye dayanır; fiziksel şarj erişimi iddiası yok.
"""
from __future__ import annotations

import csv
import io
import math
from datetime import datetime, timezone

import networkx as nx
from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.p2_6_saglamlik import rota_soc_dayaniklilik
from evroute.p2_5_sarj_karar import sarj_suresi_dk


def _say(x, ad):
    if isinstance(x, bool) or not isinstance(x, (float, int)) or not math.isfinite(x):
        raise ValueError(f'{ad} sonlu sayi olmali')
    return float(x)


def enerji_stres_grafi(G, sapma):
    """G'yi bozmadan tüketimi +δ, geri kazanımı -(1-δ) yapar.

    Önceden streslenmiş bir grafı tekrar streslemeyi reddeder.
    """
    sapma=_say(sapma, 'sapma')
    if not 0.0 <= sapma <= 1.0:
        raise ValueError('Enerji stres sapmasi [0,1] olmali')
    if not isinstance(G, nx.DiGraph) or G.is_multigraph():
        raise ValueError('Yonlu, coklu olmayan DiGraph gerekli')
    if 'p27_sapma' in G.graph:
        raise ValueError('Stres uygulanmis grafa tekrar stres uygulanamaz')
    H=G.copy()
    for u,v,d in H.edges(data=True):
        e=_say(d.get('batarya_j'),f'{u}->{v}: batarya_j')
        d['batarya_j']=e*(1.+sapma if e>=0 else 1.-sapma)
    H.graph['p27_sapma']=sapma
    H.graph['p27_uyari']='KESIFSEL MODEL SAPMASI, gerçek kalibrasyon veya güven aralığı değildir'
    return H


def _yol_sure(G,yol):
    return sum(float(G[u][v]['sure_s']) for u,v in zip(yol[:-1],yol[1:]))/60.


def _kontrol(G,yol,kapasite_kwh,soc,rezerv):
    return rota_soc_dayaniklilik(G,yol,kapasite_kwh=kapasite_kwh,
        baslangic_soc=soc,rezerv_soc=rezerv,sapmalar=(0.,))[0]


def stres_altinda_yeniden_rota(G,s,t,*,kapasite_kwh,baslangic_soc,rezerv_soc,
                                kutle_kg, sapmalar=(0.,0.1,0.2),
                                nominal_sonuc=None, yollar_dahil=False):
    """Aynı OD için nominal sabit yol vs sapmada yeniden SoC-optimum yol.

    Sapma, sürüş başlamadan bilinen deterministik senaryo kabul edilir;
    doğru 'online' rota garantisi veya belirsizlikte minmax optimumluk iddiası yok.
    """
    if not sapmalar or len(set(sapmalar))!=len(sapmalar) or 0. not in sapmalar:
        raise ValueError('Sapmalar benzersiz olmali, 0.0 icermeli')
    if G.graph.get('p27_sapma') is not None:
        raise ValueError('Yalnizca nominal graf girdi olabilir')
    if nominal_sonuc is None:
        nominal_sonuc=soc_en_iyi_rota(G,s,t,kapasite_kwh=kapasite_kwh,
            baslangic_soc_yuzde=baslangic_soc,rezerv_soc_yuzde=rezerv_soc,
            kutle_kg=kutle_kg)
    elif nominal_sonuc.get('durum')=='UYGUN':
        y=nominal_sonuc.get('yol')
        if not y or y[0]!=s or y[-1]!=t or _kontrol(G,y,kapasite_kwh,baslangic_soc,rezerv_soc)['durum']!='UYGUN':
            raise ValueError('Onceden hesaplanan nominal rota geçersiz')
    yol=tuple(nominal_sonuc['yol']) if nominal_sonuc.get('durum')=='UYGUN' else None
    rows=[];paths={}
    for delta in sapmalar:
        H=G if delta==0 else enerji_stres_grafi(G,delta)
        yeni=nominal_sonuc if delta==0 else soc_en_iyi_rota(H,s,t,
            kapasite_kwh=kapasite_kwh,baslangic_soc_yuzde=baslangic_soc,
            rezerv_soc_yuzde=rezerv_soc,kutle_kg=kutle_kg)
        y2=tuple(yeni['yol']) if yeni.get('durum')=='UYGUN' else None
        sabit=_kontrol(H,yol,kapasite_kwh,baslangic_soc,rezerv_soc) if yol else None
        kontrol=_kontrol(H,y2,kapasite_kwh,baslangic_soc,rezerv_soc) if y2 else None
        if y2 and kontrol['durum']!='UYGUN':
            raise AssertionError('Stres altinda bulunan rota SoC kontrolunu gecmedi')
        row={'sapma_yuzde':round(delta*100,4),
             'nominal_uygun':yol is not None,
             'nominal_yol_streste_uygun':sabit['durum']=='UYGUN' if sabit else None,
             'nominal_yol_stres_marji_wh':sabit['rezerv_marji_wh'] if sabit else None,
             'yeniden_opt_uygun':y2 is not None,
             'yeniden_opt_varis_soc':yeni.get('varis_soc_yuzde') if y2 else None,
             'yeniden_opt_rezerv_marji_wh':kontrol['rezerv_marji_wh'] if kontrol else None,
             'yeniden_opt_sure_dk':round(_yol_sure(H,y2),4) if y2 else None,
             'nominal_yoldan_farkli':(y2!=yol) if y2 and yol else None,
             'yeniden_yol_kurtardi':bool(y2 and sabit and sabit['durum']!='UYGUN'),
             'aranan_dugum':yeni.get('ziyaret_edilen')}
        if y2 and abs(kontrol['varis_soc_yuzde']-yeni['varis_soc_yuzde'])>1e-5:
            raise AssertionError('SoC algoritmasi ve ikinci fizik denetimi uyusmuyor')
        rows.append(row)
        if yollar_dahil and y2:paths[delta]=y2
    return {'sonuclar':tuple(rows),'yollar':paths,
            'sinir':'Deterministik stres, yeniden optimizasyon; gerçek enerji belirsizliği dağılımı değil.'}


def sarjli_aday_stres_kontrol(G,plan,*,kapasite_kwh,baslangic_soc,rezerv_soc,
                              model='kademeli',baglanti_dk=4.,sapmalar=(0.,0.1,0.2)):
    """Aynı tek durak adayının iki bacağını farklı enerjilerde yeniden simüle eder.

    Şarj hedefi SABİT tutulur. İstasyona varış SoC'si azaldığında şarj süresi
    değişebilir. Yer/erişim/soket ve şarj kuyruğu doğrulaması içermez.
    """
    if not isinstance(plan,dict) or not plan.get('rota1') or not plan.get('rota2'):
        raise ValueError('Secilmis iki bacakli sarj plani gerekli')
    p1=tuple(plan['rota1']);p2=tuple(plan['rota2'])
    if p1[-1]!=p2[0]:raise ValueError('Sarj bacaklari ayni istasyonda birlesmeli')
    hedef=_say(plan.get('sarj_hedef_soc'),'sarj_hedef_soc')
    kw=_say(plan.get('sarj_gucu_kw'),'sarj_gucu_kw')
    if not (0<=rezerv_soc<=baslangic_soc<=100 and rezerv_soc<=hedef<=100 and kw>0):
        raise ValueError('SoC/guc sinirlari gecersiz')
    rows=[]
    for delta in sapmalar:
        H=G if delta==0 else enerji_stres_grafi(G,delta)
        ilk=_kontrol(H,p1,kapasite_kwh,baslangic_soc,rezerv_soc)
        ikinci=_kontrol(H,p2,kapasite_kwh,hedef,rezerv_soc)
        uygun=(ilk['durum']=='UYGUN' and ikinci['durum']=='UYGUN'
                and ilk['varis_soc_yuzde']<=hedef+1e-7)
        s=None
        if uygun:
            s=sarj_suresi_dk(kapasite_kwh,ilk['varis_soc_yuzde'],hedef,kw,
                 model=model,baglanti_dk=baglanti_dk)
        sure=_yol_sure(H,p1)+_yol_sure(H,p2)
        rows.append({'sapma_yuzde':round(100*delta,4),'uygun':uygun,
            'sarj_oncesi_uygun':ilk['durum']=='UYGUN',
            'sarj_sonrasi_uygun':ikinci['durum']=='UYGUN',
            'istasyon_varis_soc':ilk['varis_soc_yuzde'],
            'hedefe_varis_soc':ikinci['varis_soc_yuzde'],
            'ilk_bacak_marj_wh':ilk['rezerv_marji_wh'],
            'ikinci_bacak_marj_wh':ikinci['rezerv_marji_wh'],
            'sarj_dk':round(s,4) if s is not None else None,
            'toplam_dk':round(sure+s,4) if s is not None else None})
    return tuple(rows)


def istasyon_csv_kalite(csv_metin,*,simdi=None,eskime_gun=180):
    """OSM CSV'deki açık metadata eksikliklerini sayar; istasyon doğrulamaz."""
    if not isinstance(csv_metin,str):raise ValueError('CSV metni gerekli')
    rd=csv.DictReader(io.StringIO(csv_metin.lstrip('\ufeff')))
    gerekli={'kimlik','enlem','boylam','erisim','soket','dc_guc_kw','kaynak','indirme_utc'}
    if not rd.fieldnames or not gerekli.issubset(rd.fieldnames):
        raise ValueError('OSM metadata kolonlari eksik')
    if simdi is None:simdi=datetime.now(timezone.utc)
    if simdi.tzinfo is None:raise ValueError('Timezone-aware tarih gerekli')
    toplam=0;kamu=0;ccs=0;guc=0;konum=0;uygun_alan=0;eski=0;bilinmez=0
    seen=set()
    for r in rd:
        toplam+=1
        kod=str(r.get('kimlik','')).strip()
        if not kod or kod in seen:raise ValueError('Bos/tekrarli istasyon kimligi')
        seen.add(kod)
        erisim=str(r.get('erisim','')).strip().lower() in ('yes','public','permissive')
        socket=str(r.get('soket','')).strip().upper()=='CCS2'
        try:
            v=float(r.get('dc_guc_kw',''));p=math.isfinite(v) and v>0
        except (TypeError,ValueError):p=False
        try:
            lat=float(r.get('enlem',''));lon=float(r.get('boylam',''))
            pos=math.isfinite(lat) and math.isfinite(lon) and 40<lat<42 and 28<lon<31
        except (TypeError,ValueError):pos=False
        kamu+=erisim;ccs+=socket;guc+=p;konum+=pos;uygun_alan+=erisim and socket and p and pos
        try:
            tarih=datetime.fromisoformat(str(r.get('indirme_utc','')).replace('Z','+00:00'))
            if tarih.tzinfo is None:raise ValueError('Tarih dilimi yok')
            eski+=(simdi-tarih).total_seconds()>eskime_gun*86400
        except (TypeError,ValueError):bilinmez+=1
    return {'kayit':toplam,'acik_erisim_tag':kamu,'ccs2_tag':ccs,
            'dc_guc_tag':guc,'gecerli_konum':konum,'tum_taglar_mevcut':uygun_alan,
            'eski_snapshot':eski,'tarihi_bilinmeyen':bilinmez,
            'uyari':'Bu yalnızca OSM etiket tamligi; servis, erisim veya musaitlik dogrulamasi degildir.'}
