# P0.2 — DEM fark alanının uzamsal uyuşmazlık analizi

**Kayıt tarihi:** 2026-11-30. Yeni sonuçlar görülmeden yazılan yöntem. Bu belge veya eşikler sonradan değiştirilirse ayrı commit ve gerekçeyle kayıt tutulmalı.

## Amaç

Aynı yol düğümlerindeki **Copernicus GLO-30 − SRTMGL1** farkının hangi uzaklıklarda benzer olduğunu belirlemek. Bu fark bir **gerçek yükseklik hatası** değildir: datum, çözünürlük, ölçüm tarihi ve ürün bağımlılığı belirsizdir.

## Yöntem

- Ham RMSE, **ortalama ofset çıkarılmış RMSE**, **medyan ofset çıkarılmış RMSE** ayrı ayrı kaydedilir. Bunlardan hiçbiri EGM96↔EGM2008 dönüşümü değildir.
- Deneysel semivariogram: `γ(h) = 1/2 * E[(Δz(x) − Δz(x+h))²]` ve `Δz = h_Cop − h_SRTM`.
- OSM düğümlerinden sabit `0,1,2` tohumlarıyla azami 1.600 düğüm örneklenir; aynı düğüm iki kez sayılmaz. 15–400 m bantlar kullanılır. Her bantta 25 çift altında semivaryans raporlanmaz.
- Üstel model: `γ(h)=nugget+partial_sill·(1−exp(−h/a))`; pratik erişim `range95≈3a`. En çok 400 m ölçüldüğü için bunun dışına taşan erişimler **belirsiz** diye işaretlenir.
- Her analiz JSON, semivariogram CSV ve giriş dosyaları SHA256 hash içeren manifest yazar. Pürüzlülük, yol düğümü dağılımı ve farklı DEM örnekleme geometrileri sonucu etkiler.

## Öncelikli yorum kuralı

- Ölçülen `std(Δz)` DEM başına hata `σ` değildir. `√2` ile bölünüp kalibrasyon diye sunulmaz.
- Semivariogramın uzun mesafede plato göstermemesi halinde kesin korelasyon ölçeği **seçilmez**.
- Önceden kaydedilmiş D5b duyarlılık senaryoları **1/3/6 m** ve **15/30/90 m** korunur. Sonuçlar bunlarla karşılaştırılır, gerçek gürültünün bu aralıkta kaldığı iddia edilmez.
- P0.3'te kısa gerçek rampaların bulunması ve birden fazla hata modeliyle tekrar test esastır.

## P0.2 kabul

1. Üsküdar ve Kadıköy için iki DEM'de en az %95 ortak düğüm.
2. Ortalama ofset çıkarılmış RMSE raporlu.
3. Deneysel semivariogramın bant tabloları ve en az 3 tekrarı raporlu; fit belirsizse bu da raporlu.
4. Senaryo aralıkları varsayım ile bulgudan açıkça ayrılmış.
