# P0.3 — Çok ölçekli sentetik ikiz (D5e)

**Aşama:** P0.3; D5b, D5c ve P0.2 sonrasında. **Optimizasyon:** TOPLAMSAL; doyma ve rezerv optimizasyonu yok. **Bütün yükseklikler sentetiktir.** İstanbul'un gerçek OSM topolojisi ve yol sınıfı hız tablosu kullanılır, gerçek tüketim ölçülmez.

## Araştırma sorusu

D5b'de gerçek arazi kilometre ölçeğinde pürüzsüz, gürültü uzamsal olarak ilişkilidir; bu durumda güçlü Gauss filtresi avantajlı olabilir. D5c'de kısa rampalar var fakat gürültü yok. P0.3'te **çok ölçekli arazi + yerel rampalar + DEM örnekleme kaybı + uzamsal gürültü** aynı deneyde birleştirilir. Olumsuz veya U şekli göstermeyen sonuçlar da aynen saklanır.

## Ön kayıt / yöntem

- **Bilinen arazi:** D4d'nin analitik yavaş dalgalı arazisi + pozitif/negatif Gauss biçimli 80/170/320 m enli lokal rampalar + yaklaşık 60–1000 m bantlarını kapsayan bant-geçiren rastgele alan. Pürüzlülük RMS genliği: **0, 1,5, 3 m**. Bunlar gerçek araziye kalibre edilmiş değerler değil, belgelendirilmiş duyarlılık senaryolarıdır. Yerel rampalar tüm pürüzlülük senaryolarında mevcuttur.
- **Çözünürlük:** bilinen gerçek yükseklik yaklaşık 10 m aralıklı ince rasterda; gözlenen sentetik DEM yaklaşık 30 m rasterda oluşturulur. Gürültü eklenmeden önce de yeniden örnekleme / çözünürlük kaybı olabilir.
- **Gürültü RMS:** 1, 3, 6 m. Bu aralık P0.2'deki yaklaşık 2,8 m **iki DEM arasındaki** merkezlenmiş RMSE'yi kapsar; gerçek DEM hatası olarak **kalibre edilmiş değildir**.
- **Uzamsal gürültü:** Gauss çekirdek parametreleri **15, 65, 90 m**. Orta değer, P0.2'deki semivariogram `a ≈55–67m` bulgusundan esinlenmiştir. **Bire bir eşit değildir:** Gauss süzgeçli rastgele gürültünün korelasyon fonksiyonu ile P0.2'de uydurulan üstel semivariogramın `a` ve `range95` tanımları farklıdır. 15 ve 90 m duyarlılık durumlarıdır. Bağımsız gerçek hata gözlemi yoktur.
- **Bina artefaktı:** D5b ile karşılaştırılabilir olmak üzere gürültülü gözlemde %3 pikselde +5…15 m sapma. Gürültü 0 ise bina artefaktı da sıfırdır.
- **DEM yumuşatma:** sigma **0, 15, 20, 30, 45, 60, 80 m**. Graf Gauss yumuşatma bu deneyin ana yöntemi değildir.
- **Tekrar ve eşleştirme:** Her ilçede 5 tohum (0–4), tohum başına aynı 20 OD, aynı referans hızlı rota ve aynı bilinen arazi, bütün gözlem/sigma varyantlarında sabit. Pürüz senaryosu değişirse gerçek optimum yeniden hesaplanır, OD çiftleri aynı kalır.
- **Tam deney:** bir tohumda 3 pürüz × 3 gürültü × 3 korelasyon × 7 sigma = **189** varyant; ilçede 5 tohum = **945**; iki ilçede **1890** varyant. Rota değerlendirmeleri ilçede **18.900** (tekrarlar dahil). Nüfus veya kullanıcı trafiğini temsil eden örnekleme değildir.
- **Kalite kontrol:** gerçek arazinin P99 mutlak eğimi ve mutlak eğimi %25'i aşan kenarların payı sonuçlarda bulunur. Gerçek arazi parametreleri fiziksel saha verisiyle kalibre edilmemiştir.

## Ölçütler ve eşikler

**Önceden yazılmış birincil ölçüt (D5 / `docs/karar_kurallari.md`):** normalize pişmanlık `R / D_opt` medyan ≤ %1 ve P90 ≤ %5; 5 tohumun deney bazındaki dağılım özetlerinin medyanı raporlanır. Bu eşikleri sağlayan **en küçük sigma** önceliklidir. Her hücre (pürüz/gürültü/korelasyon) ayrıca incelenir; hiçbir sigma geçmezse `ARALIK_RAPORLA`.

**Keşifsel / post-hoc ölçüt (bkz. `docs/p0_3_scr_kesifsel.md`):** `SCR = (E_hizli - E_secilen) / (E_hizli - E_opt)` yalnızca `E_hizli - E_opt >= 0.02 * D_hizli` olan OD'lerde; dışlananların payı ayrı. Bu, önceki sonuçları gördükten sonra önerilmiştir; önceden kayıtlı doğrulayıcı hipotez değildir.

İkincil: pişmanlık Wh; tasarruf tahmin hatası / `D_hizli`; yüzde puan hatası uygun OD'lerde; seçilen yol düğüm yoğunluğu farkı (H5). H6 için hata-vs-sigma eğrisi tüm 7 noktasıyla incelenir. En düşük hatanın içeride olması ve uçların daha yüksek olması sadece **keşifsel U ipucu**dur; istatistiksel U testi değildir.

## Manifest ve veri hijyeni

Her tohumun konfigürasyonu, şehir grafı ve modül/betik SHA256 değerleri `reports/p0_3_*_manifest.json` dosyasına yazılır. `durum = TAMAMLANDI` olması gerekir. Özetleyici kod beş tohumun eksiksiz ve aynı ayarlı/kod sürümlü olmasını denetler. CSV'ler her varyanttan sonra atomik güncellenir; yanlışlıkla üzerine yazmak için `--uzerine-yaz` gerekir. Tamamlanmamış bir tohumun aynı dosyaları yeniden çalıştırması `--uzerine-yaz` ile *baştan* hesaplar.

## Çalıştırma

Önce `python -m pytest -q` sonucu **177 test** olmalıdır. Pilot:

```powershell
python -u scripts\p0_3_birlesik_ikiz_deneyi.py --ad uskudar --tohum 0 --etiket pilot --puruz 1.5 --gurultu 3 --korelasyon 65 --sigma 0 30 80 --n-cift 6
```

Tam deney iki ilçede ayrı ayrı tohum 0–4:

```powershell
0..4 | ForEach-Object { python -u scripts\p0_3_birlesik_ikiz_deneyi.py --ad uskudar --tohum $_; if ($LASTEXITCODE -ne 0) { throw "Uskudar tohum $_ hata" } }
python scripts\p0_3_birlesik_ikiz_ozet.py --ad uskudar

0..4 | ForEach-Object { python -u scripts\p0_3_birlesik_ikiz_deneyi.py --ad kadikoy --tohum $_; if ($LASTEXITCODE -ne 0) { throw "Kadikoy tohum $_ hata" } }
python scripts\p0_3_birlesik_ikiz_ozet.py --ad kadikoy
```

Özetler `reports/p0_3_{ad}_tam_bes_tohum_ozet.csv` ve `..._sigma_kararlari.csv` adlarıyla oluşur. Bunları değerlendirmeden, `σ` değeri gerçek DEM için seçilemez.

## Sınırlamalar

Sentetik zemin ve hatalar tam gerçekçiliği garanti etmez; yokuşların düğüm yüksekliği üzerinden enerji modeli, yol içi profil eksikliği ve varsayımsal hız tablosu sürer. D5d/P0.2 iki DEM farkı mutlak hata ölçüsü değildir. GLO-30, SRTM ve sentetik DEM karşılaştırması saha ölçümü değildir. Ortak başlangıç düğümlerinden alınan OD'ler bağımsız örnek değildir; E1'de kümelenmiş bootstrap uygulanacaktır. Sonuçları E1 gerçek ağdaki tasarruf olarak sunmayın.
