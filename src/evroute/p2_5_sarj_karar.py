"""P2.5: şarj istasyonu adayları ve dolulukla bağlantılı rota kararı.

Kesin operatör/şarj erişilebilirliği veya gerçek trafik iddiası yoktur.
Şarj eğrisi ve bağlantı süresi yalnızca örnek senaryodur.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.p2_3_sarj_prototip import SarjIstasyonu


def sarj_suresi_dk(kapasite_kwh, baslangic_soc, hedef_soc, guc_kw, *,
                   model='kademeli', verim=0.90, baglanti_dk=4.0):
    """Parçalı sabit güç modeli. Kademeli: 0-50:%100, 50-80:%65, 80-100:%25.

    Bu eğri herhangi bir üretici/operatörün şarj eğrisi değildir.
    """
    vals=(kapasite_kwh,baslangic_soc,hedef_soc,guc_kw,verim,baglanti_dk)
    if not all(isinstance(x,(float,int)) and math.isfinite(x) for x in vals):
        raise ValueError('Şarj girdileri sonlu olmalı')
    if (kapasite_kwh<=0 or guc_kw<=0 or not 0<verim<=1 or baglanti_dk<0 or
        not 0<=baslangic_soc<=hedef_soc<=100 or model not in ('sabit','kademeli')):
        raise ValueError('Geçersiz şarj parametresi/modeli')
    if math.isclose(baslangic_soc,hedef_soc,abs_tol=1e-10):return 0.
    bolumler=((0.,100.,1.),) if model=='sabit' else ((0.,50.,1.),(50.,80.,.65),(80.,100.,.25))
    sure=baglanti_dk
    for a,b,hiz_carpani in bolumler:
        aralik=max(0.,min(hedef_soc,b)-max(baslangic_soc,a))
        sure+=(aralik/100.)*kapasite_kwh/(guc_kw*hiz_carpani*verim)*60.
    return sure


def _sure(G,yol):
    return sum(float(G[u][v]['sure_s']) for u,v in zip(yol[:-1],yol[1:]))/60.


def _mesafe(G,yol):
    return sum(float(G[u][v]['uzunluk_m']) for u,v in zip(yol[:-1],yol[1:]))


def _metre(G,u,v):
    # Graf üzerinde x/y UTM 32635 metre koordinatlarıdır.
    a,b=G.nodes[u],G.nodes[v]
    return math.hypot(float(a['x'])-float(b['x']),float(a['y'])-float(b['y']))


def koridor_sirasi(G,s,t,adaylar,*,baz_yol=None,azami_aday=5):
    """Yola yakın OSM adaylarını önceliklendir; güzergâh optimumluğu iddiası yok.

    Daha önce yol ağına snap edilmiş düğüm koordinatını kullanır.
    """
    if not 1<=azami_aday<=30:raise ValueError('Aday limiti geçersiz')
    baz=tuple(baz_yol) if baz_yol else (s,t)
    if not baz or any(n not in G for n in baz):raise ValueError('Koridor düğümü eksik')
    adim=max(1,len(baz)//75)
    nokta=tuple(baz[::adim])
    if nokta[-1]!=baz[-1]:nokta+=(baz[-1],)
    puan=[]
    for a in adaylar:
        if getattr(a,'durum',None)!='OSM_ADAYI_DOGRULANMAMIS':continue
        n=a.dugum
        if n not in G or n in (s,t):continue
        dist=min(_metre(G,n,q) for q in nokta)
        puan.append((dist,str(a.kod),a))
    puan.sort(key=lambda x:(x[0],x[1]))
    son=[];kullanilan=set()
    for d,_,a in puan:
        if a.dugum in kullanilan:continue
        kullanilan.add(a.dugum)
        son.append((a,d))
        if len(son)>=azami_aday:break
    return tuple(son)


@dataclass(frozen=True)
class AdayIstasyon:
    kod: str
    dugum: object
    guc_kw: float
    kaynak: str='SENTETIK_DEMO'


def sentetik_demo_istasyonu(G,yol,guc_kw=75.):
    """Gerçek istasyon iddiası olmayan örnek düğüm. Yoldaki orta düğüm."""
    if len(yol)<3:return None
    yol=tuple(yol)
    n=yol[len(yol)//2]
    if n in (yol[0],yol[-1]) or n not in G:return None
    return AdayIstasyon('SENTETIK_DEMO',n,float(guc_kw),'SENTETIK_DEMO_GERCEK_DEGIL')


def sarj_ve_direkt_karsilastir(G,s,t,*,kapasite_kwh,soc,rezerv,kutle_kg,
                               istasyonlar:Iterable=(),baz_yol=None,model='kademeli',
                               baglanti_dk=4.,azami_istasyon=5,hedef_soclar=(30.,50.,65.,80.,90.,100.),
                               on_hesaplanmis_soc=None,direkt_alternatifler=()):
    """Tek şarj duraklı, şarj hedefleri ızgaralı aday vs doğrudan SoC rotası.

    Bacaklarda enerji-eniyi yol; küresel en kısa zaman çözümü değildir.
    Şarj istasyonları fiziksel olarak doğrulanmış kabul edilmez.
    """
    if s not in G or t not in G or s==t:raise ValueError('Graf/hedef geçersiz')
    if not 0<=rezerv<=soc<=100:raise ValueError('SoC sınırı geçersiz')
    if not hedef_soclar or any(not 0<=float(q)<=100 for q in hedef_soclar):
        raise ValueError('Şarj hedefleri geçersiz')
    # Doğrudan yol, şarj planından bağımsız ve öncelikli bir temel seçenek.
    direkt=on_hesaplanmis_soc if on_hesaplanmis_soc is not None else soc_en_iyi_rota(
        G,s,t,kapasite_kwh=kapasite_kwh,baslangic_soc_yuzde=soc,
        rezerv_soc_yuzde=rezerv,kutle_kg=kutle_kg)
    # Adil bilinen-doğrudan rota karşılaştırması: yalnızca en yüksek varış SoC
    # sağlayan rota ile karşılaştırmak süre bakımından yanıltıcı olabiliyordu.
    # En hızlı / eko temel yollar da *önceden SoC ile doğrulanmışlarsa* adaydır.
    dogrudan=[]
    if direkt.get('durum')=='UYGUN':
        dogrudan.append({'tur':'SoC-en-yuksek-varis','yol':tuple(direkt['yol']),
            'sure_dk':_sure(G,direkt['yol']),
            'varis_soc_yuzde':direkt.get('varis_soc_yuzde')})
    for alt in direkt_alternatifler:
        if not alt.get('uygun',False):continue
        yol=tuple(alt.get('yol',()))
        if len(yol)<2 or yol[0]!=s or yol[-1]!=t:
            raise ValueError('Doğrudan karşılaştırma yolunun uçları uyuşmuyor')
        # Fonksiyon alt adayları yeniden doğrulamaz; çağıran tarafın SoC
        # kontrolünden geçirmiş olması zorunludur.
        dogrudan.append({'tur':str(alt.get('tur','onceden-dogrulanmis')),
            'yol':yol,'sure_dk':_sure(G,yol),
            'varis_soc_yuzde':alt.get('varis_soc_yuzde')})
    bilinen_direkt=min(dogrudan,key=lambda x:(x['sure_dk'],x['tur'])) if dogrudan else None
    direkt_uygun=bilinen_direkt is not None
    direkt_bilgi={'uygun':direkt_uygun,
                  'sure_dk':bilinen_direkt['sure_dk'] if bilinen_direkt else None,
                  'tur':bilinen_direkt['tur'] if bilinen_direkt else None,
                  'varis_soc_yuzde':bilinen_direkt['varis_soc_yuzde'] if bilinen_direkt else None,
                  'aday_sayisi':len(dogrudan)}
    istasyonlar=list(istasyonlar)
    if istasyonlar and hasattr(istasyonlar[0],'durum'):
        ranked=koridor_sirasi(G,s,t,istasyonlar,baz_yol=baz_yol,azami_aday=azami_istasyon)
    else:
        ranked=[(a,0.) for a in istasyonlar if a.dugum in G and a.dugum not in (s,t)][:azami_istasyon]
    planlar=[];denenen=0
    for a,koridor in ranked:
        ilk=soc_en_iyi_rota(G,s,a.dugum,kapasite_kwh=kapasite_kwh,
                           baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv,kutle_kg=kutle_kg)
        if ilk['durum']!='UYGUN':continue
        varis=ilk['varis_soc_yuzde']
        hedefler=sorted({float(q) for q in hedef_soclar} | {min(100.,varis+5.),min(100.,varis+10.)})
        for h in hedefler:
            if h<=varis+1e-8 or h<rezerv:continue
            denenen+=1
            son=soc_en_iyi_rota(G,a.dugum,t,kapasite_kwh=kapasite_kwh,
                baslangic_soc_yuzde=h,rezerv_soc_yuzde=rezerv,kutle_kg=kutle_kg)
            if son['durum']!='UYGUN':continue
            dk1=_sure(G,ilk['yol']);dk2=_sure(G,son['yol'])
            sarj=sarj_suresi_dk(kapasite_kwh,varis,h,float(a.guc_kw),
                                model=model,baglanti_dk=baglanti_dk)
            planlar.append({'istasyon':a.kod,'istasyon_dugumu':a.dugum,'kaynak':a.kaynak,
                'sarj_gucu_kw':float(a.guc_kw),'koridor_mesafesi_m':koridor,
                'istasyona_varis_soc':varis,'sarj_hedef_soc':h,
                'hedefe_varis_soc':son['varis_soc_yuzde'],
                'yol_dakika':dk1+dk2,'sarj_dakika':sarj,'toplam_dakika':dk1+dk2+sarj,
                'toplam_mesafe_m':_mesafe(G,ilk['yol'])+_mesafe(G,son['yol']),
                'rota1':tuple(ilk['yol']),'rota2':tuple(son['yol'])})
    secim=min(planlar,key=lambda x:(x['toplam_dakika'],x['sarj_dakika'],str(x['istasyon']))) if planlar else None
    if direkt_uygun:
        karar='SARJLI_ADAY_SURE_AVANTAJLI' if secim and secim['toplam_dakika']+1e-8<direkt_bilgi['sure_dk'] else 'DIREKT_UYGUN'
    else:
        karar='YALNIZ_SARJLI_ADAY' if secim else 'ROTA_BULUNAMADI'
    return {'durum':karar,'direkt':direkt_bilgi,'secim':secim,'aday_sayisi':len(planlar),
        'istasyon_sayisi':len(ranked),'denenen_hedef_sayisi':denenen,
        'sarj_modeli':model,'baglanti_dk':baglanti_dk,'alternatifler':tuple(planlar),
        'uyari':'Şarj eğrisi, bağlantı süresi ve istasyon erişimi varsayımsaldır. '
                'Bacaklar enerji-optimumdur; bilinen doğrudan adaylarla karşılaştırılır. Küresel zaman optimumu değildir.'}


def soc_profil_noktalari(G,yol,*,kapasite_kwh,baslangic_soc,rezerv_soc):
    """Düğüm sonu SoC izleri; kenar içi minimumu iddia ETMEZ."""
    if not yol or any(n not in G for n in yol):raise ValueError('Yol düğümleri eksik')
    if not (kapasite_kwh>0 and 0<=rezerv_soc<=baslangic_soc<=100):
        raise ValueError('SoC parametresi geçersiz')
    kalan=kapasite_kwh*1000*baslangic_soc/100
    ust=kapasite_kwh*1000
    iz=[{'Mesafe (km)':0.,'SoC (%)':baslangic_soc,'Rezerv (%)':rezerv_soc}]
    mesafe=0.
    for u,v in zip(yol[:-1],yol[1:]):
        e=float(G[u][v]['batarya_j'])/3600.
        mesafe+=float(G[u][v]['uzunluk_m'])/1000.
        kalan=min(ust,kalan-e)
        if kalan<0:raise ValueError('Seçilen yol fiziksel bataryayı tüketti')
        iz.append({'Mesafe (km)':round(mesafe,6),'SoC (%)':100*kalan/ust,
                   'Rezerv (%)':rezerv_soc})
    return iz


def sarj_modeli_degistir(sonuc,kapasite_kwh,*,model='kademeli',baglanti_dk=4.):
    """Aynı doğrulanmış bacaklar üzerinde farklı şarj eğrisi; yeniden arama yapmaz."""
    adaylar=[]
    for x in sonuc['alternatifler']:
        y=dict(x)
        y['sarj_dakika']=sarj_suresi_dk(kapasite_kwh,y['istasyona_varis_soc'],
             y['sarj_hedef_soc'],y['sarj_gucu_kw'],model=model,baglanti_dk=baglanti_dk)
        y['toplam_dakika']=y['yol_dakika']+y['sarj_dakika']
        adaylar.append(y)
    secim=min(adaylar,key=lambda x:(x['toplam_dakika'],x['sarj_dakika'],str(x['istasyon']))) if adaylar else None
    direkt=sonuc['direkt']
    if direkt['uygun']:
        durum='SARJLI_ADAY_SURE_AVANTAJLI' if secim and secim['toplam_dakika']+1e-8<direkt['sure_dk'] else 'DIREKT_UYGUN'
    else:
        durum='YALNIZ_SARJLI_ADAY' if secim else 'ROTA_BULUNAMADI'
    return {**sonuc,'secim':secim,'alternatifler':tuple(adaylar),
            'sarj_modeli':model,'baglanti_dk':baglanti_dk,'durum':durum}
