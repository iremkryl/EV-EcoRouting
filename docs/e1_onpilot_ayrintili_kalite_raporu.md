# E1 ön-pilot ayrıntılı kalite raporu

**Girdi:** 2026-12-15 tarihinde gönderilen `e1_onpilot_detay_kontrol.zip`,
`e1_onpilot_{uskudar,kadikoy}_ilk_s42_rotalar.csv` ve iki manifest.

**Deney:** 12 yönlü OD / ilçe, aynı 12 OD her DEM'de, 0/30/45 metre sigma, Model A ve TOPLAMSAL referans araç. Toplam 24 yönlü OD seçimi, 72 OD–DEM gözlemi; bazı OD’ler ters yöndür ve sigmalar bağımsız örneklem değildir. Saha ölçümü değildir.

## Dosya bütünlüğü

- 36 satır / ilçe, 27 sütun / satır, 3 sigma × 12 OD.
- Her iki CSV'nin SHA256 değeri ilgili manifestle eşleşti.
- Gözlenen iki CSV'de **ilce** sütunu tamamen boş (`G.graph` üst verisi eksik); dosya/manifest ilçe bilgisi doğru. `e1_ana_deney.py` bu alanı CLI `--ad` girdisinden yazar.
- `tasarruf_yuzde_kosullu` boşları ölçüt tanımı gereği olabilir; sıfırla doldurulmaz.

## Sigma=30 karşılaştırması

| Ölçüt | Üsküdar | Kadıköy |
|---|---:|---:|
| OD sayısı | 12 | 12 |
| Medyan E_hızlı - E_eko | 112.227 Wh | 29.997 Wh |
| Ortalama E_hızlı - E_eko | 83.788 Wh | 147.154 Wh |
| P90 enerji farkı | 153.735 Wh | 451.509 Wh |
| Medyan ek süre | 0.591 dk | 0.874 dk |
| Medyan düz-dünya farkı | 35.747 Wh | 28.229 Wh |
| Hızlı ve eko tam aynı | 0 / 12 | 2 / 12 |
| Negatif net enerji içeren OD | 2 / 12 | 0 / 12 |
| Koşullu yüzde tanımsız OD | 2 / 12 | 1 / 12 |
| DEM değiştirilince eko yol hash'i değişen OD | 8 / 12 | 6 / 12 |

## Kadıköy yüksek P90

- OD 6, rastgele pilot: en hızlı 11.51 km / 11.93 dk / 1305.64 Wh; eko 9.43 km / 16.64 dk / 799.89 Wh; fark **505.75 Wh**, **+4.70 dk**.
- OD 8, rastgele pilot: en hızlı 9.47 km / 8.59 dk / 1250.94 Wh; eko 7.64 km / 13.50 dk / 780.87 Wh; fark **470.07 Wh**, **+4.91 dk**.
- Üçüncü yüksek örnek OD 0: **284.50 Wh** fark. n=12 küçük olduğu için P90 bu büyük değerlerden etkileniyor.
- Bu iki rotada ekonomik yol daha kısa fakat süresi daha uzun. Eğim, mesafe, hız ve yol sınıfı etkisini ayrı ablasyonlarla araştırmak gerekiyor; yüksek farkı sadece eğime bağlamak bilimsel değildir.

## Üsküdar negatif net enerji örnekleri (sigma 30)

- OD 7: hızlı **−306.20 Wh**, eko **−316.25 Wh**, fark +10.05 Wh.
- OD 11: hızlı **+36.73 Wh**, eko **−98.32 Wh**, fark +135.06 Wh.
- Negatif net enerji toparlanmış iniş enerjisi toplamının modelde tüketimden yüksek olduğu anlamına gelebilir; SoC başlangıç/batarya doyma durumu göz önüne alınmadan uygulanabilir rota/tasarruf yüzdesi iddiası kurulmaz.

## DEM ve düz dünya

- `duz_dunya_tasarruf_wh`, kenar eğimlerinin sıfırlandığı yeni maliyet fonksiyonunda en hızlı ve **yeniden optimize edilen** eko yolun farkıdır.
- Mevcut eğimli senaryonun medyanından düz dünya medyanını çıkarmak “gerçek eğim etkisi” değildir. Ayrıca sırf eğimden farklı olarak DEM değişince rota geometrisi de değişebilir.
- Usküdar: 12 OD'nin 8'inde; Kadıköy: 12 OD'nin 6'sında üç sigma arasındaki ekonomik rota hash'i en az bir kez değişti. Yolların farklı olması enerji açısından büyük farklılık demek değildir: benzer maliyetli alternatifler olabilir.

## Karar

**E1 ön-pilot kalite açısından kullanılabilir.** Fakat 12 OD ile genelleme ve tekil yüzde tasarruf iddiası yapılamaz. Sonraki çalışmada:

1. Gidiş–dönüş eşli, mesafe ve düşey yükseklik farkına göre katmanlı örneklem.
2. Negatif net enerji bayrağı ve koşullu yüzdeye dayalı yorum ayrımı.
3. Aynı OD üç DEM'de ve Bellman-Ford alt örnekleminde karşılaştırma.
4. Belirsizlik aralığını OD **çift** grupları üzerinden hesaplama.
5. Ana model olarak Model A korunmalı; saha doğrulaması, SoC ve şarj kısıtları yapılmadı.
