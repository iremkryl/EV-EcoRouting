"""İl sınırı ilişkisi üzerinden tek sorguyla OSM şarj snapshot'u."""
from __future__ import annotations
import math

ENDPOINTS = (
    'https://maps.vk.com/osm/tools/overpass/api/interpreter',
    'https://overpass.private.coffee/api/interpreter',
    'https://overpass.nextgis.com/api/interpreter',
)

def sorgu_hazirla(sinir):
    if str(sinir.get('osm_type','')).lower() not in ('relation','r'):
        raise ValueError('İl sınırının OSM relation kaydı gerekli.')
    osm_id = int(sinir['osm_id'])
    if osm_id <= 0:
        raise ValueError('Geçersiz OSM relation kimliği.')
    area_id = 3600000000 + osm_id
    return area_id, (f'[out:json][timeout:35];area({area_id})->.il;'
                     '.il out ids;nwr["amenity"="charging_station"](area.il);out center;')

def yaniti_kayitlara(payload, area_id, polygon):
    import geopandas as gpd
    import pandas as pd
    from shapely.geometry import Point
    from evroute.p2_4_entegrasyon import osm_kayitlarini_csvye
    if not isinstance(payload,dict) or payload.get('remark') or not isinstance(payload.get('elements'),list):
        raise ValueError('Eksik veya hatalı Overpass JSON yanıtı.')
    elements=payload['elements']
    if not any(e.get('type')=='area' and e.get('id')==area_id for e in elements):
        raise ValueError('İstanbul sorgu alanı sunucuda bulunamadı.')
    records=[]; keys=[]; seen=set()
    for e in elements:
        tags=e.get('tags',{})
        if tags.get('amenity')!='charging_station':
            continue
        typ=e.get('type'); oid=e.get('id')
        if typ not in ('node','way','relation') or not isinstance(oid,int) or oid<=0:
            raise ValueError('Geçersiz OSM istasyon kimliği.')
        pos=e if typ=='node' else e.get('center',{})
        lat,lon=float(pos['lat']),float(pos['lon'])
        if not (math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180):
            raise ValueError('Geçersiz istasyon koordinatı.')
        point=Point(lon,lat)
        key=(typ,oid)
        if key in seen or not polygon.covers(point):
            continue
        seen.add(key)
        records.append({**tags,'geometry':point});keys.append(key)
    if not records:
        raise ValueError('İl sınırı içinde şarj kaydı alınamadı; boş liste yazılmadı.')
    df=gpd.GeoDataFrame(records,geometry='geometry',crs='EPSG:4326',
                        index=pd.MultiIndex.from_tuples(keys,names=['element','id']))
    return osm_kayitlarini_csvye(df)

def indir(sinir,polygon, *, endpoints=ENDPOINTS,post=None):
    if post is None:
        import requests
        post=requests.post
    area_id,query=sorgu_hazirla(sinir)
    errors=[]
    for url in endpoints:
        try:
            print(f'OSM şarj sorgusu: {url}',flush=True)
            resp=post(url,data={'data':query},timeout=(8,45))
            resp.raise_for_status()
            rows=yaniti_kayitlara(resp.json(),area_id,polygon)
            return rows,url
        except Exception as exc:
            msg=f'{url}: {type(exc).__name__}: {str(exc)[:200]}'
            print(msg,flush=True);errors.append(msg)
    raise RuntimeError('OSM şarj sorguları başarısız. '+' | '.join(errors))
