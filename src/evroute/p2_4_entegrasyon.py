"""P2.4: fiziksel tutarlı SENARYO trafik, OSM şarj adayı ve SoC entegrasyonu.

Bu modül gerçek trafik, gerçek istasyon müsaitliği veya üretici enerji modeli sağlamaz.
İstasyonların OSM verisi yalnızca doğrulanmamış, zaman damgalı aday verisidir.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, replace, asdict
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import math
import re

from evroute.enerji_modeli import kenar_enerjisi
from evroute.p2_2_kutle_senaryolari import kutle_senaryosu
from evroute.p2_3_sarj_prototip import SarjIstasyonu, tek_durak_sarj_planla
from evroute.p2_1_soc_rota import soc_en_iyi_rota
from evroute.rota_motoru import RotaMotoru
from evroute.soc_simulasyon import yol_soc_kontrolu
from evroute.pilot_servis import DugumIndeksi, ana_bilesen_dugumleri

# Trafik katsayıları ölçülmüş hızlar değildir; dur-kalk içermez.
TRAFIK = {
    'serbest': {'ana': 1.0, 'yerel': 1.0},
    'orta': {'ana': .85, 'yerel': .70},
    'yogun': {'ana': .65, 'yerel': .45},
}
KAPASITELER = {'referans': (50., 60.), 'tesla': (55., 65.), 'togg': (70., 80.)}
PROFIL_KODLARI = {'referans': 'referans', 'tesla': 'tesla_modely_rwd_2026',
                  'togg': 'togg_t10x_v2_2025'}
KONUM_CSV_ALANLARI = ('kimlik', 'ad', 'enlem', 'boylam', 'erisim', 'soket',
                      'dc_guc_kw', 'kaynak', 'indirme_utc', 'osm_link')
ANA_YOLLAR = {'motorway', 'motorway_link', 'trunk', 'trunk_link', 'primary',
              'primary_link', 'secondary', 'secondary_link'}


def arac_olustur(kod: str, kapasite_kwh: float):
    """Kütle senaryosu + AÇIKÇA hipotetik kullanılabilir batarya."""
    if kod not in PROFIL_KODLARI or float(kapasite_kwh) not in KAPASITELER[kod]:
        raise ValueError('Araç/kapasite senaryosu bilinmiyor')
    arac = kutle_senaryosu(PROFIL_KODLARI[kod]).arac
    return replace(arac, kullanilabilir_kapasite_kwh=float(kapasite_kwh))


def _ana_yol(highway):
    if isinstance(highway, (list,tuple,set)):
        return any(str(h).lower() in ANA_YOLLAR for h in highway)
    return str(highway).lower() in ANA_YOLLAR


def trafik_senaryosu_grafi(G, arac, trafik='serbest'):
    """G ve kenar sözlükleri değiştirilmez; hız, süre, enerji birlikte değişir.

    Gerçek trafik verisi yoktur. Baseline hız önceden hesaplı 'hiz_kmh'dir,
    yeniden normalize ederek katsayıyı iki kez uygulamamak için grafın
    'p24_baslangic_hizi_kmh' özniteliği varsa o okunur.
    """
    if trafik not in TRAFIK:
        raise ValueError('Bilinmeyen trafik senaryosu')
    H=G.copy()
    for u,v,d in H.edges(data=True):
        try:
            L=float(d['uzunluk_m']); dh=float(d['dh_m'])
            hiz=float(d.get('p24_baslangic_hizi_kmh',d['hiz_kmh']))
        except (KeyError,ValueError,TypeError) as exc:
            raise ValueError(f'{u}->{v}: kenar fizik/hız özelliği eksik') from exc
        if not all(math.isfinite(x) for x in (L,dh,hiz)) or L<=0 or hiz<=0:
            raise ValueError(f'{u}->{v}: geçersiz hız veya uzunluk')
        faktor=TRAFIK[trafik]['ana' if _ana_yol(d.get('highway','')) else 'yerel']
        yeni_hiz=hiz*faktor
        e=kenar_enerjisi(L,dh,yeni_hiz/3.6,arac)
        d.update(p24_baslangic_hizi_kmh=hiz,hiz_kmh=yeni_hiz,sure_s=e.sure_s,
                 batarya_j=e.batarya_j,p24_trafik_faktoru=faktor)
    H.graph.update(p24_trafik=trafik, p24_enerji_modeli='L1_SENARYO',
                   p24_kapasite_turu='HİPOTETİK')
    return H


def _sayi(x):
    try:
        val=float(x)
        return val if math.isfinite(val) else None
    except (ValueError,TypeError):
        return None


def _kw(x):
    """OSM'de '150 kW', '150kW; 50 kW' vb. açık değerler. Bilinmeyen -> None."""
    if x is None or not isinstance(x,str): return None
    powers=[]
    for part in x.split(';'):
        s=part.strip().lower().replace(',','.')
        m=re.fullmatch(r'(\d+(?:\.\d+)?)\s*(kw|w)',s)
        if m:
            val=float(m.group(1))/(1000. if m.group(2)=='w' else 1.)
            if val>0 and math.isfinite(val):powers.append(val)
    return min(powers) if powers else None


def _soket_mevcut(x):
    if x is None:return False
    s=str(x).strip().lower()
    if s in ('yes','designated'):return True
    if s in ('no','0','nan','none',''):return False
    try:return float(s)>0
    except ValueError:return False


def osm_kayitlarini_csvye(geodataframe):
    """OSMnx features_from_place sonucunu kanıtlanabilir konum snapshot'una çevirir."""
    if geodataframe.crs is None:raise ValueError('OSM veri koordinat sistemi belirtilmemiş')
    df=geodataframe.to_crs('EPSG:4326')
    out=[]
    simdi=datetime.now(timezone.utc).isoformat(timespec='seconds')
    for index,row in df.iterrows():
        if row.get('amenity')!='charging_station':continue
        geometry=row.geometry
        if geometry is None or geometry.is_empty:continue
        p=geometry if geometry.geom_type=='Point' else geometry.representative_point()
        if not (-90<=p.y<=90 and -180<=p.x<=180):continue
        if isinstance(index,tuple) and len(index)>=2:
            tur, osm_id = str(index[0]), str(index[1])
        else:
            tur, osm_id = 'unknown', str(index)
        power=_kw(row.get('socket:type2_combo:output'))
        socket='CCS2' if _soket_mevcut(row.get('socket:type2_combo')) else 'BILINMIYOR'
        access=str(row.get('access','')).strip().lower()
        if access in ('nan','none'):access=''
        if str(row.get('motorcar','')).lower()=='no':access='no'
        out.append({'kimlik':f'OSM_{tur}_{osm_id}',
            'ad':str(row.get('name','')).strip() if str(row.get('name','')).lower()!='nan' else '',
            'enlem':f'{p.y:.8f}', 'boylam':f'{p.x:.8f}',
            'erisim':access or 'bilinmiyor', 'soket':socket,
            'dc_guc_kw':f'{power:g}' if power is not None else '',
            'kaynak':'OPENSTREETMAP_DOGRULANMAMIS', 'indirme_utc':simdi,
            'osm_link':f'https://www.openstreetmap.org/{tur}/{osm_id}' if tur in ('node','way','relation') else ''})
    return out


def csv_metni(kayitlar):
    dest=StringIO(newline='')
    wr=csv.DictWriter(dest,fieldnames=KONUM_CSV_ALANLARI,lineterminator='\n')
    wr.writeheader()
    for r in kayitlar:wr.writerow({k:r.get(k,'') for k in KONUM_CSV_ALANLARI})
    return dest.getvalue()


def osm_indir(ilce: str, hedef_dosya):
    """Yalnız açıkça istenince internet erişimi; yerel dosyayı üzerine yazmaz."""
    if ilce not in ('uskudar','kadikoy','besiktas','kartal'):
        raise ValueError('İlçe izin listesinde yok')
    path=Path(hedef_dosya)
    if path.exists():raise FileExistsError(f'OSM snapshot zaten mevcut: {path}')
    import osmnx as ox  # ağ erişimi olan kullanıcı ortamında çalışır
    places={'uskudar':'Üsküdar, İstanbul, Türkiye',
            'kadikoy':'Kadıköy, İstanbul, Türkiye',
            'besiktas':'Beşiktaş, İstanbul, Türkiye',
            'kartal':'Kartal, İstanbul, Türkiye'}
    features=ox.features_from_place(places[ilce],tags={'amenity':'charging_station'})
    rows=osm_kayitlarini_csvye(features)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        f.write(csv_metni(rows))
    return len(rows)


@dataclass(frozen=True)
class IstasyonAdayi:
    kod: str
    dugum: object | None
    mesafe_m: float | None
    guc_kw: float | None
    durum: str
    ad: str
    kaynak: str
    osm_link: str


def istasyon_eslestir(G, csv_icerigi: str, *, azami_mesafe_m=150., sadece_scc=True):
    """Koordinat -> izinli yönlü graf düğümü; yalnız açık CCS2/güç/erişim adaydır.

    Yakın düğüm fiziksel giriş yolu veya operatör doğrulaması ANLAMINA GELMEZ.
    """
    if not 0 < float(azami_mesafe_m) <= 1000:
        raise ValueError('Eşleştirme eşiği 0–1000m aralığında olmalı')
    reader=csv.DictReader(StringIO(csv_icerigi.lstrip('\ufeff')))
    if reader.fieldnames is None or not {'kimlik','enlem','boylam','erisim','soket','dc_guc_kw','kaynak'}.issubset(reader.fieldnames):
        raise ValueError('İstasyon CSV kolonları eksik')
    izinli=ana_bilesen_dugumleri(G) if sadece_scc and G.graph.get('kapsam')!='istanbul' else None
    idx=DugumIndeksi.olustur(G, izinli)
    son=[];ids=set()
    for row in reader:
        kod=str(row.get('kimlik') or '').strip()
        if not kod or kod in ids:raise ValueError('Boş/tekrarlı istasyon kimliği')
        ids.add(kod)
        lat=_sayi(row.get('enlem'));lon=_sayi(row.get('boylam'))
        guc=_sayi(row.get('dc_guc_kw'))
        if lat is None or lon is None or not 40<lat<42 or not 27.5<lon<31:
            durum='GECERSIZ_KONUM';dugum=None;mesafe=None
        else:
            dugum,mesafe=idx.en_yakin_latlon(lat,lon)
            erisim=str(row.get('erisim') or '').strip().lower()
            soket=str(row.get('soket') or '').strip().upper()
            if mesafe>azami_mesafe_m:durum='YOLDAN_UZAK'
            elif erisim not in ('yes','public','permissive'):durum='ERISIM_DOGRULANMADI'
            elif soket!='CCS2':durum='CCS2_DOGRULANMADI'
            elif guc is None or guc<=0:durum='GUCU_BILINMIYOR'
            else:durum='OSM_ADAYI_DOGRULANMAMIS'
        son.append(IstasyonAdayi(kod,dugum,mesafe,guc,durum,
            str(row.get('ad') or ''),str(row.get('kaynak') or ''),str(row.get('osm_link') or '')))
    return tuple(son)


def tek_durak_gercek_aday(G,s,t,*,adaylar,kapasite_kwh,soc,rezerv,kutle_kg,
                           en_fazla_istasyon=2):
    """Yalnız erişimi/CCS2/gücü işaretli OSM adaylarını prototip planlayıcıya verir.

    Operatör/soket/doğrulama yok: sonuç kesin gerçek durak önerisi değildir.
    """
    if en_fazla_istasyon<1:raise ValueError('En az bir aday değerlendirilmeli')
    uygun=[a for a in adaylar if a.durum=='OSM_ADAYI_DOGRULANMAMIS' and a.dugum not in (s,t)]
    uygun.sort(key=lambda a:(float(a.mesafe_m),a.kod))
    stations=[SarjIstasyonu(a.kod,a.dugum,a.guc_kw,kaynak='OSM_KONUM_ADAYI')
              for a in uygun[:en_fazla_istasyon]]
    if not stations:return {'durum':'DOGRULANABILIR_ADAY_YOK','secim':None,'aday_sayisi':0,
        'uyari':'OSM verisi güncellik, müsaitlik, soket ve erişim garantisi vermez.'}
    r=tek_durak_sarj_planla(G,s,t,istasyonlar=stations,kapasite_kwh=kapasite_kwh,
          baslangic_soc=soc,rezerv_soc=rezerv,kutle_kg=kutle_kg,
          hedef_soclar=(30.,50.,80.,100.))
    return {**r,'veri_turu':'DOGRULANMAMIS_OSM_ADAYLARI',
            'incelenen_istasyon':len(stations)}


def tek_od_hesapla(G,s,t,*,arac_kodu='referans',kapasite_kwh=50.,baslangic_soc=25.,
                    rezerv_soc=20.,trafik='serbest'):
    """Aynı trafik/araç grafında hızlı, eko ve SoC rotalarını karşılaştırır."""
    if not 0<=rezerv_soc<=baslangic_soc<=100:raise ValueError('Geçersiz SoC')
    arac=arac_olustur(arac_kodu,kapasite_kwh)
    H=trafik_senaryosu_grafi(G,arac,trafik)
    return senaryo_grafi_od(H,s,t,arac,baslangic_soc,rezerv_soc), H


def senaryo_grafi_od(H,s,t,arac,soc,rezerv,*,motor=None):
    if motor is None:
        motor=RotaMotoru(H,arac=arac)
    elif motor.G is not H or motor.arac!=arac:
        raise ValueError('Senaryo motoru farklı graf/araca ait')
    eko=motor.en_ekonomik(s,t)
    hizli=motor.en_hizli(s,t)
    if eko is None or hizli is None:
        return {'durum':'YOL_YOK'}
    def _baz(yol):
        k=yol_soc_kontrolu(H,yol,kullanilabilir_kapasite_kwh=arac.kullanilabilir_kapasite_kwh,
                          baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv)
        return {'uygun':k.tamamlandi,'varis_soc':k.varis_soc_yuzde,
                'enerji_wh':sum(H[u][v]['batarya_j'] for u,v in zip(yol[:-1],yol[1:]))/3600.,
                'sure_dk':sum(H[u][v]['sure_s'] for u,v in zip(yol[:-1],yol[1:]))/60.,
                'yol':tuple(yol)}
    e=_baz(eko.yol);h=_baz(hizli.yol)
    # Tam graf doğrulamalı CSR optimumu rezervi koruyor ve doyum kaybı
    # yaşamıyorsa hiçbir alternatif daha fazla varış şarjı sağlayamaz:
    # varış = başlangıç - net enerji - depolanamayan rejenerasyon.
    from evroute.hizli_rota_motoru import HizliRotaMotoru
    kontrol=yol_soc_kontrolu(H,eko.yol,kullanilabilir_kapasite_kwh=arac.kullanilabilir_kapasite_kwh,
                            baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv) if isinstance(motor,HizliRotaMotoru) else None
    if kontrol is not None and kontrol.tamamlandi and kontrol.toplam_depolanan_rejen_kaybi_wh==0:
        opt={'durum':'UYGUN','yol':tuple(eko.yol),'varis_soc_yuzde':kontrol.varis_soc_yuzde,
             'en_dusuk_soc_yuzde':kontrol.en_dusuk_soc_yuzde,
             'depolanamayan_rejen_wh':0.,'model_net_enerji_wh':kontrol.toplam_model_net_enerji_wh,
             'ziyaret_edilen':eko.ziyaret_edilen,'uyari':'Kısıtsız enerji optimumu rezervi korudu; doyum kaybı yok.',
             'kanit':'KISITSIZ_ENERJI_OPTIMUMU_SOC_UYGUN'}
    else:
        opt=soc_en_iyi_rota(H,s,t,baslangic_soc_yuzde=soc,rezerv_soc_yuzde=rezerv,
                           kapasite_kwh=arac.kullanilabilir_kapasite_kwh,kutle_kg=arac.kutle_kg)
    if opt['durum']=='UYGUN':
        opt['sure_dk']=sum(H[u][v]['sure_s'] for u,v in zip(opt['yol'][:-1],opt['yol'][1:]))/60.
        opt['eko_yoluyla_ayni']=tuple(opt['yol'])==tuple(eko.yol)
        # Rezerv üstündeki gerçek model marjı: çok küçük pozitif farklar uyarılır.
        opt['rezerv_marji_wh']=(opt['en_dusuk_soc_yuzde']-rezerv)*arac.kullanilabilir_kapasite_kwh*10
        opt['marj_durumu']='SINIRDA_50WH_ALTI' if opt['rezerv_marji_wh']<50 else 'MARJ_50WH_USTU'
    return {'durum':'TAMAMLANDI','hizli':h,'eko':e,'soc_opt':opt,
        'arac_kutle_kg':arac.kutle_kg,'kapasite_kwh':arac.kullanilabilir_kapasite_kwh,
        'uyari':'Trafik senaryosu ve kullanılabilir kapasite varsayımsaldır; gerçek ölçüm değil.'}
