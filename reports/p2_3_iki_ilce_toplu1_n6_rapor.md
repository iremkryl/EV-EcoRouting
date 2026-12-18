# P2.3 — SoC ve senaryo kapasiteleri

> Togg/Tesla kullanılabilir batarya kapasiteleri **hipotetik deney seçenekleridir**. Bu rapor gerçek araç tüketimi veya şarj istasyonu listesi değildir.

| İlçe | Koşul | Uygun SoC rotası | Temel eko yol uygun |
|---|---:|---:|---:|
| uskudar | 144 | 122 | 121 |
| kadikoy | 144 | 131 | 131 |

## Kısıtlar
- Araç kütleleri katalog senaryosudur; CdA, Crr, verimler ortak L1.
- Referans 50 kWh varsayımdır; Togg 70/80 kWh ve Tesla 55/65 kWh varsayımları gerçek değer değildir.
- Hesaplamalar şarjsız ve kenar sonu SoC kısıtlıdır.
- `p2_3_sarj_sentetik_*.json` dosyasındaki istasyon gerçekte yoktur; yalnız testtir.
- Şarj durakları için gerçek koordinat, soket uyumluluğu, müsaitlik ve güç eğrisi daha sonra doğrulanmalıdır.
- Bu deneylerin SoC yüzde değerleri farklı batarya kapasitesi senaryolarında doğrudan araç verimliliği kıyası değildir.
