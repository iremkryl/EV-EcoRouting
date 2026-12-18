# P2.2.1 — Kütle ve ek yük duyarlılığı / iki ilçe sonuç incelemesi

**Veri:** `p2_2_1_iki_ilce_sonuclar.zip`; her ilçe 6 yönlü O-D × 8 kütle senaryosu, σ30.
**Dosya kontrolü:** İki CSV toplam 96/96 eşsiz (O-D,senaryo) kaydı; her CSV SHA256 özeti ilgili JSON ile eşleşti.

## Karar tablosu

| Metrik | Üsküdar | Kadıköy |
|---|---:|---:|
| Toplam karşılaştırma | 48 | 48 |
| Aynı yol | 48 | 38 |
| Değişen fakat yakın eşdeğer | 0 | 9 |
| Keşifsel eşik üstünde değişen | 0 | 1 |
| Referans 1800 kg medyan enerji | 759,76 Wh | 552,78 Wh |
| Togg orta kütle 2144 kg medyan enerji | 869,91 Wh | 629,98 Wh |
| Togg orta +75 kg medyan enerji | 893,92 Wh | 646,81 Wh |

- **Üsküdar:** 48 durumun tamamında ekonomik yol geometrisi değişmedi; enerji ve kütle monoton arttı.
- **Kadıköy:** 10 yol değişiminin dokuzu keşifsel yakın eşdeğer sınıfında. En yüksek yeniden optimizasyon farkı, `Doğu → Batı` + `togg_orta_yuk75` (2219 kg) koşulunda **0,989780 Wh**: sabit yol 398,211383 Wh, yeniden optimum 397,221603 Wh; göreli fark ~%0,249. `ANLAMLI_MODEL_FARKI` ifadesi yalnızca önceden konan keşifsel eşik (>max[0,5 Wh, %0,1]) açısından kullanılır; gerçek dünya hassasiyet/doğruluk kanıtı DEĞİLDİR.
- `Togg` ve `Tesla` etiketleri, **yalnız katalog kütlesini** temsil eder. Diğer fizik katsayılarının tamamı aynı L1 varsayımlarıdır. Bu bir Togg/Tesla gerçek tüketim kıyaslaması değildir.

## Sınırlamalar

Altı seçilmiş güzergâh istatistiksel olarak İstanbul yolculuklarının temsili değildir. Katalog boş kütle tanımları üreticiler arasında farklı olabilir. DEM, yol hızı, sıcaklık, aerodinamik, lastik ve rejenerasyon belirsizlikleri kütle deneyinde değiştirilmiyor. Bu nedenle 0,99 Wh'lik fark fiziki ölçüm doğruluğu gibi yorumlanamaz.

**Sonraki adım:** P2.2.2, bir defada yalnızca bir L1 fizik katsayısını değiştirerek duyarlılığı araştırma. Ardından etkileşimleri içeren çoklu parametre deneyi ve ancak o zaman kalibrasyon kararı.
