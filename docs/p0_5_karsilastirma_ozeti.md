# P0.5 — Üsküdar ve Kadıköy, 5 tohumlu sonuçların değerlendirmesi

Kaynak: Her ilçe için tohum 0,1,2,3,4; 48 senaryo/tohum; 3 model/senaryo. Toplam **480 senaryo**, **1.440 model değerlendirmesi**. İki ilçede de manifest durumu `TAMAMLANDI`, CSV SHA256 değerleri doğrulandı.

| Geçici kural sonucu | Üsküdar | Kadıköy | Toplam |
|---|---:|---:|---:|
| A — Uç-nokta | 40 | 54 | 94 |
| B — İşaretli profil | 12 | 11 | 23 |
| C — 2 m toleranslı profil | 13 | 7 | 20 |
| Hiçbiri eşikleri sağlamadı | 175 | 168 | 343 |
| **Toplam** | **240** | **240** | **480** |

Geçici, danışman onayı bekleyen eşikler: medyan mutlak normalize enerji hatası ≤ %3, P90 mutlak normalize enerji hatası ≤ %10, P90 normalize rota pişmanlığı ≤ %5. Kural: eşikleri sağlayanlar arasından A, sonra C, sonra B seçilir.

**Bulgular:** 480 senaryonun 343'ünde (%71,5) hiçbir model üç eşiği birlikte sağlayamadı. Arazi pürüzlülüğü 1,5 m olduğunda 240 koşulun 234'ü (%97,5) eşiği sağlayamadı. Raporlar sentetik arazideki karşılaştırmalardır; gerçek tüketim doğrulaması değildir. Birden fazla senaryo aynı ağ ve tohum ailelerini paylaştığından bağımsız saha ölçümü gibi yorumlanmamalıdır.

**Pilot için geçici tercih:** Uç-nokta Model A. Bu model yalnızca demo için geçici referanstır; tüm koşullarda daha doğru olduğu iddia edilmez. Ana tezin sonraki enerji tasarrufu analizlerinde profil modeli ve yükseklik seçenekleri ayrıca duyarlılık olarak raporlanmalıdır. Nihai eşikler ve yöntem seçimi danışman görüşmesinde onaylanacaktır.

**Hatırlatma:** P0.4'te filtrelenmemiş profil enerjisi önemli ölçüde farklıydı. P0.5, bu farkın her koşulda doğruluğu artırmadığını gösterdi. Köprü/tünel için profil dışlama politikası korunur.
