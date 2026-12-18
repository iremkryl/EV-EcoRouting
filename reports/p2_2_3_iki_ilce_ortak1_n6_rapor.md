# P2.2.3 — İki ilçe ortak fizik ve DEM dayanıklılık raporu

> Bu sonuçlar üretici onaylı Togg/Tesla enerji modeli değildir. Varsayımsal L1 katsayı senaryolarıdır.

| Ölçüt | Üsküdar | Kadıköy |
|---|---:|---:|
| Güzergâh | 6 | 6 |
| Kütle profili | 3 | 3 |
| DEM varyantı | 3 | 3 |
| Ortak fizik kaydı | 594 | 594 |
| Faktöriyel etkileşim kaydı | 216 | 216 |
| Ekonomik rota değişimi | 168 | 136 |
| Yakın-eşdeğer değişim | 69 | 54 |
| Eşik üstü değişim | 99 | 82 |
| DEM değişince farklı optimum seçilen OD × profil | 15 | 7 |

## Faktöriyel katsayı etkileşimleri

Farkların farkı değerleri, sabit başlangıç yolunda hesaplanır. Bunlar etkileşimin deneysel büyüklüğünü gösterir; kalibrasyon veya nedensel saha tahmini değildir.

## DEM karşılaştırması

DEM kaynakları arasında farklı rota seçilmesi, mutlaka ölçülebilir enerji farkı anlamına gelmez. 

En düşük en-kötü pişmanlık değerine sahip **aday**, yalnızca incelenen DEM varyantları açısından sağlamdır.

## Sınırlamalar

- Togg/Tesla yalnızca katalogdan alınan kütleyle temsil ediliyor; Crr, CdA, verimler deneysel.
- 50 kWh batarya alanı kütle senaryolarında yer tutucudur; SoC/şarj için kullanılmaz.
- Veriler trafik ve gerçek tüketim ölçümü içermiyor.
- Bu koşullu ve küçük örneklem İstanbul kent nüfusunu temsil etmez.

## Sonraki aşamalar

Araç parametreleri kalibrasyonu; SoC-araç profili kapasite doğrulaması; şarj ve trafik veri uygunluğu; yeni Streamlit görünümü.
