# EV-EcoRouting — Kalan İşler ve Sıralı Yol Haritası
**Durum:** 15 Aralık 2026 · Son teyit edilen çalışma: A–P0.5 deneyleri, Streamlit v0.3 pilotu, dört başlangıç ilçesi.  
**Kural:** Ölçülmüş gerçek araç tüketimi bulunmuyor. Bütün enerji sonuçları fiziksel model varsayımları altında hesaplanır.

## Mevcut durumun güvenilir özeti
- **Tamam:** Dört pilot ilçede OSMnx yönlü yol ağı ve yükseklik/eğim altyapısı; Üsküdar/Kadıköy gerçek graf enerji ve A* oracle doğrulaması (400 rota, %100 oracle maliyet uyumu); D5b–D5d ve P0.1–P0.5 veri duyarlılığı/kalite deneyleri; üç rota gösteren Streamlit v0.3; köprü/tünelde profil maskeleme testi.
- **Yalnızca deney çıktısı tamam:** P0.5, Üsküdar/Kadıköy için beşer tohum, toplam 480 parametre senaryosu × 3 model. Birçok senaryoda A, B, C modellerinin hiçbiri ön kayıtlı geçici eşikleri birlikte geçmedi. Nihai ana enerji modeli ve ön-yazılı eşiklerin danışman onayı hâlâ açık.
- **Geçici referans:** Referans araç (1.800 kg, kullanılabilir 50 kWh), Model A (uç-nokta), TOPLAMSAL optimizasyon, Copernicus DEM varyantları. Bu bilimsel kesinlik veya saha kalibrasyonu değildir.

## Sıralı teslim planı
| Öncelik | Kilometre taşı | Alt görevler | Kabul ölçütü / teslim | Bağımlılık |
|---|---|---|---|---|
| 0 | P0.5 sonuç kapısı | Her ilçe için `scripts/p0_5_ozet.py`; 5 tohum manifest/kod hash kontrolü; model A/B/C koşullarının tablosu; ana referans/model belirsizliği kararının kayda alınması | `docs/p0_5_nihai_karar.md`: doğrulanmış ve geçici kararlar ayrılmış | Hazır kullanıcı çıktıları |
| 1 | E1 ana rota deneyleri | Basit ön-pilot; aynı OD örneklemi; 3 DEM varyantı + SRTM; örneklem en az 300 OD; enerji/süre/mesafe; düz dünya; hız, eta, araç ve DEM duyarlılığı | Oracle uyumu, tasarruf Wh/normalize T/D, koşullu yüzde, küme bootstrap, yapısal aralık; negatif ve sıfır sonuçlar da raporda | P0.5 kapısı, seçili profil/DEM politikası |
| 2 | F Pareto + dengeli | Çok amaçlı etiketleme; küçük graf brute force oracle; epsilon-kısıt; diz noktası veya danışmanın kabul ettiği başka kural | Gerçek OD'ler için en hızlı / en ekonomik / dengeli, Pareto doğrulaması | E1 enerji-maliyet tanımı |
| 3 | Araç profilleri altyapısı | Araç sınıfı, sürüm, kullanılabilir batarya, kütle, CdA, Crr, eta, yardımcı güç; referans/Togg/Tesla; kaynak ve belirsiz parametre etiketleri | Sürüm kaynağı belgelendi; profil değişince enerji ağırlıkları yeniden hesaplanıyor; testler | Model birim ve enerji sözleşmesi |
| 4 | SoC-farkında yol arama | SoC state/etiket, %100 doyma, rejenerasyon kaybı, rezerv, başlangıç %20–100, düşük SoC'de uygulanabilir rota; ortalama tüketimi doğru etiketleme | Küçük grafta oracle; her düğüm rezerv kısıtı; şarj yoksa erişilemeyen hedef belirtilir | Araç batarya kapasitesi |
| 5 | Şarj istasyonlu planlama | OSM `amenity=charging_station` + Open Charge Map kontrolü; veri sürümü; soket/güç/erişim; istasyona erişilebilir rota; oradan hedefe rota; basit şarj süresi | Tek durak iki aşamalı çalışıyor; SoC ve rezerv her etapta güvenli; belirsiz işletme bilgileri uyarısı | SoC araması, araç profili |
| 6 | Trafik + dur-kalk | Yol sınıfı/hız tablosu duyarlılığı; düşük/orta/yoğun trafik; kavşak bekleme, dur-kalk kinetik enerji; erişilebilir İBB verisi ve lisans denetimi | 3 senaryo, süre ve enerji etkisi, ölçülmüş/anlık ile varsayımsal veri ayrımı | E1, araç profil |
| 7 | Togg–Tesla deneyleri | Aynı OD ve hava/hız/SoC koşullarında araç sürümlerine göre tüketim, regen, süre farkı; literatür/üretici kıyas | Karşılaştırmalı tablolar; kullanılan kapasite/kütle kaynağı ve belirsizlik | Araç profili, SoC, trafik |
| 8 | Beşiktaş/Kartal kapsamı | Hazır graf/DEM yenileme, özel yol kalite kapıları, eğim, hız/enerji, oracle örnekleri; Beşiktaş büyük köprü sapması | Dört ilçede aynı test hattı; Beşiktaş 65,82m bulgu doğrulaması ve kullanım kararı | Enerji politikası |
| 9 | İstanbul geneli birleşik ağ | Komşu ilçe poligonlarını uygun tamponla indirme/birleştirme, sınır bağlantıları, bir kez sadeleştirme, SCC, DEM mozaik; CSR ağırlık dizileri | İlçeler arası ulaşılabilir rotalar; topoloji ve bellek testleri | Pilotlarda test edilmiş işlem hattı |
| 10 | Büyük graf performansı | Dijkstra, A*, çift yönlü A*; kaynak bazlı tekrarlar, oracle; ısınma, süre, bellek, ziyaret edilen | Kesin doğruluk ve ölçeklenme raporları | İstanbul birleşik ağ |
| 11 | Streamlit v1–v2 | Araç seçimi, dengeli rota, SOC profili, uygun şarj istasyonları, trafik senaryoları, şehirler arası ağ ve model belirsizliği | Her ek özellik gerçek servis + test ile bağlı, dummy veri yok | 2–10 ihtiyaçlara göre artımlı |
| 12 | Tez, gerçek veri kontrolü ve teslim | İlgili literatür; model parametreleri, deney tekrarlanabilirliği, hata/belirsizlik, limitler, kod/README, son sunum | Tekrarlanabilir rapor ve danışman gereklilikleri | Tüm çekirdek kilometre taşları |

## Özellikle izlenecek deney ilkeleri
1. Ana sonuçlar **model tabanlıdır**; sahada ölçülmüş araç tüketimi diye sunma.
2. `TOPLAMSAL` enerjiyi SoC kısıtlı uygulanabilir rota ile karıştırma; %100 dolu bataryada regen kaybı önemlidir.
3. Enerji negatif olabilir; yüzde tasarrufu uygun pozitif payda koşulu olmadan gösterme. Wh ve normalize düz-yol enerji kullan.
4. DEM topluluğunun min–maks aralığı istatistiksel güven aralığı değildir; bootstrap istatistiksel hata ayrı verilmeli.
5. İBB trafik akış haritasının varlığı yol kenarı API erişimi ve lisansı anlamına gelmez. Gerekirse kontrollü senaryoyla başla.
6. Şarj kayıtları varlık/adres verir; gerçek zamanlı doluluk/çalışır durum varsayılmaz. Geçerlilik tarihini sakla.
7. Aynı ağ topolojisini kullanan modeller için grafı çoğaltmak yerine ağırlık dizileriyle ölçeklemeyi sonraya bırak.
8. P0.5 eşikleri danışman onayı bekliyor. Post-hoc ölçütleri keşifsel diye etiketle.

## Pilot görüşmesi sonrasında danışmana sorulacaklar
- Model A/B/C P0.5 kabul eşikleri (medyan %3, P90 %10 hata, P90 %5 pişmanlık) ve 2m düşey tolerans.
- İstanbul geneline enerji doğrulama kapsamı mı yoksa pilot ilçelerde enerji analizi + şehir genelinde performans mı?
- Sahada gerçek araç/barometre/GNSS ölçümü zorunlu mu?
- Model belirsizliği içinde kalan tasarrufları 'ayırt edilemez' etiketiyle raporlama prensibi.
- Togg hangi T10X sürümü; Tesla Model 3 hangi pazar/yıl sürümü; trafik verisi mı senaryo mu?
- Pareto dengeli rota tanımı, ön-yazılı eşikler, teslim kapsamı.

## Bugün başlanacak adım
1. Var olan P0.5 5 tohum özet komutlarını çalıştır; rapor mevcutsa yeniden üretme.
2. `e1_on_pilot.py` ile önceden hesaplanmış enerjili graflarda 12 OD × 3 DEM keşifsel E1 ön-pilot üret. Gerçek E1 ana deney değildir.
3. Oracle eşleşmesi, tasarruf/ek süre dağılımı ve düz-dünya kontrolünü incele.
4. Sonra ana E1 örneklem ve bootstrap tasarımını kesinleştir; tarih, seed, veri hash'leriyle commit yap.

## Kaynak kontrolü bağlantıları
- [İBB UYM Trafik Bilgilendirme](https://uym.ibb.gov.tr/hizmetler/trafik-bilgilendirme)
- [Open Charge Map API](https://www.openchargemap.org/develop/api)
- [Togg T10X resmi katalog (2025 sürümü; yeni sürüm ayrıca doğrulanmalı)](https://trumore-cdn.togg.cloud/EU/TOGG_T10X_0825_CTG_TR.pdf)
- [Tesla Model 3 Türkiye](https://www.tesla.com/tr_TR/model3)
