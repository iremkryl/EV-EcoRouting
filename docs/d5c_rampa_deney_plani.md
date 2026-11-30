# D5c — Rampa / tepe-vadi koruma deneyi

## Araştırma sorusu
D5b'de sentetik arazi düzgün olduğundan yüksek sigma avantajlı göründü. Şimdi, bilinen kısa topografik dalgalanmaların DEM rasterı üzerinde yumuşatmayla ne ölçüde kaybolduğunu ölçüyoruz.

## Sabit plan
- Dalga boyları: 60, 100, 200, 400 metre.
- Sentetik tepe eğimi: %20. Genlik = 0,20 × dalga boyu / (2π).
- Yön: doğu-batı, kuzey-güney; 4 faz (0, π/2, π, 3π/2).
- DEM ızgara: 1 yay-saniye, 160×160 piksel, İstanbul enlemi ~41°.
- Sigma: 0, 20, 30, 45, 60, 80 metre.
- Yükseklik verisi hatasızdır; bina, bitki örtüsü ve DEM gürültüsü eklenmez. Böylece sadece düzleştirme ve örnekleme kayıplarına bakılır.
- Birincil ölçüt: analitik sinüsün genliğinin piksel rasterında korunma oranı.
- İkincil ölçüt: 10 m aralıklı çift doğrusal örneklemede korunma oranı (gerçek graf düğümlerinin düzensiz örneklemesi değildir).
- H7 (önceden yazıldı): σ80, 60–100 m dalga boylarının genliğini %50'nin altına indirecek.
- Teorik sonsuz-düzlem frekans cevabı: exp(−2π²σ²/λ²); düşük dalga boyunda çözünürlük/örnekleme nedeniyle fark beklenebilir.

## Yorumsal sınırlar
Sinüs tekrarlanan iniş/çıkış çevrimini modeller. İzole ve doğrusal rampa, viyadük veya gerçek yol profili değildir. D5c doğrudan rota pişmanlığı ölçmez; H6'nın U-şekilli rota pişmanlığı iddiası henüz sınanmış olmaz. 60 m dalga boyu 1 yay-saniye DSM için çözünürlük sınırındadır, bu yüzden sonuçlar faz/yön bağımlılığıyla birlikte yorumlanmalıdır. D5d gerçek veri kalibrasyonu yapılana kadar hiçbir σ kesinleştirilmez.
