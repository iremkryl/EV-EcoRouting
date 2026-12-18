# P2.2.3 — Üsküdar/Kadıköy toplu deney kapanış notu

Kaynak: `p2_2_3_iki_ilce_ortak1_n6.zip` içindeki orijinal CSV ve JSON raporları.
Karşılaştırmalar gerçek ölçüm veya üretici onaylı Togg/Tesla tüketimi değildir.

## Kayıt kontrolü

| Ölçüt | Üsküdar | Kadıköy | Toplam |
|---|---:|---:|---:|
| Ortak fizik senaryosu | 594 | 594 | 1.188 |
| DEM dayanıklılığı | 18 | 18 | 36 |
| Faktöriyel etkileşim satırı | 216 | 216 | 432 |
| Ekonomik rota değişimi | 168 | 136 | 304 |
| Yakın eşdeğer değişim | 69 | 54 | 123 |
| Keşifsel eşik üstü değişim | 99 | 82 | 181 |
| DEM'le optimum rota değişen OD × kütle profili | 15/18 | 7/18 | 22/36 |

Kayıtların tümünde CSV SHA256 özetleri eşleşti. Eksik ve tamamen tekrarlanmış satır bulunmadı.

## Enerji farkı ve DEM

| Ölçüt | Üsküdar | Kadıköy |
|---|---:|---:|
| En büyük senaryo-yeniden optimizasyon kazancı | 16,69 Wh | 24,61 Wh |
| En büyük DEM minimax model içi pişmanlığı | 6,70 Wh | 31,89 Wh |
| DEM minimax model içi pişmanlığı medyanı | 0,70 Wh | 0,00 Wh |

- 304/1.188 değişen yol, bir güzergâh farkıdır; 123/304 değişimin modele göre enerji avantajı küçük ve yakın-eşdeğer sınıfındadır.
- 11 birleşik parametre varyantı ve üç sigma seçenekli ortak örneklem, sistematik fizik duyarlılığı sağlar; altı güzergâh genelleme için sınırlıdır.
- DEM'nin minimax pişmanlığı alternatif DEM modelleri altındaki *hesaplanan* enerjidir; gerçek zeminin ölçülmüş doğruluk sınırı değildir.
- 432 etkileşim kaydı belirli sabit yollarda hesaplanmıştır. Bu bir gerçek sürüşün nedensel etki ölçümü değildir.
- Togg/Tesla kaydı yalnızca kütle senaryosunu ayırır; bilinmeyen CdA, Crr, verimler ve batarya parametreleri resmî araç kalibrasyonu değildir.

## Kapanış

P2.2.3 keşifsel fizik ve DEM duyarlılığı araştırması tamamlandı. Sonraki adım, kullanılabilir kapasitesi resmî olarak doğrulanmamış araçlarda farklı kapasite varsayımlarının SoC uygulanabilirliği üzerindeki etkisini ölçmek ve şarj istasyonları için gerçek veri entegrasyonunu bağımsız olarak doğrulamaktır.
