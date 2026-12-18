# P2.2.2 — L1 fizik katsayıları duyarlılık deneyi (ön protokol)

## Araştırma sorusu

Aynı kütle ve aynı başlangıç–hedef için, **Crr, CdA, etkin tahrik verimi, etkin rejenerasyon verimi, yardımcı güç** değiştirildiğinde model enerjisi ve ekonomik yol ne ölçüde değişiyor? Özellikle yolun değişmesi ile değiştirilmiş katsayı altında sabit yolun maliyeti arasındaki fark ayrılmalıdır.

## Tasarım

Her araç **kütle profili** için kendi `l1_baz` ekonomik yolu hesaplanır. Ardından 10 varyantta **yalnız bir parametre** değiştirilir ve (a) sabit baz yol yeni katsayıyla değerlendirilir, (b) yeniden optimum hesaplanır, (c) iki sonuç arasındaki fark sınıflandırılır. Geçici yakın-eşdeğer eşiği `max(0,5 Wh, abs(sabit_enerji_wh)×0,001)`; bu yalnız ANALİZ EŞİĞİDİR. Kütle senaryoları: referans 1800 kg, Tesla etiketi 1906 kg, Togg orta etiketi 2144 kg. Diğer bütün katsayılar her profilde aynı L1 varsayımlarından başlar.

| Parametre | L1 baz | Alt | Üst | Dayanak |
|---|---:|---:|---:|---|
| `Crr` | 0,010 | 0,008 | 0,013 | EPA PERE, yol otomobili lastiklerinin örnek aralığı |
| `CdA` m² | 0,64 | 0,52 | 0,76 | Keşifsel senaryo, üretici verisi değildir |
| Etkin tahrik verimi | 0,90 | 0,85 | 0,95 | Keşifsel senaryo, üretici verisi değildir |
| Etkin rejenerasyon verimi | 0,65 | 0,50 | 0,80 | Keşifsel senaryo, üretici verisi değildir |
| Yardımcı güç W | 500 | 300 | 900 | Keşifsel senaryo, klima/ısıtma simülasyonu değildir |

**Literatür bağlamı:** EPA PERE modellemesi yuvarlanma katsayısının çoğu karayolu binek lastiği için yaklaşık 0,008–0,013 arasında bulunabildiğini belirtir: https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P1001D6I.TXT . EV enerji tüketiminde hava direnci, lastik direnci ve geri kazanımın rolleri için ABD FuelEconomy.gov: https://www.fueleconomy.gov/feg/atv-ev.shtml . Araç kuvvetlerinin matematiksel temeli için TU Delft: https://ocw.tudelft.nl/course-readings/1-2-2-lecture-notes-sizing-of-the-ev-power-train/ . Bu referanslar **buradaki her sayıyı üreticiye özgü olarak doğrulamaz**.

### Kabul/kalite kapıları

1. Her ilçe × 6 OD × 3 kütle profili × 11 varyant = 198 kayıt. Aynı O-D listesi ve σ30 DEM.
2. Yeniden optimum hiçbir durumda **aynı katsayı altındaki** sabit başlangıç yolundan daha yüksek enerji kullanmamalı (sayısal tolerans 1e-6 Wh).
3. `l1_baz` yol değişimi ve kazancı sıfır olmalı; kaynak graf değişmemeli.
4. Yalnızca bir parametre değiştiği otomatik testle denetlenmeli.
5. Rota değişimi, yakın-eşdeğer ve eşik-üstü farklar ayrı sınıflandırılmalı.
6. CSV SHA256 özeti JSON'a yazılmalı. Aynı etiketli raporların üzerine yazılmamalı.
7. Sonuçlar gerçek Togg/Tesla tüketimi, % SoC, şarj gereksinimi veya *güven aralığı* olarak sunulmamalı.

## Sınırlar

Tek-parametreli yaklaşım (**OAT**) katsayı etkileşimlerini veya aralarındaki gerçek korelasyonu yakalamaz. Bazı parametre uçları belirsizlik sınırı değil, tasarlanmış deney aralığıdır. Düz yol/dinamik trafik ve gerçek üretici parametresi validasyonu yoktur. Kullanılabilir batarya kapasitesi, Togg/Tesla için henüz doğrulanmadığından SoC ve şarj hesaplanmayacaktır. Bu çalışma öncelikle **model duyarlılık haritası** sağlar.
