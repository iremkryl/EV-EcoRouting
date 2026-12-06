# Danışmana pilot gösterimden SONRA sorulacaklar

Şimdilik **hiçbir onay beklenmeden** demo ve doğrulama devam eder. Aşağıdaki kararlar kodda sabitlenmez veya koşullu ayar olarak tutulur.

1. **P0.5 ön kayıt eşikleri:** medyan |ΔE/D| ≤ %3, P90 |ΔE/D| ≤ %10, P90 pişmanlık ≤ %5; ε=2 m filtre. Uygun mu? (Şimdilik *keşifsel öneri*.)
2. **İstanbul ölçeği:** doğrulanmış pilot ilçelerde enerji analizi + bütün şehirde algoritma performansı mı, yoksa şehir genelinde enerji iddiası mı?
3. **Saha ölçümü:** ölçülmüş tüketim veya yol yüksekliğiyle küçük bir doğrulama gerekli mi, yoksa model-sınırlılıkları açık yazılmış simülasyon yeterli mi?
4. **Ayırt edilebilirlik tabanı:** DEM belirsizliğinin altında kalan tasarrufları `ayırt edilemez` diye işaretlemek kabul ediliyor mu?
5. **Araç profili:** Togg T10X hangi donanım/batarya versiyonuyla vaka çalışması? Tesla/diğer araç doğrulama beklentisi?
6. **Trafik:** senaryo tabanlı hız/süre mi, mevcut İBB verisi entegrasyonu mu? Veri/lisans kısıtları?
7. **Dengeli rota:** Pareto diz noktası ve farklı süre-enerji öncelikleri hangi sunum biçiminde gösterilmeli?
8. **Takvim/kapsam:** hocanın beklediği tüm İstanbul ve kullanıcı arayüzü kapsamı, öncelik ve son teslim tarihi.

## Şimdilik alınan teknik/geçici tercihler (onay değildir)

- Pilot v0 tek ilçe Üsküdar; uç-nokta enerji modeliyle `ham`, `σ30`, `σ45` ayrı varyantlar. Gerçek tüketim iddiası yok.
- v0: en hızlı, en kısa, en ekonomik; yapısal aralık ayrı. Pareto, SoC-farkında arama ve şarj planlama `geliştiriliyor`.
- M1/P0.5 araştırması paralel; M1 bitmeden profil modelini ana model ilan etmiyoruz.
- İlk demo internete ihtiyaç duymayan çıktı yedeğiyle korunmalı; Folium harita altlığı internet gerektirebilir.
- Önceden belirlenen asgari teknik kararlar danışman onayı beklenmeden kod olarak test edilebilir, fakat nihai bilimsel kabul gibi sunulmaz.
