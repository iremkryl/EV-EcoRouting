"""İki ilçe P2.2.3 deneyini tek okunabilir sonuç raporunda birleştirir."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import median

ROOT=Path(__file__).resolve().parents[1]


def rapor_yaz(base,etiket,n_od,out):
    data=[]
    for city in ('uskudar','kadikoy'):
        stem=f'p2_2_3_{city}_{etiket}_n{n_od}'
        sf=base/(stem+'_ozet.json')
        info=json.loads(sf.read_text(encoding='utf-8'))
        for suffix,key in (('_ortak.csv','ortak_sha256'),('_dem.csv','dem_sha256'),('_etkilesim.csv','etkilesim_sha256')):
            path=base/(stem+suffix)
            if hashlib.sha256(path.read_bytes()).hexdigest()!=info[key]:
                raise ValueError(f'Hash uyuşmazlığı: {path}')
        data.append(info)
    lines=['# P2.2.3 — İki ilçe ortak fizik ve DEM dayanıklılık raporu','',
      '> Bu sonuçlar üretici onaylı Togg/Tesla enerji modeli değildir. Varsayımsal L1 katsayı senaryolarıdır.','',
      '| Ölçüt | Üsküdar | Kadıköy |','|---|---:|---:|']
    for label,key in [('Güzergâh','n_od'),('Kütle profili','n_profiller'),('DEM varyantı','n_sigma'),
      ('Ortak fizik kaydı','n_fizik_satir'),('Faktöriyel etkileşim kaydı','n_etkilesim_satir'),('Ekonomik rota değişimi','degisen_rota'),
      ('Yakın-eşdeğer değişim','yakin_esdeger'),('Eşik üstü değişim','esik_ustu'),
      ('DEM değişince farklı optimum seçilen OD × profil','dem_rota_degisen')]:
        lines.append(f'| {label} | {data[0][key]} | {data[1][key]} |')
    lines.extend(['','## Faktöriyel katsayı etkileşimleri','','Farkların farkı değerleri, sabit başlangıç yolunda hesaplanır. Bunlar etkileşimin deneysel büyüklüğünü gösterir; kalibrasyon veya nedensel saha tahmini değildir.','',
                  '## DEM karşılaştırması','','DEM kaynakları arasında farklı rota seçilmesi, mutlaka ölçülebilir enerji farkı anlamına gelmez. ','',
                  'En düşük en-kötü pişmanlık değerine sahip **aday**, yalnızca incelenen DEM varyantları açısından sağlamdır.','',
                  '## Sınırlamalar','','- Togg/Tesla yalnızca katalogdan alınan kütleyle temsil ediliyor; Crr, CdA, verimler deneysel.','- 50 kWh batarya alanı kütle senaryolarında yer tutucudur; SoC/şarj için kullanılmaz.','- Veriler trafik ve gerçek tüketim ölçümü içermiyor.','- Bu koşullu ve küçük örneklem İstanbul kent nüfusunu temsil etmez.','',
                  '## Sonraki aşamalar','','Araç parametreleri kalibrasyonu; SoC-araç profili kapasite doğrulaması; şarj ve trafik veri uygunluğu; yeni Streamlit görünümü.'])
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--etiket',required=True)
    p.add_argument('--n-od',type=int,default=6)
    a=p.parse_args()
    path=ROOT/'reports'/f'p2_2_3_iki_ilce_{a.etiket}_n{a.n_od}_rapor.md'
    if path.exists():raise FileExistsError(str(path))
    rapor_yaz(ROOT/'reports',a.etiket,a.n_od,path)
    print('RAPOR:',path)

if __name__=='__main__':main()
