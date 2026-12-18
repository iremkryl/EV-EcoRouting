"""SoC kısıtlı en hızlı/enerji-optimum yol ve stres karşılaştırması (P2.8)."""
from __future__ import annotations

from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.p2_7_robust_plan import enerji_stres_grafi,sarjli_aday_stres_kontrol
from evroute.p2_8_zaman_soc import soc_en_hizli_rota
from evroute.soc_simulasyon import yol_soc_kontrolu


def iki_hedef_stres_karsilastir(G,s,t,*,kapasite_kwh,baslangic_soc,rezerv_soc,kutle_kg,
                                sapmalar=(0.,0.1,0.2),max_labels=50000,max_expansions=40000,
                                enerji_nominal=None):
    """Her sapmada zaman-optimum ve enerji-optimum SoC yollarını kıyasla.

    Her iki yol da aynı stres grafında tekrar yürütülür. Limit durumunu saklamaz.
    Stresin yolculuk başlamadan bilindiği kabul edilir; çevrimiçi karar değil.
    """
    if not sapmalar or 0. not in sapmalar or len(set(sapmalar))!=len(sapmalar):
        raise ValueError('Sapmalar benzersiz olmalı, sıfır içermeli')
    if any(x<0 or x>1 for x in sapmalar):raise ValueError('Sapmalar [0,1] olmalı')
    out=[];paths={}
    for delta in sapmalar:
        H=G if delta==0 else enerji_stres_grafi(G,delta)
        fast=soc_en_hizli_rota(H,s,t,kapasite_kwh=kapasite_kwh,
            baslangic_soc_yuzde=baslangic_soc,rezerv_soc_yuzde=rezerv_soc,
            max_labels=max_labels,max_expansions=max_expansions)
        eco=enerji_nominal if delta==0 and enerji_nominal is not None else soc_en_iyi_rota(
            H,s,t,kapasite_kwh=kapasite_kwh,baslangic_soc_yuzde=baslangic_soc,
            rezerv_soc_yuzde=rezerv_soc,kutle_kg=kutle_kg)
        if eco['durum']=='UYGUN':
            check=yol_soc_kontrolu(H,eco['yol'],kullanilabilir_kapasite_kwh=kapasite_kwh,
                     baslangic_soc_yuzde=baslangic_soc,rezerv_soc_yuzde=rezerv_soc)
            if check.durum!='UYGUN':raise AssertionError('Enerji-optimum yol rezerv ihlali')
            eco_time=sum(float(H[u][v]['sure_s']) for u,v in zip(eco['yol'][:-1],eco['yol'][1:]))/60.
        else:eco_time=None
        if fast['durum']=='UYGUN' and eco_time is not None and fast['sure_dk']>eco_time+1e-7:
            raise AssertionError('En hızlı SoC rotası enerji-optimum rotadan yavaş olamaz')
        if fast['durum']=='UYGUN' and eco['durum']!='UYGUN':
            raise AssertionError('Hızlı uygunken enerji-optimum rota bulamadı')
        out.append({'sapma_yuzde':100*delta,
            'hizli_durum':fast['durum'],'hizli_dk':fast.get('sure_dk'),
            'hizli_varis_soc':fast.get('varis_soc_yuzde'),
            'hizli_min_soc':fast.get('min_soc_yuzde'),
            'hizli_marj_wh':(fast['min_soc_yuzde']-rezerv_soc)*kapasite_kwh*10
                 if fast['durum']=='UYGUN' else None,
            'hizli_etiket_sayisi':fast['etiket_sayisi'],
            'enerji_durum':eco['durum'],'enerji_dk':eco_time,
            'enerji_varis_soc':eco.get('varis_soc_yuzde'),
            'hizli_enerji_ayni_yol':fast['yol']==eco['yol'] if fast['durum']=='UYGUN' and eco['durum']=='UYGUN' else None,
            'kazanilan_dakika':eco_time-fast['sure_dk'] if fast['durum']=='UYGUN' and eco_time is not None else None})
        if fast['durum']=='UYGUN':paths[delta]=tuple(fast['yol'])
    return {'sonuclar':tuple(out),'hizli_yollar':paths,
            'sinir':'Sadece enerji modelindeki varsayımsal şok; gerçek trafik, ölçülmüş belirsizlik ya da şarjlı optimal yönlendirme değildir.'}


def sarj_alternatiflerini_streste_sec(G,alternatifler,*,kapasite_kwh,baslangic_soc,rezerv_soc,
                                    model='kademeli',baglanti_dk=4.,sapmalar=(0.,0.1,0.2)):
    """YALNIZCA önceden üretilmiş şarj adaylarını streste yeniden sırala.

    Şarj durakları, yol bacakları veya hedef SoC yeniden aranmaz. Bu nedenle
    küresel optimum / gerçek istasyon erişimi iddiası yoktur.
    """
    alt=tuple(alternatifler)
    rows=[]
    for delta in sapmalar:
        if not 0<=delta<=1:raise ValueError('Sapma sınırı geçersiz')
        eligible=[];invalid=0
        for p in alt:
            r=sarjli_aday_stres_kontrol(G,p,kapasite_kwh=kapasite_kwh,
                baslangic_soc=baslangic_soc,rezerv_soc=rezerv_soc,
                model=model,baglanti_dk=baglanti_dk,sapmalar=(delta,))
            a=r[0]
            if a['uygun']:eligible.append((a['toplam_dk'],str(p['istasyon']),float(p['sarj_hedef_soc']),p,a))
            else:invalid+=1
        eligible.sort(key=lambda v:(v[0],v[1],v[2]))
        best=eligible[0] if eligible else None
        rows.append({'sapma_yuzde':100*delta,'aday_sayisi':len(alt),
                     'uygun_aday_sayisi':len(eligible),
                     'elenen_aday_sayisi':invalid,
                     'secim_istasyon':best[1] if best else None,
                     'secim_sarj_hedef_soc':best[2] if best else None,
                     'secim_toplam_dk':best[0] if best else None,
                     'secim_sarj_dk':best[4]['sarj_dk'] if best else None})
    return tuple(rows)
