# P2.2.3 + DEM dayanıklılığı + Streamlit v0.4.3 — toplu geliştirme

## Kapsam (tek paket)

1. Üç ana fizik katsayısı için 2³ tam faktöriyel: Crr = 0,008 / 0,013; tahrik verimi = 0,85 / 0,95; rejenerasyon verimi = 0,50 / 0,80. Temel L1 ve beş katsayıyı birlikte değiştiren 2 uç senaryo ile toplam 11 deneysel fizik ayarı.
2. Üç kütle profili: L1 referans (1.800 kg), Tesla Model Y için katalog kütlesi (1.906 kg), Togg T10X için katalog aralığının orta noktası (2.144 kg). CdA/Crr/verim gibi diğer katsayılar markaya özgü değildir.
3. Her ilçede aynı altı örnek O-D, üç DEM (σ0, σ30, σ45). **İlçe başına 594**, iki ilçede **1.188** ortak fizik sonucu. Her senaryoda baz ekonomik yol ile tekrar optimize edilmiş yol karşılaştırılır.
4. *Üç DEM dayanıklılığı:* Her DEM'nin ekonomik yolunu diğer iki DEM üzerinde de hesapla; adaylar arasında en düşük en-kötü enerji pişmanlığını sağlayanı raporla. İlçe başına 18, iki ilçede 36 kayıt. Bu gerçek arazide en güvenilir DEM demek değildir.
5. *Faktöriyel etkileşimler:* Her O-D / kütle / DEM için sabit baz yol üzerinde Crr×tahrik, Crr×rejenerasyon, tahrik×rejenerasyon ve üçlü etkileşim için farkların farkları. İlçe başına 216, iki ilçede 432 kayıt. Optimum yol değişim etkisiyle karıştırılmaz.
6. *Streamlit v0.4.3:* Hazır güzergâh varsa gidiş–dönüş düğmesi ters etiketli seçeneği de seçer; serbest koordinat modu veya karşılık bulunamaması halinde önceki tersleme korunur. Eski sonuç etiketlerinin geçersiz kılınması korunur.
7. Tek komutla iki ilçe, iki ayrı SHA256'lı CSV grubu, JSON, birleşik rapor ve kullanıcıya gönderilecek ZIP üretimi.

## Doğrulama ve kabul

- Sentetik testlerde 2³ kombinasyon sayısı ve fizik parametreleri doğrulanmalı.
- Her profil için baz yeni-optimum aynı başlangıç yoluyla uyumlu olmalı.
- Yeni optimum aynı koşuldaki sabit baz yoldan kötü olmamalı.
- Tüm DEM'lerde yönlü graf topolojisi aynı olmalı; aksi halde çapraz hesaplama yapılmamalı.
- Faktöriyel etkileşimler sabit yolun Wh maliyetinde hesaplanmalı; katsayıların üreticiye ait olduğu iddia edilmemeli.
- Tek ZIP'teki CSV özetleri kaydedilen SHA256'larla eşleşmeli.
- Gidiş–dönüş işlemi hazır menüyü senkronize etmeli; açık koordinat girişi de çalışmalı.

## Kritik sınırlamalar

- Üç araç kütlesi **tam araç kalibrasyonu değildir**. Fiziksel enerji katsayıları paylaşılan L1 referansından türetilir.
- `50 kWh` alanı Togg/Tesla için yer tutucudur; bu senaryolarla SoC hesabı **yapılmamalıdır**.
- Şarj istasyonu, trafik, dönüş beklemeleri, saha tüketim ölçümü ve kullanılabilir batarya kapasitesi bu pakette modellenmemektedir.
- Model A uç-nokta ve toplamsal enerji sınırları devam eder.
- Üç DEM birbirinden farklı belirsiz alternatiflerdir; gerçek kot ölçümüyle karşılaştırılmadıkça DEM doğruluğu kararı verilemez.
- Altı seçilmiş OD İstanbul yolculuklarının istatistiksel temsili değildir.

## Sonraki büyük paket için öneri

Üretici verisiyle doğrulanan alanların ayrı sürümlerde saklanması, SoC/şarj altyapısının ortak geliştirilmesi, istasyon veri lisans ve kalite kontrolü, trafik için erişilebilir veri kaynaklarının doğrulanması. Bu işlere geçişte varsayım/ölçüm ayrımı ve testler korunmalıdır.
