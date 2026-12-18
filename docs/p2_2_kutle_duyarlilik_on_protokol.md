# P2.2 — Araç kütlesi duyarlılığı (ilk aşama)

## Araştırma sorusu

Aynı İstanbul yol ağı, aynı örnek başlangıç/hedef ve **ortak L1 fizik katsayıları** altında sadece araç kütlesi değişirse enerji değerleri ve enerji-optimal yol nasıl değişir?

Bu **Togg–Tesla gerçek tüketim karşılaştırması** değildir. Üreticinin batarya kapasitesi, çekiş verimi, rejeneratif frenleme haritası, CdA, Crr ve farklı yardımcı güç profilleri kalibre edilmemiştir. Fark yalnızca kütle kaynaklıdır. Sürüş ve yol hızları trafik içermeyen L1 varsayımlarıdır. WLTP değerlerini L1 enerji katsayılarına uydurmak için *kullanmadık*.

## Katalog kaynakları ve kayıt zamanı

- Togg T10X V2 RWD Uzun Menzil, 2025 teknik katalog: şoför hariç boş kütle **2126–2162 kg**, 2025 WLTP **523 km**, **19,1 kWh/100km**, **88,5 kWh BRÜT**. Ara değer **2144 kg**, *türetilmiş bir duyarlılık tercihi*, katalogda ayrı değer değil. Kaynak: https://trumore-cdn.togg.cloud/EU/TOGG_T10X_0825_CTG_TR.pdf
- Tesla Model Y Arkadan Çekiş, Tesla Türkiye Aralık 2026 ürün sayfası: boş kütle **1906 kg**, WLTP **534 km**, tüketim **13,1 kWh/100km**. Tesla'nın kullanılabilir batarya kapasitesi bu sayfada yok. Kaynak: https://www.tesla.com/tr_TR/modely
- 1800 kg ve 50 kWh L1 referans araç, proje varsayımıdır.

**Kütle tanımları arasında fark olabilir:** Togg tablosu açıkça sürücü hariç diyor. Tesla'nın 'boş kütle' tanımını bu sürümde eşdeğer kabul etmiyoruz. Ek yük parametresi bir senaryodur.

## Kesin veri / varsayım ayrımı

| Parametre | Togg | Tesla | Hesapta kullanılan |
|---|---|---|---|
| Kütle | 2126–2162 kg katalog | 1906 kg ürün sayfası | Togg 2144, Tesla 1906 (isteğe göre ek yük) |
| Batarya brüt | 88,5 kWh | yayımlanmadı | Enerji grafı hesabında kullanılmaz |
| Batarya kullanılabilir | doğrulanmadı | doğrulanmadı | AracParametreleri'nde 50 kWh **L1 yer tutucusu**, SoC için **yasak** |
| CdA | doğrulanmadı | doğrulanmadı | L1 **0,64 m² varsayımı** |
| Crr | doğrulanmadı | doğrulanmadı | L1 **0,010 varsayımı** |
| Tahrik verimi | doğrulanmadı | doğrulanmadı | L1 **%90 varsayımı** |
| Rejen verimi | doğrulanmadı | doğrulanmadı | L1 **%65 varsayımı** |
| Yardımcı güç | doğrulanmadı | doğrulanmadı | L1 **500 W varsayımı** |

Yeni modelde mevcut enerji grafının kenarları kaynak yükseklik ve OSM hız parametreleriyle yeniden hesaplanır. Sabit referans ekonomik rotası üzerinde üç kütle karşılaştırılır, sonra her kütle için optimum ekonomik rota yeniden bulunur. **Kütle değişimi dışında tüm fizik/hız varsayımları sabittir.** Önceki graf/Streamlit kodları değişmez.

## Kabul ölçütleri

1. Togg/Tesla'da kullanılabilir kapasite bilinmediğinde SoC hesabı **engellenmeli**.
2. Aynı kaynak/hedef, aynı topoğrafya ve aynı hız kullanılır; eski graf mutasyona uğramaz.
3. Yeniden optimize edilmiş ekonomik rota aynı kütle senaryosunda referans rotadan daha yüksek enerji tüketemez (sayısal tolerans dahilinde).
4. Üç aracın sonuçları 'üreticiye kalibre edilmiş tüketim' gibi yorumlanamaz.
5. Sonraki aşama: fizik katsayıları için literatür/saha aralıkları, kütle aralığı duyarlılığı, ardından kullanılabilir kapasite açıkça doğrulanır ya da senaryo olarak girilir. Rejenerasyonun SoC'ye bağımlı etkin verimi ayrıca araştırılır.

## Çalıştırma

```powershell
python -m pytest -q tests\test_p2_2_kutle.py
python -u scripts\p2_2_kutle_senaryosu.py --ad uskudar --sigma 30 --ornek "Doğu → Batı" --etiket ilk
python -u scripts\p2_2_kutle_senaryosu.py --ad kadikoy --sigma 30 --ornek "Doğu → Batı" --etiket ilk
```

Oluşan JSON dosyaları: `reports/p2_2_uskudar_sigma30_ilk.json` ve `reports/p2_2_kadikoy_sigma30_ilk.json`.
