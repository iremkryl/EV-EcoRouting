# P2.2.1 — Kütle aralığı, örnek yük ve rota-kararlılık deneyi

## Araştırma sorusu

P2.2'nin ilk iki gerçek-graf örneğinde, yalnızca kütle değiştirilerek hesaplanan enerji farklarının ve seçilen optimum yolların ne kadarı Togg katalog kütlesi aralığına ve **örnek 75 kg ek yüke** duyarlı?

**Bu gerçek Togg/Tesla tüketim karşılaştırması değildir.** Her senaryoda aynı L1 Crr=0.010, CdA=0.64 m², tahrik verimi %90, rejenerasyon verimi %65 ve yardımcı güç 500 W kullanılır. Hızlar serbest-akış yol sınıfı varsayımlarıdır. Katalog kütle tanımları birbirinden farklı olabilir. Brüt/kullanılabilir batarya verisi bu deneyde kullanılmaz. Togg ve Tesla SoC hesabı yapılmaz.

## Önceden belirlenen sekiz kütle senaryosu

| Senaryo | Kütle (kg) | Statü |
|---|---:|---|
| referans | 1800 | L1 deneysel referans |
| referans_yuk75 | 1875 | 75 kg ek yük: deney varsayımı |
| tesla | 1906 | Katalogda belirtilen boş kütle |
| tesla_yuk75 | 1981 | 75 kg ek yük: deney varsayımı |
| togg_alt | 2126 | Togg katalog aralığı alt ucu |
| togg_orta | 2144 | Togg katalog aralığı orta noktası (türetilmiş) |
| togg_ust | 2162 | Togg katalog aralığı üst ucu |
| togg_orta_yuk75 | 2219 | 75 kg ek yük: deney varsayımı |

75 kg bir sürücünün gerçek kütlesi ya da üretici karşılaştırma standardı olarak kullanılmaz. Yalnızca sabit bir yük duyarlılığı senaryosudur. Yükün yardımcı güç, direnç vb. başka etkileri yok sayılır.

## Rota-değişim analizi

Her O-D için bir kez L1 referans ekonomik yolu bulunur. Her kütlede kenar enerjileri yeniden hesaplanır. Aynı referans yolun o senaryodaki enerjisi ile o senaryonun yeniden optimize edilmiş ekonomik yolunun enerjisi karşılaştırılır. Farklı rota bulunduğunda:

- **AYNI_YOL:** Düğüm dizisi aynıdır.
- **YAKIN_ESDEGER:** Yol farklı ama enerji kazanımı ≤ max(0,5 Wh, sabit yol enerjisinin mutlak değerinin %0,1'i).
- **ANLAMLI_MODEL_FARKI:** Bu keşifsel eşiği aşan bir model kazanımı vardır. *İstatistiksel ya da gerçek dünya anlamlılığı iddiası değildir.*

Eşik **önceden belirlenmiş inceleme filtresidir**, ölçüm hassasiyeti değildir. En yakın model eşitliğinde farklı yol seçilmesi büyük bir kazanım sayılmaz. Aynı yönlü O-D ve aynı σ30 verisi kullanılır. Altı örnek güzergâh farklı arazi/yön örnekleri sağlar fakat kent popülasyonunu temsil etmez.

## Çalıştırma

Önce kısa kontrol:

```powershell
python -m pytest -q tests\test_p2_2_kutle_kararlilik.py tests\test_p2_2_kutle.py
python -u scripts\p2_2_kutle_kararlilik.py --ad uskudar --sigma 30 --n-od 2 --etiket duman1
python -u scripts\p2_2_kutle_kararlilik.py --ad kadikoy --sigma 30 --n-od 2 --etiket duman1
```

İki kısa kontrol sorunsuzsa 6 O-D ile:

```powershell
python -u scripts\p2_2_kutle_kararlilik.py --ad uskudar --sigma 30 --n-od 6 --etiket ilk6
python -u scripts\p2_2_kutle_kararlilik.py --ad kadikoy --sigma 30 --n-od 6 --etiket ilk6
```

Her ilçe için 6 × 8 = 48 satırlık CSV ve özet JSON üretilecek. Dosya adlarında `p2_2_1_` öneki kullanılır. Aynı etiketli raporun üzerine yazılmaz. Elde edilen tabloyu sonra daha büyük/katmanlı OD örneklemine genişletebiliriz. Kaynak kataloglar için `docs/p2_2_kutle_duyarlilik_on_protokol.md` dosyasına bakın.

## Sonraki araştırma

Kütle duyarlılığı sonuçlarını analiz ettikten sonra CdA, Crr ve verim katsayıları için **kaynaklı aralıklar** araştırılacak. Bunlar araç üreticisinin kesin teknik değerleri olarak sunulmayacak. Gerçek araç tüketimi için bağımsız tüketim verisi/saha ölçümü, sıcaklık, hız profili, lastik ve yardımcı yük koşulları gerekecektir.
