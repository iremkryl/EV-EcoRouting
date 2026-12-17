# EV-EcoRouting P1.3 — Tabakalı Pareto Stres Testi ve Pilot v0.4

## Kapsam

- İlçeler: Üsküdar ve Kadıköy; sigma=30 m; Model A uç-nokta, 1.800 kg/50 kWh deneysel referans araç.
- 18 yol koşulu tabakası × 1 gidiş-dönüş çifti/ilçe = 36 yönlü OD/ilçe, toplam **72 OD**.
- Tam iki amaçlı Pareto araması: süre (s) ve toplamsal batarya enerjisi (J); 25.000 etiket ve sorgu başına 30 sn sınırı. Negatif enerji kenarları potansiyelle yeniden ağırlıklandırılır.
- Veriler `p1_3_tabakali_sonuclar.zip` üzerinden incelendi; sekiz dosya, sonuç CSV ve Pareto nokta CSV'lerinin manifest SHA256 değerleri doğrulandı.

## Doğrudan hesaplanan sonuçlar

| Ölçüt | Üsküdar | Kadıköy |
|---|---:|---:|
| Doğrulanan OD | 36/36 | 36/36 |
| Etiket / süre sınırına takılan | 0 / 0 | 0 / 0 |
| Pareto rotası toplamı | 234 | 169 |
| Pareto rota sayısı medyanı | 4,0 | 3,5 |
| En büyük Pareto kümesi | 26 | 13 |
| Hesaplama süresi medyanı | 0,0338 sn | 0,01515 sn |
| En yüksek hesaplama süresi | 0,0812 sn | 0,0472 sn |
| Maksimum üretilen etiket | 7.492 | 3.976 |
| En hızlıya göre dengeli medyan enerji farkı | 10,317 Wh | 7,640 Wh |
| En hızlıya göre dengeli medyan ek süre | 0,0538 dk (~3,23 sn) | 0,0701 dk (~4,21 sn) |
| Pareto'da tek rota bulunan sorgu | 7 | 10 |
| Dengeli rota her iki uçtan farklı | 26 | 22 |

**Kabul kararı:** Bu 72 OD için tam-küme sınırı geçildi; bütün sorgularda Pareto süresi ve enerji uçları tek amaçlı A* ile uyumlu. P1.3 pilot stres doğrulaması geçti. Ancak bu örneklem İstanbul geneline ilişkin hız/başarı garantisi değildir. Uç optimumların eşleşmesi, bütün olası Pareto rotalarının kuramsal olarak eksiksiz olduğunu tek başına ispatlamaz; sentetik küçük-graf oracle testleri ayrı korumadır.

**Önemli sınırlar:** Toplamsal enerji modeli batarya doygunluğu, başlangıç SoC, güvenlik rezervi, şarj, trafik ve dur-kalk hesabı içermez. Aynı rotada net enerji negatif olabilir. Enerji farkları araç üzerinde ölçülmemiştir. Dengeli yol seçiminde min–max normalize zaman/enerji pişmanlığı eşit ağırlıklı geçici kuraldır; danışman değerlendirmesi bekler. “Dengeli” ayrı bir yol olmak zorunda değildir.

## Streamlit pilot v0.4

Bu sürümün v0.3'e göre farkları:

1. Sol panelde **Dengeli rotayı hesapla (deneysel)** kutusu isteğe bağlıdır. Kapalıyken eski üç rota aynen çalışır.
2. Açıldığında P1 hedefe yönelik budamalı Pareto araması, 25.000 etiket/30 sn sınırıyla gerçekleştirilir. Tamamlanamayan sonuç **dördüncü rota olarak eklenmez**.
3. Sorgu başarılıysa **Dengeli (mor)** dördüncü harita katmanı, tablo satırı, yükseklik ve enerji grafiği eklenir.
4. **Zaman–enerji dengesi** sekmesi, Pareto seçeneklerinin süre/enerji saçılımını ve seçilen dengeli noktayı gösterir. Tek seçenek olduğunda ayrı rota üretilmez.
5. Mevcut hızlı/kısa/ekonomik algoritmaları, DEM ön işleme, P0.5 ve E1 deney kodları değişmez.

## Kurulum ve test

Proje ana klasöründe, v0.3 ve P1.3 kurulu iken:

```powershell
Expand-Archive -Path '.\EV_EcoRouting_Streamlit_Pilot_v0_4_Dengeli_Rota.zip' -DestinationPath '.' -Force

python -m pytest -q tests\test_pilot_servis.py tests\test_pilot_gorseller.py tests\test_pilot_v02.py tests\test_pilot_v03.py tests\test_pilot_v04.py tests\test_pareto_rota.py tests\test_p1_gercek.py tests\test_p1_hedef_budama.py tests\test_p1_tabakali_orneklem.py

python -m streamlit run scripts\pilot_uygulama.py
```

Yerel yeniden kurulan proje kodlarında ilgili **59/59 test başarılıdır**. Gerçek Üsküdar veri dosyaları ve Windows Streamlit tarayıcı testi kullanıcı ortamında ayrıca kontrol edilmelidir.

Pilot kontrol: Üsküdar, Doğu → Batı, sigma30 seç; rotaları hesapla; “Dengeli rotayı hesapla”yı aç. Mor rotayı ve zaman–enerji saçılımını gör; kapatınca eski üç rotanın kaldığını doğrula. Gidiş/dönüş ters çevirip seçili isimleri kontrol et. Bir sorgu sınırı aşarsa dördüncü rota gösterilmemelidir.

**GitHub Desktop:** P1.3 ve v0.4 gerçek graf görsel testi yapılana kadar yeni commit önerilmez.
