# P2.1.2 — SoC doyumu çapraz kontrol sonuçları

Tarih: Aralık 2026. Kaynaklar: `reports/p2_1_doyum_uskudar_sigma30_karsi1.json` ve `reports/p2_1_doyum_kadikoy_sigma30_karsi1.json`.

## Üsküdar — Alçak → Yüksek (Model A, σ30, referans 50 kWh, %20 rezerv)

| Yol | %25 SoC: batarya azalması (Wh) | %100 SoC: batarya azalması (Wh) | %100 depolanamayan rejen (Wh) |
|---|---:|---:|---:|
| %25 için bulunan yol (A) | 1272,510 | 1312,707 | 40,197 |
| %100 için bulunan yol (B) | 1296,369 | 1296,369 | 0,000 |

- %25'te A yolu 23,859 Wh daha avantajlı.
- %100'de B yolu 16,338 Wh daha avantajlı.
- A'nın %100'de 40,197 Wh enerjiyi depolayamaması bu sıralama değişimini açıklıyor.
- Her iki yol da her iki başlangıç doluluğunda uygun; kaynak/varış ve senaryo sabit.
- **Dikkat:** `model_net_enerji_wh` ile **bataryadaki fiilî değişim** doygunluk olduğunda aynı değil. Örneğin A için model net 1272,510 Wh, %100'de batarya azalması 1312,707 Wh.

## Kadıköy — Alçak → Yüksek

- %25 ve %100'de yol aynı; 71 düğümlü.
- Batarya azalması her iki düzeyde 776,108 Wh.
- Depolanamayan rejenerasyon sıfır. Kontrol örneğinde doyum kaynaklı rota değişimi yok.

## Yorum / kısıtlar

Bu, **model içi** yeniden simülasyonla doğrulanan bir örnek; üretici araç verisiyle, gerçek batarya yönetim sistemiyle veya saha ölçümüyle doğrulanmış bir genelleme değildir. Model yalnızca yol kenarı sonunda SoC kısıtını uyguluyor; kenar içi rejenerasyon ve fren gücü sınırları henüz modellenmiyor.

P2.1 araştırma aşaması bu çapraz kontrolden sonra kapanabilir. P2.2 ilk adımında yalnızca kütle duyarlılığı ele alınır; Togg/Tesla fizik parametreleri tam kalibre edilmiş kabul edilmez.
