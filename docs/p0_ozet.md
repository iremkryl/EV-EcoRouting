# EV-EcoRouting — P0 Çıkış Raporu (P0.1–P0.4)

**Durum:** P0.1, P0.2, P0.3 ve P0.4 planlanan çalışmaları tamamlandı. **P0 araştırma kapısı koşullu:** P0.4 profil modelinin varsayılan hale getirilmesinden önce ciddi duyarlılık bulgusu gözden geçirilmeli.

**Deney etiketi:** TOPLAMSAL; batarya SoC doygunluğu, rezerv ve şarj optimizasyona dahil değil. Sonuçlar gerçek araç tüketim ölçümü değil, model varsayımlarına bağlı karşılaştırmalardır. İlçelerin pilot örnekleminden bütün İstanbul'a genelleme yapılmaz.

## P0.1 — Önceden tanımlı D5a kalite kapıları

- **Paralel kenarlar:** Üsküdar'da elenen toplam yol uzunluğu oranı yaklaşık **%0,640**, Kadıköy'de **%0,306**. Korunan kenarın %10'dan fazla yavaş olma oranı iki ilçede de **%0**. Önceden yazılı kural `elenen < %1` ve `yavaş korunan < %5` olduğu için bu örneklerde `cokluyu_tekle` korunuyor. Bazı paralel kenarlarda farklı yol sınıfı var; bu sınır kaydedildi.
- **Hız kaynağı:** Genel varsayılan hız kullanılan kenar payı Üsküdar **%0,041**, Kadıköy **%0,062**. Önceden yazılı <%2 eşiğinin altında. Ancak yol sınıfı tablosu gerçek trafik hızı değildir (Üsküdar yaklaşık %98,24; Kadıköy %88,26 tablo kaynaklı).
- **Köprü/tünel:** Beşiktaş'ta analiz edilen karma köprü/tünel bileşeninde interpolasyonun değiştirdiği iç düğüm yüksekliği yaklaşık **65,82 m** düzeyinde; sonuç coğrafi olarak doğrulanmadı. **Köprü interpolasyonu kapalı kalacak.**
- **Karar:** Üç kapının mevcut kayıtları kabul koşullarıyla tutarlı. Deney sonuçları `docs/d5a_kapilar.md` dosyasından kontrol edilmeli.

## P0.2 — Copernicus–SRTM farkının uzamsal yapısı

| Ölçüt | Üsküdar | Kadıköy |
|---|---:|---:|
| Ortak düğüm | 5.696/5.696 | 3.104/3.104 |
| Ham yükseklik farkı RMSE | 2,811 m | 2,877 m |
| Ortalama ofset çıkarılmış RMSE | 2,797 m | 2,823 m |
| Üç örneklemede range95 medyanı | 193,94 m | 194,54 m |
| Üç uyumun range95 aralığı | 161,58–200,22 m | 174,46–194,80 m |

**Yorum:** İki DEM'in farkları uzamsal korelasyon gösteriyor. Üç tohum mekânsal örnekleme kararlılığını sınar, bağımsız saha ölçümü değildir. Ortalama ofset çıkarımı dikey datum dönüşümü değildir. ~194 m range95, *iki ürün farkının* tanısal ölçeğidir; D5b/D5e sentetik hata-kernel parametresine doğrudan eşitlenemez. Gürültü 1/3/6 m ve korelasyon 15/65/90 m deneyleri birer duyarlılık senaryosudur.

## P0.3 — Çok ölçekli arazi + rampa + gürültü (D5e)

| İlçe | Pürüzlülük × gürültü × korelasyon koşulu | Eşiği sağlayan | Hiçbiri sağlamayan | H6 için keşifsel U-işareti |
|---|---:|---:|---:|---:|
| Üsküdar | 27 | 19 | 8 | 14 |
| Kadıköy | 27 | 22 | 5 | 10 |

Her ilçede **189 sigma-varyantı** (27 koşul × 7 sigma) ve **5 tohum**; özet CSV'deki her sigma varyantında **100 OD değerlendirmesi** var. Önceden belirlenen pişmanlık eşikleri: medyan R/D ≤ %1 ve P90 R/D ≤ %5; sağlayan seçenekler arasından en küçük sigma seçilir. Sağlanmayan koşullar `ARALIK_RAPORLA`.

- Üsküdar: pürüzlülük 0 / 1,5 / 3 m düzeylerinde eşiği sağlayan koşul sayısı sırasıyla **9 / 8 / 2**.
- Kadıköy: aynı düzeylerde **9 / 8 / 5**.
- H6'ya ilişkin U-işareti yalnızca keşifsel; istatistiksel olarak kanıtlanmış genel bir U eğrisi değil.
- **SCR (tasarruf yakalama oranı)**, D5b sonuçları görüldükten sonra eklendiği için *post-hoc/keşifsel* etiketiyle sunulur; T* ≥ 0,02 × D koşulu ve dışlanan OD oranı raporlanır.
- **Karar:** Tekil "doğru DEM sigma" ilan edilmez. Pürüzlülük yükseldiğinde bazı koşullarda hiçbir sigma kabul eşiklerini geçmiyor. Yumuşatma/düşük gürültü sonuçları gerçek arazi ölçümünün yerini tutmaz.

## P0.4 — Kenar içi DEM profili ablasyonu

**Ölçüm tanımı:** Uç-nokta modelinin seçtiği aynı yolun profil-modeliyle hesaplanan enerjisi ile uç-nokta enerjisi arasındaki mutlak fark, *düz yol referans enerjisi* `D_end` ile normalize edilir. Dolayısıyla aşağıdaki yüzde değerleri "gerçek tüketime göre hata" veya "profil modelinin doğruluğu" değildir. Rota değişimi, iki modelde seçilen düğüm dizilerinin aynı olmamasıdır; enerjice anlamlı rota değişim oranından farklıdır.

| İlçe | Sigma | Medyan normalize enerji farkı | P90 normalize enerji farkı | Rota değişimi | Profil pişmanlığı P90 / D | Ön-kural kararı |
|---|---:|---:|---:|---:|---:|---|
| Üsküdar | 0 m | 22.23% | 34.29% | 57% | 6.99% | PROFIL_ONER |
| Üsküdar | 30 m | 5.28% | 12.39% | 46% | 1.20% | PROFIL_ONER |
| Kadıköy | 0 m | 41.32% | 52.44% | 71% | 7.77% | PROFIL_ONER |
| Kadıköy | 30 m | 5.90% | 8.90% | 37% | 1.01% | PROFIL_ONER |

Önceden yazılı karar kuralı: medyan fark <%1 **ve** rota değişimi <%2 ise uç-nokta modeli korunsun; aksi halde profil modeli önerilsin. Dört örneklemde de eşikler aşıldı, bu yüzden `PROFIL_ONER`. Bu **doğruluk kanıtı değildir**, modele bağlı bir karar kapısıdır.

### P0.4 uzun kenarlar ve geometri kalitesi

| İlçe | Toplam yol uzunluğunda >100 m kenarların payı | Gerçek `LineString` geometri kenarı | Düz-çizgi fallback uzunluk payı |
|---|---:|---:|---:|
| Üsküdar | 55.1% | 7723/14626 | 28.0% |
| Kadıköy | 62.5% | 3648/6440 | 30.4% |

- Üsküdar: 14.626 kenar, 1.166,37 km. Kadıköy: 6.440 kenar, 591,59 km.
- **Enerji potansiyeli kontrolü:** Dört deneyde de indirgenmiş maliyet ihlali sayısı **0**. Bu, enerji ölçüm doğruluğunu değil algoritmik dönüşüm koşulunu destekler.
- **Kritik risk:** 30 m sınıfı DEM boyunca 20 m alt-parça örneklemesi, örnekleme aralığını artırarak gerçek uzamsal çözünürlüğü büyütmez. Özellikle ham DEM'de küçük yükselti dalgalanmalarını defalarca çıkış-iniş şeklinde saymak enerji maliyetini şişirebilir. Ham DEM'de medyan enerji farkı %22–41 iken sigma30'da %5–6 seviyesine düşmesi bu riski araştırmayı gerektirir.
- **Diğer risk:** Düz-çizgi fallback OSM'nin geometrisi olmayan düz kenarlarında geçerli olabilir; buna rağmen uzun yol geometrisinin temsili ve DEM'nin yol yüzeyi yerine DSM oluşu ek inceleme gerektirir. Köprü/tünel altgruplarındaki farklılıklar da raporda mevcut.
- **Karar:** P0.4'ün ön-kuralı profili öneriyor; **profil maliyetlerini gerçek tüketim olarak kalibre edilmiş kabul etmeyin.** E1'e geçerken profil için eğim gürültüsü ve örnekleme-duyarlılık kontrolü ile Copernicus/SRTM topluluğunda karşılaştırma önerilir. Model seçimi sınırlılıkları belgelenmeden tekil tasarruf yüzdesi açıklanmaz.

## P0 çıkış değerlendirmesi ve Claude'a danışılacak kararlar

**Tamamlanan:** P0.1 kalite kapıları, P0.2 uzamsal uyuşmazlık, P0.3 çok ölçekli sentetik ikiz, P0.4 profil ablasyonu. Test/senaryo sonuçları kaydedildi. Sonraki amaç gerçek yol ağında en hızlı, en kısa ve en ekonomik rotaların ve tasarruf belirsizliğinin raporlanması.

**Onay/inceleme gerektiren kritik kararlar:**

1. P0.4'ün büyük model farkları ve **profil enerjisi yanlılığı** olasılığı için hangi ek doğrulama asgari kabul kapısı olmalı? Örneğin örnekleme 10/20/30/60 m, farklı DEM sigma ve ürünler, yalnızca güvenilir OSM geometrili kenarlarda kontrol, fiziksel eğim sınırlama veya yükselme-alçalma duyarlılığı.
2. Varsayılan enerji modelini doğrudan profile geçirmek mi, yoksa E1 öncesi sınırlı bir profil güvenilirlik kontrolü mü daha doğru? `PROFIL_ONER` kararı önceden tanımlı fakat "fiziksel doğruluk" iddiası değil.
3. P0.3'ün `ARALIK_RAPORLA` koşulları ve SCR keşifsel sonuçları dikkate alındığında Copernicus ham/σ20/σ30/σ45 ve SRTM ham/σ30 topluluğu nasıl raporlanmalı?
4. Danışmana pilot gösterim amacıyla **asgari gerçek rota özelliği + Streamlit/Folium prototipi** hangi aşamadan sonra hazırlanmalı? Bilimsel olarak henüz hazır olmayan Pareto/SoC/şarj işlevleri açıkça "gelecek özellik" olmalı.
5. Sunum en son, başka bir ChatGPT sohbet dalında hazırlanacak; kavramsal fizik → graflar/düğümler → gerçek kod yolu → doğrulama → belirsizlik → canlı VS Code demolarını kapsayan bir taslak isteniyor.

**Önerilen uygulama sırası:** (i) Claude ile P0 metodolojik kontrolü → (ii) güvenli rota hesaplayan asgari E1 çekirdeği → (iii) pilot Streamlit harita demo → (iv) istatistiksel E1 genişletme/Pareto/SoC/şehir geneli planının danışmanla kararlaştırılması → (v) en son PowerPoint sunumu.

### Kaynak dosyalar (yerel proje)

- `docs/d5a_kapilar.md`
- `reports/p0_2_uskudar.json`, `reports/p0_2_kadikoy.json`
- `reports/p0_3_uskudar_tam_bes_tohum_ozet.csv`, `reports/p0_3_kadikoy_tam_bes_tohum_ozet.csv`
- `reports/p0_3_uskudar_tam_bes_tohum_sigma_kararlari.csv`, `reports/p0_3_kadikoy_tam_bes_tohum_sigma_kararlari.csv`
- `reports/p0_4_uskudar_sigma0_tam.json`, `reports/p0_4_uskudar_sigma30_tam.json`
- `reports/p0_4_kadikoy_sigma0_tam.json`, `reports/p0_4_kadikoy_sigma30_tam.json`

*Not:* Bu rapor, konuşmada paylaşılan deney çıktıları ve ilgili kod tasarımları üzerinden hazırlanmıştır; yerel bilgisayardaki kaynakların yeniden çalıştırılmış bağımsız doğrulaması değildir. Tam log/manifest/hash kayıtları yerel proje içinde korunmalıdır.
