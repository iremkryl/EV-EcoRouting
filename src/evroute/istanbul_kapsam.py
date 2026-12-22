"""Şehir ağı kapsamı, koordinat seçimi ve yerel hazırlık sözleşmesi."""
from pathlib import Path
import math

ISTANBUL='istanbul'
ISTANBUL_SORGU={'state':'İstanbul','country':'Türkiye'}
# Yaklaşık ilçe merkezleri, adres veya kesin yol noktası değil.
CAPALAR={'Silivri':(41.075,28.246),'Çatalca':(41.143,28.461),
         'Beşiktaş':(41.043,29.009),'Üsküdar':(41.025,29.015),
         'Kartal':(40.893,29.189),'Şile':(41.175,29.612),
         'Adalar':(40.874,29.128)}
AZAMI_ESLESME_M=1000.


def il_siniri_dogrula(polygon):
    from shapely.geometry import Point
    if polygon.geom_type not in ('Polygon','MultiPolygon') or polygon.is_empty or not polygon.is_valid:
        raise ValueError('İstanbul il sınırı için geçerli alan geometrisi gerekli.')
    eksik=[ad for ad,(lat,lon) in CAPALAR.items() if not polygon.covers(Point(lon,lat))]
    if eksik:
        raise ValueError('İl sınırı kontrolü başarısız; dışarıda kalan merkezler: '+', '.join(eksik))
    return polygon


def sigma_secenekleri(ad):
    return (30,) if ad==ISTANBUL else (0,30,45)


def veri_hazir(root,ad):
    root=Path(root)
    return ((root/'data'/'raw'/f'{ad}_yol_agi.graphml').is_file()
            and all((root/'data'/'processed'/f'{ad}_enerji_dem{s}.pkl').is_file()
                    for s in sigma_secenekleri(ad)))


def konum_esle(idx, lat, lon, *, azami_m=AZAMI_ESLESME_M):
    if not math.isfinite(azami_m) or azami_m<=0:
        raise ValueError('Geçersiz eşleşme sınırı')
    n,d=idx.en_yakin_latlon(float(lat),float(lon))
    if not math.isfinite(d) or d>azami_m:
        raise ValueError(f'Seçilen konum yol ağından {d:.0f} m uzakta. En fazla {azami_m:g} m.')
    return n,d


def konum_cifti(idx, bas, son):
    s,ds=konum_esle(idx,*bas)
    t,dt=konum_esle(idx,*son)
    if s==t:
        raise ValueError('Başlangıç ve hedef aynı yol düğümüne denk geliyor; farklı noktalar seç.')
    return s,t,ds,dt


def sehir_ornekleri(idx):
    pairs=(('Beşiktaş','Üsküdar'),('Üsküdar','Beşiktaş'),('Üsküdar','Kartal'),
           ('Kartal','Üsküdar'),('Silivri','Beşiktaş'),('Üsküdar','Şile'))
    sonuc=[]
    for a,b in pairs:
        try:
            s,t,_,_=konum_cifti(idx,CAPALAR[a],CAPALAR[b])
        except ValueError:
            continue
        sonuc.append((f'{a} → {b}',s,t))
    return sonuc
