"""P2.3 şarj durağı prototipi. İstasyon node kimliği kullanıcı/deney kaynağından gelir.

Yer, müsaitlik, soket uyumu ve gerçek güç eğrisi doğrulanmaz. Şarj gücü sabit
varsayılır; en fazla bir durak, sabit hedef SoC seçenekleri; küresel optimum
zamana sahip rota iddiası yoktur (her bacak enerji-optimumdur).
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from evroute.p2_1_soc_rota import soc_en_iyi_rota


@dataclass(frozen=True)
class SarjIstasyonu:
    kod: str
    dugum: object
    dc_guc_kw: float
    sebekeden_bataryaya_verim: float = 0.9
    kaynak: str = 'SENTETIK_TEST'

    def __post_init__(self):
        if not self.kod or not self.kaynak:
            raise ValueError('İstasyon kodu/kaynağı boş olamaz')
        if not isinstance(self.dc_guc_kw,(int,float)) or not math.isfinite(self.dc_guc_kw) or self.dc_guc_kw<=0:
            raise ValueError('Güç pozitif/sonlu olmalı')
        if not isinstance(self.sebekeden_bataryaya_verim,(int,float)) or not math.isfinite(self.sebekeden_bataryaya_verim) or not 0<self.sebekeden_bataryaya_verim<=1:
            raise ValueError('Şarj verimi (0,1] aralığında olmalı')


def sarj_dakikasi(kapasite_kwh, varis_soc, hedef_soc, guc_kw, verim):
    v=(kapasite_kwh,varis_soc,hedef_soc,guc_kw,verim)
    if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in v):
        raise ValueError('Şarj hesap girdisi sonlu olmalı')
    if kapasite_kwh<=0 or guc_kw<=0 or not 0<verim<=1 or not 0<=varis_soc<=hedef_soc<=100:
        raise ValueError('Şarj parametreleri geçersiz')
    return (hedef_soc-varis_soc)/100*kapasite_kwh/(guc_kw*verim)*60


def _yol_suresi(G,yol):
    toplam=0.
    for u,v in zip(yol[:-1],yol[1:]):
        t=float(G[u][v]['sure_s'])
        if not math.isfinite(t) or t<0:
            raise ValueError('Geçersiz yol süresi')
        toplam+=t
    return toplam/60


def tek_durak_sarj_planla(G,kaynak,hedef,*,istasyonlar,kapasite_kwh,
                           baslangic_soc,rezerv_soc,kutle_kg,
                           hedef_soclar=(30.,40.,50.,60.,80.,100.)):
    """Verilen istasyonlar ve sabit şarj hedefleri arasında aday şarj planı üretir.

    Bacaklar ayrı ayrı en yüksek varış SoC sağlayacak biçimde aranır;
    şarj hedefleri sınırlı listedir. En hızlı global şarj yolunu bulmaz.
    """
    if kaynak==hedef: raise ValueError('Kaynak ve hedef farklı olmalı')
    if not 0<=rezerv_soc<=baslangic_soc<=100: raise ValueError('SoC sınırları geçersiz')
    if not math.isfinite(kapasite_kwh) or kapasite_kwh<=0 or not math.isfinite(kutle_kg) or kutle_kg<=0:
        raise ValueError('Kapasite/kütle geçersiz')
    if not hedef_soclar or any(not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<=x<=100 for x in hedef_soclar):
        raise ValueError('Hedef SoC geçersiz')
    if not istasyonlar: return {'durum':'ISTASYON_YOK','secim':None,'aday_sayisi':0}
    adaylar=[]
    for st in istasyonlar:
        if st.dugum not in G or st.dugum in (kaynak,hedef): continue
        ilk=soc_en_iyi_rota(G,kaynak,st.dugum,baslangic_soc_yuzde=baslangic_soc,
            rezerv_soc_yuzde=rezerv_soc,kapasite_kwh=kapasite_kwh,kutle_kg=kutle_kg)
        if ilk['durum']!='UYGUN': continue
        varis_soc=ilk['varis_soc_yuzde']
        for h_soc in sorted(set(float(v) for v in hedef_soclar)):
            if h_soc < varis_soc - 1e-8: continue
            if h_soc < rezerv_soc: continue
            son=soc_en_iyi_rota(G,st.dugum,hedef,baslangic_soc_yuzde=h_soc,
                rezerv_soc_yuzde=rezerv_soc,kapasite_kwh=kapasite_kwh,kutle_kg=kutle_kg)
            if son['durum']!='UYGUN': continue
            m1=_yol_suresi(G,ilk['yol']); m2=_yol_suresi(G,son['yol'])
            mc=sarj_dakikasi(kapasite_kwh,varis_soc,h_soc,
                st.dc_guc_kw,st.sebekeden_bataryaya_verim)
            adaylar.append({'istasyon':st.kod,'kaynak_turu':st.kaynak,'istasyon_dugumu':str(st.dugum),
                'sarj_gucu_kw':st.dc_guc_kw,'sarj_hedef_soc':h_soc,
                'istasyona_varis_soc':varis_soc,'hedefe_varis_soc':son['varis_soc_yuzde'],
                'yol_dakika':m1+m2,'sarj_dakika':mc,'toplam_dakika':m1+m2+mc,
                'rota1':tuple(ilk['yol']),'rota2':tuple(son['yol'])})
    if not adaylar:
        return {'durum':'SARJLI_ROTA_YOK','secim':None,'aday_sayisi':0}
    aday=min(adaylar,key=lambda r:(r['toplam_dakika'],r['sarj_dakika'],r['istasyon']))
    return {'durum':'ADAY_PLAN','secim':aday,'aday_sayisi':len(adaylar),
            'uyari':'Bir durak ve sabit SoC hedefleri arasında aday; gerçek istasyon erişilebilirliği, '
                    'doluluk, soket ve doğrulanmış şarj eğrisi yok. Küresel zaman optimumu değil.'}


def istasyon_csv_yukle(path, G):
    """Kullanıcı/araştırmacı tarafından verilen node-ID tabanlı istasyon adaylarını yükler.

    CSV: kimlik,dugum,guc_kw,kaynak (isteğe bağlı: verim).
    'kaynak' yalnızca metaveridir; gerçek istasyonun doğrulandığı anlamına gelmez.
    Koordinatın ağa oturtulması, erişim, soket/operatör uygunluğu ayrıca kontrol edilir.
    """
    import csv
    from pathlib import Path
    result=[];seen=set()
    with Path(path).open('r',encoding='utf-8-sig',newline='') as file:
        reader=csv.DictReader(file)
        if reader.fieldnames is None or not {'kimlik','dugum','guc_kw','kaynak'}.issubset(reader.fieldnames):
            raise ValueError('CSV kolonları kimlik,dugum,guc_kw,kaynak olmalı')
        for row in reader:
            kod=row['kimlik'].strip()
            if not kod or kod in seen:raise ValueError('Boş/tekrarlanan istasyon kimliği')
            seen.add(kod)
            raw=row['dugum'].strip()
            dugum = raw if raw in G else None
            if dugum is None:
                try: dugum=int(raw)
                except (TypeError,ValueError):pass
            if dugum not in G:raise ValueError(f'Graf düğümü bulunamadı: {raw}')
            if not row['kaynak'].strip():raise ValueError('Kaynak alanı boş olamaz')
            result.append(SarjIstasyonu(kod,dugum,float(row['guc_kw']),
                float(row['verim']) if row.get('verim') else 0.9,row['kaynak'].strip()))
    if not result:raise ValueError('İstasyon listesi boş')
    return tuple(result)
