"""P2.9: Enerji-optimum yolu doğrulanmış süre üst sınırı olarak kullanan A* kıyası."""
from __future__ import annotations

from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.p2_7_robust_plan import enerji_stres_grafi
from evroute.p2_9_zaman_astar import soc_en_hizli_astar
from evroute.soc_simulasyon import yol_soc_kontrolu


def uc_hedef_stres_karsilastir(G,s,t,*,kapasite_kwh,baslangic_soc,rezerv_soc,kutle_kg,
                              sapmalar=(0.,0.1,0.2),max_labels=50000,
                              max_expansions=40000,enerji_nominal=None):
    """A* süre-optimum ile SoC enerji-optimum rotayı aynı şok grafında kıyasla.

    Enerji-optimum rota bulunursa sadece doğrulanmış uygun üst sınır olur;
    arama ya tamamlanır ya da 'LIMIT_ASILDI' durumuyla optimalite açık kalır.
    """
    if not sapmalar or 0. not in sapmalar or len(set(sapmalar))!=len(sapmalar):
        raise ValueError('Sapmalar benzersiz olmalı ve sıfır içermeli')
    if any(x<0 or x>1 for x in sapmalar):
        raise ValueError('Sapma oranı [0,1] olmalı')
    out=[];paths={}
    for delta in sapmalar:
        H=G if delta==0 else enerji_stres_grafi(G,delta)
        eco=enerji_nominal if delta==0 and enerji_nominal is not None else soc_en_iyi_rota(
            H,s,t,kapasite_kwh=kapasite_kwh,baslangic_soc_yuzde=baslangic_soc,
            rezerv_soc_yuzde=rezerv_soc,kutle_kg=kutle_kg)
        eco_time=None
        if eco['durum']=='UYGUN':
            ctrl=yol_soc_kontrolu(H,eco['yol'],kullanilabilir_kapasite_kwh=kapasite_kwh,
                baslangic_soc_yuzde=baslangic_soc,rezerv_soc_yuzde=rezerv_soc)
            if ctrl.durum!='UYGUN':
                raise AssertionError('Ekonomik üst sınır aynı graf ve SoC üzerinde uygun değil')
            eco_time=sum(float(H[u][v]['sure_s']) for u,v in zip(eco['yol'][:-1],eco['yol'][1:]))/60.
        fast=soc_en_hizli_astar(H,s,t,kapasite_kwh=kapasite_kwh,
            baslangic_soc_yuzde=baslangic_soc,rezerv_soc_yuzde=rezerv_soc,
            max_labels=max_labels,max_expansions=max_expansions,
            uygun_referans_yol=eco['yol'] if eco['durum']=='UYGUN' else None)
        if fast['durum']=='UYGUN' and eco_time is not None and fast['sure_dk']>eco_time+1e-7:
            raise AssertionError('A* en hızlı SoC rotası uygun enerji-optimumdan yavaş')
        if fast['durum']=='ROTA_YOK' and eco['durum']=='UYGUN':
            raise AssertionError('Enerji-optimum uygunken A* rota yok iddiası')
        if fast['durum']=='UYGUN' and eco['durum']!='UYGUN':
            raise AssertionError('A* uygunken enerji-optimum rota yok iddiası')
        ek_batarya_wh=((eco['varis_soc_yuzde']-fast['varis_soc_yuzde'])*kapasite_kwh*10.
                         if fast['durum']=='UYGUN' and eco['durum']=='UYGUN' else None)
        kazanilan=(eco_time-fast['sure_dk'] if fast['durum']=='UYGUN' and eco_time is not None else None)
        if ek_batarya_wh is not None and ek_batarya_wh<-1e-4:
            raise AssertionError('Süre-optimum rota, enerji-optimumdan fazla varış SoC verdi; optimizasyon uyuşmazlığı')
        out.append({'sapma_yuzde':100*delta,
            'hizli_durum':fast['durum'],
            'hizli_dk':fast.get('sure_dk'),
            'hizli_varis_soc':fast.get('varis_soc_yuzde'),
            'hizli_min_soc':fast.get('min_soc_yuzde'),
            'hizli_marj_wh':(fast['min_soc_yuzde']-rezerv_soc)*kapasite_kwh*10
                if fast['durum']=='UYGUN' else None,
            'hizli_etiket_sayisi':fast['etiket_sayisi'],
            'hizli_ziyaret_edilen':fast['ziyaret_edilen'],
            'hizli_kanit':fast['kanit'],
            'hizli_optimal_kanitli':fast['optimal_kanitli'],
            'hizli_limitte_aday_dk':fast.get('aday_sure_dk'),
            'enerji_durum':eco['durum'],
            'enerji_dk':eco_time,
            'enerji_varis_soc':eco.get('varis_soc_yuzde'),
            'hizli_enerji_ayni_yol':fast['yol']==eco['yol'] if fast['durum']=='UYGUN' and eco['durum']=='UYGUN' else None,
            'kazanilan_dakika':kazanilan,
            'ek_batarya_kaybi_wh':max(0.,ek_batarya_wh) if ek_batarya_wh is not None else None,
            'dakika_basina_ek_wh':max(0.,ek_batarya_wh)/kazanilan if ek_batarya_wh is not None and kazanilan is not None and kazanilan>1e-7 else None})
        if fast['durum']=='UYGUN':paths[delta]=tuple(fast['yol'])
    return {'sonuclar':tuple(out),'hizli_yollar':paths,
            'sinir':'Model A, L1, düğüm-sonu SoC, şarjsız; A* alt sınırı süreye göre tamdır. '
                    'Stres önceden bilinen deterministik varsayımdır; gerçek araç/istasyon güvencesi yok.'}
