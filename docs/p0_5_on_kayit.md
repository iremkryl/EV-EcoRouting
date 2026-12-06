# EV-EcoRouting P0.5 / M1 — ön kayıt (deneyden ÖNCE commit)

**Durum:** keşifsel, danışman onayı bekleyen eşikler. P0.4 verisi görüldükten sonra oluşturulmuştur; yeni sonuçları görmeden commit edilmeli. Kod/ölçütler geriye dönük P0.4 karar kuralını değiştirmez.

## Deney sorusu

Uç-nokta enerji modeli (A), ham profil (B), epsilon=2 m histerezis filtreli profil (C), **bilinen sentetik arazide** hangisiyle daha az enerji maliyeti hatası ve rota pişmanlığı üretir? DEM gürültüsü ve gerçek kısa yokuş bir arada bulunur.

## Referans (gerçek değil, bilinen sentetik)

- Gerçek arazi: önceki `sentetik_gercek_dem` (yaklaşık 10 m raster).
- Doğru enerji: 10 m adımlı geometri örneklemesiyle alt parça L1 enerjisi; köprü/tünelde, yol yüzeyi bilinmediği için uç-nokta kullanılır.
- Öngörü: 30 m gözlem rasterı + kontrollü gürültü, sigma {0,30,45} yumuşatma.
- Modeller: A=uç-nokta; B=20/30 m işaretli profil; C=B öncesi epsilon=2 m play/deadband filtreli profil; uç yükseklikleri graf düğümlerine sabit.
- Tünel/köprü: B/C için profil kapalı, A kullanılır (M2). Bu bir doğruluk doğrulaması değildir, ihtiyatlı maskelemedir.
- Parametreler: pürüz {0,1.5} m, gürültü {1,3} m, korelasyon Gauss çekirdeği {65,90} m, sigma {0,30,45} m, adım {20,30} m, tohum {0,1,2,3,4}. Her ilçe için 48 senaryo/tohum.
- Sadece toplamsal enerji; SoC, trafik, gerçek ölçüm yok. Gözlem hızı varsayımsal.

## Ölçütler

Her modelin *kendi* seçtiği rota, sentetik bilinen doğru profil üzerinden değerlendirilir. Düz eşdeğer enerji D, sentetik doğru grafın hızlı rotasında hesaplanır ve tüm modellere aynıdır.

- İmzalı tahmin hatası: `(E_model(seçtiği rota) - E_truth(seçtiği rota)) / D`.
- Mutlak hata: aynı ifadenin mutlak değeri. Medyan ve P90.
- Pişmanlık: `(E_truth(seçtiği rota) - E_truth(optimum rota)) / D`, P90.

ÖN KAYIT (danışman onayına açık): Her senaryo hücresinde sırayla **A → C → B** değerlendirilir; medyan mutlak hata ≤ %3 **ve** P90 mutlak hata ≤ %10 **ve** P90 pişmanlık ≤ %5 ise ilk geçen aday seçilir. Hiçbiri geçmezse `ARALIK_RAPORLA`. Ortak tek model seçimi ayrıca çoklu senaryo ve ilçe sonuçlarına bakılarak belirlenecek; başarı sağlanamayan hücreler gizlenmeyecek.

## Sınırlamalar

- Sentetik doğru profil fizikte doğrulanmış batarya enerjisi değildir. Bu test yalnızca arazi ölçüm/filtreleme yapısının etkisini sınar.
- Gaussian kernel metre parametresi, semivariogram range95 ile aynı değildir.
- epsilon=2 m fiziksel olarak kalibre edilmemiş **senaryo** değeridir. Nihai karar danışmana sorulacaktır.
- OSM uzun yol geometrilerinde yükseklik rasterı gerçek yol yüzeyini yansıtmayabilir. Tünel/köprü maskeleme zorunlu.
- Yüzde tasarruf iddiası yoktur.
- Var olan P0.4 kurallarını sessizce değiştirme: yeni kural post-hoc/kesifsel ayrı commit ile eklendi.
