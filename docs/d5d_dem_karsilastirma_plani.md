# D5d – Copernicus / SRTM uyuşmazlık analizi (ön kontrol)

## Amaç
- Aynı OSM düğümlerinde iki yükseklik ürününü karşılaştırıp yükseklik/eğim farklarının boyutunu ölçmek.
- Aşırı eğim, kısa/uzun kenar oranı ve tünel/köprü etkilerini kıyaslamak.
- Sonuçları D5b'nin varsayımsal gürültü düzeyleriyle **nitel** ilişkilendirmek.

## Girdiler
- Mevcut `data/processed/{ad}_yuksek.pkl` ve Copernicus GLO-30 kaynak karoları değişmez.
- NASA Earthdata SRTMGL1 V003 HGT karoları kullanıcı tarafından indirilir.
- `data/raw/srtm/` içinde aşağıdaki örüntüler desteklenir:
  - `N40E028.SRTMGL1.hgt.zip` (NASA orijinal ZIP; otomatik açılır)
  - `N40E028.hgt` (standart HGT)
  - `N40E028*.tif` veya `.tiff` (EPSG:4326, 1 yay saniyesi, 1 derece)
- Gerekli karo kümesi graf sınırlarına göre otomatik hesaplanır. İstanbul için adaylar: N40E028, N40E029, N41E028, N41E029.

## İş akışı
1. `python scripts/d5d_karo_kontrol.py --ad uskudar`
2. `python scripts/d5d_dem_karsilastir.py --ad uskudar`
3. `python scripts/d5d_dem_karsilastir.py --ad kadikoy`
4. Çıkan `reports/d5d_dem_karsilastirma_*.json` dosyalarını incele.

## Bilimsel sınırlamalar
- Copernicus GLO-30 bir düzenlenmiş DSM ve EGM2008 dikey referanslıdır.
- SRTMGL1 V003 EGM96 yükseklik referansı kullanır. **Bu kod datum dönüşümü yapmaz.** Yükseklik farkından medyan ofset ve düzlem çıkarılmış alternatifler yalnızca TANIDIR, geoid dönüşümü değildir.
- İki ürünün farkı, tek başına birinin gerçek hata düzeyini veya gürültü standart sapmasını belirlemez. Veri kaynakları kısmen bağımlıdır, her ikisinin de yapı/bitki etkisi ve zaman farkları olabilir.
- Enlem ve boylamda aynı düğüm konumları, aynı çift doğrusal örnekleme uygulanır. Eğimin uzunluk paydası aynı yol ağı üzerinden alınır.
- En yakın σ seçimi D5b+D5c+D5d değerlendirmesi ile, belirsizlik ve danışman onayı sonrasında ele alınacaktır.
- Ham çıktı ve analiz denemeleri raporlanır; gerçeğe uydurmak için test eşikleri değiştirilmez.
