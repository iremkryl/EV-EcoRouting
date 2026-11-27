# D5 Karar Kuralları (GEÇİCİ - danışman onayına kadar)
Tarih: 2026-11-25. Sonradan değişiklik yapılırsa ayrı commit ve gerekçesiyle kaydedilir.

## Optimizasyon türleri
- TOPLAMSAL: kenar batarya enerjilerinin toplamı; doyma ve rezerv yok. D5a, D5b ve E ana deneyleri
  bununla yapılır. Doyma yalnızca rejenerasyonu attığından, toplamsal enerji aynı yol için gerçek
  net tüketimin ALT SINIRIDIR (rezerv bağlayıcı değilken). Sonuçlar bu şekilde etiketlenir.
- SOC_FARKINDA: soc_kisitli_yol.py. Ayrı deney olarak etiketlenir, TOPLAMSAL ile karıştırılmaz.

## Ölçüt tanımları (rota_olcutleri.py belge dizisi geçerlidir)
- E* gerçek arazide en düşük enerjili yolun enerjisi; E^ seçilen yolun gerçek enerjisi.
- Mutlak pişmanlık R = E^ - E* (J ve Wh).
- D = optimal yolun düz eşdeğer enerjisi (tüm dh=0), her zaman > 0.
- Normalize pişmanlık = R / D (BİRİNCİL). Bağıl pişmanlık = R / E* yalnızca E* >= 0.25 D ise;
  dışlanan OD payı raporlanır.
- Tasarruf: mutlak ve T/D_hizli; yüzde yalnızca E_hizli >= 0.25 D_hizli ise.

## Geçici eşikler (danışman onayı bekliyor)
- Normalize pişmanlık: medyan <= %1 ve P90 <= %5, D5d ile kalibre edilen gürültü düzeyinde.
- Seçim: eşikleri sağlayan EN KÜÇÜK sigma. Hiçbiri sağlamazsa nokta tahmin yok, aralık raporlanır.
- Aday yöntemler: ham ve DEM yumuşatma (sigma 20, 30, 45, 60, 80 m). Graf yumuşatması ana aday
  DEĞİLDİR (kodu ve sonuçları karşılaştırma için saklanır).
- Gürültü: sigma_n 1, 3, 6 m; korelasyon 15, 30, 90 m; en az 5 tohum.
- Gerçek DEM için henüz hiçbir sigma seçilmedi.

## Önceden yazılmış hipotezler
- H5: ham yüksekliklerle seçilen rotalar gerçek en iyiden daha seyrek düğümlü; pişmanlık > 0.
- H6: tasarruf hatası sigma'ya göre U şeklinde (yalnızca rampa içeren arazide).
- H7: sigma 80 m'de 60-100 m dalga boylu rampa genliği %50'nin altına düşer.

## Paralel kenar kuralı
- Atılan km payı < %1 VE tutulan yavaş payı < %5 ise cokluyu_tekle kalır; aksi halde paralel
  kenarlar ara düğümle bölünerek korunur (düğüm yükseklik yapısı bozulmadan).

## D5d notları
- Copernicus EGM2008, SRTM EGM96 (kullanıcı bildirimi, doğrulanmadı): yükseklik karşılaştırması
  ofset çıkarılmış ve çıkarılmamış ayrı raporlanır; eğim karşılaştırmaları ofsetten etkilenmez.
- İki DEM tam bağımsız değildir (Copernicus boşluk doldurmada başka verileri kullanır; farklı
  tarih ve bant). Fark gerçek hata değil, tutarsızlık vekilidir. Doldurulmuş piksel maskesi
  erişilebilirse o pikseller dışlanır.

## Varsayılanlar
- Genel referans araç; köprü interpolasyonu KAPALI; hız tablosu varsayımdır (hiz_tablosu.py).
