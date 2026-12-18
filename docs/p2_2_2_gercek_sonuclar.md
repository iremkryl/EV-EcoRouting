# P2.2.2 — İki İlçe Fizik Katsayı Duyarlılığı Sonuçları

**Kaynak:** Kullanıcının P2.2.2 `ilk6` raporları. Model A; σ30; ilçe başına 6 O-D × 3 kütle profili × 11 OAT senaryosu.

> Bu deneyde Togg ve Tesla katalog kütlesi dışında fizik katsayıları L1 varsayımıdır. Gerçek araç tüketimi veya kalibrasyonu değildir.

## Özet

| Ölçüt | Üsküdar | Kadıköy |
|---|---:|---:|
| Kayıt | 198 | 198 |
| Rota değişimi | 40 | 60 |
| Yakın eşdeğer | 20 | 37 |
| Keşifsel eşik üstü | 20 | 23 |
| En yüksek yeniden optimizasyon kazancı | 22.53 Wh | 11.05 Wh |

## Etki yönünden önemli katsayılar

| Değişen katsayı | Üsküdar: değişim / eşik üstü | Kadıköy: değişim / eşik üstü |
|---|---:|---:|
| Crr | 3/1 | 11/2 |
| CdA | 8/2 | 10/4 |
| Tahrik verimi | 1/0 | 6/1 |
| Rejenerasyon verimi | 19/15 | 18/10 |
| Yardımcı güç | 9/2 | 15/6 |

## Yorum

1. OAT değişkenleri ayrı ayrı değiştirdi; katsayıların birlikte değişmesinin etkisini bu rapordan çıkaramayız.
2. Rota değişmesi, büyük enerji farkı demek değildir. Yakın eşdeğer koşullar özellikle ayrıldı.
3. Rejenerasyon verimi, bu seçilmiş örneklemde özellikle rota seçimini etkiliyor; gerçek araç için optimum verim değeri sonucu değildir.
4. P2.2.3 birlikte değişim, üç DEM karşılaştırması ve faktöriyel etkileşim taraması bu sınırlamayı takip etmek için hazırlanmıştır.
