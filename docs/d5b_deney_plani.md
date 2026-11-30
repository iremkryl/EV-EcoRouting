# D5b — Sentetik ikizde rota seçimi dayanıklılığı

**Durum:** Gerçek İstanbul yükseklik doğruluğu henüz doğrulanmadı; bu deney, gerçek OSM **geometrisine** eklenen **bilinen sentetik arazi** üzerinde yöntemleri sınar. Gerçek araç tüketimi, gerçek enerji tasarrufu ya da nihai optimum sigma elde edilmez.

## Tasarım

- Önceki D5a kodları, hız tablosu ve `docs/karar_kurallari.md` değiştirilmez.
- Referans: `gercek_grafi()` ile analitik yükseklik + `enerji_ozniteliklerini_ekle()` ile varsayımsal hız ve enerji.
- Tahmin: `sentetik_dem()` ile 1/3/6 m varsayılan gürültü, 15/30/90 m uzamsal korelasyon ve %3 tek-piksel bina artefaktı. 5 tohum (0..4).
- Yumuşatma: ham, DEM üzerinde sigma 20/30/45/60/80 m. Graf üzerinde yumuşatma ana aday değil.
- Her tohumda aynı OD'ler (varsayılan 20), gerçek en ekonomik ve gerçek en hızlı rota bir defa hesaplanır. Tüm hata/yumuşatma varyantlarında aynı OD ve hızlı referans kullanılır. Bu tasarım, **yalnızca eko-rotanın seçim hatasını** ölçer; tahmin grafının en hızlı rotayı da değiştirmesi olasılığını test etmez.
- **Pişmanlık:** seçilen ekonomik yolun *bilinen sentetik doğru* enerji maliyeti eksi gerçek ekonomik yolun maliyeti. `pisman_norm = R / D`, D: gerçek optimal yolun düz eşdeğer enerjisi.
- **Tasarruf tahmin hatası:** hızlı referans - tahmini eko yol enerji farkının **tahmin grafındaki değeri** eksi aynı iki yolun **doğru graftaki değeri**, gerçek hızlı yolun düz eşdeğer enerjisine bölünür. Yüzde puan karşılaştırması yalnızca iki taraftaki hızlı yol enerjisi yeterince pozitifse (≥ 0,25 D) raporlanır; dışlanan OD sayısı görünürdür.
- **H5 tanısı:** seçilen eko rotanın (kenar/km) yoğunluğu ile gerçek eko rotanın yoğunluk farkı; negatifse daha seyrek düğümlü yol. Nedensellik kanıtı değildir.
- Her varyantta OD medyanı / P90; beş tohum arasında bu özetlerin medyanı, minimumu, maksimumu ayrı CSV'de raporlanır.
- **Karar kuralı:** `docs/karar_kurallari.md` belgesindeki R/D medyan ≤ %1, P90 ≤ %5 eşiği **D5d ile kalibre edilecek hata düzeyinde** uygulanacaktır. D5b sonuçlarına bakıp eşik değiştirmeyiz. Bu adımda nihai sigma **SEÇİLMEZ**.

## Dosyalar

- `src/evroute/rota_dayanikliligi.py` — saf değerlendirme ve deney hazırlama işlevleri
- `scripts/rota_dayaniklilik_deneyi.py` — tek tohumun parametre matrisini çalıştırır, her senaryodan sonra CSV'yi güvenli yazar
- `scripts/rota_dayaniklilik_ozeti.py` — 5 tohum ve 54 hücre için eksiksizlik denetimi + özet
- `tests/test_rota_dayanikliligi.py`, `tests/test_rota_dayaniklilik_ozeti.py`

## Kısa pilot

```powershell
python -m pytest -q
python -u scripts\rota_dayaniklilik_deneyi.py --ad uskudar --tohum 0 --etiket pilot --n-cift 8 --gurultu 0 3 --korelasyon 30 --sigma 0 30 45
```

Hata veya olağan dışı sonuç olursa tam deneye geçme; pilot çıktısını kontrol et.

## Tam deney

Önce Üsküdar; tamamlanırsa Kadıköy:

```powershell
0..4 | ForEach-Object {
    python -u scripts\rota_dayaniklilik_deneyi.py --ad uskudar --tohum $_
    if ($LASTEXITCODE -ne 0) { throw "Uskudar tohum $_ basarisiz." }
}
python scripts\rota_dayaniklilik_ozeti.py --ad uskudar

0..4 | ForEach-Object {
    python -u scripts\rota_dayaniklilik_deneyi.py --ad kadikoy --tohum $_
    if ($LASTEXITCODE -ne 0) { throw "Kadikoy tohum $_ basarisiz." }
}
python scripts\rota_dayaniklilik_ozeti.py --ad kadikoy
```

Her ilçe için 5 tohum × 3 gürültü × 3 korelasyon × 6 sigma = **270 varyant**, toplam 540 varyant; her varyantta 20 OD = **10.800** OD değerlendirmesi (aynı OD'ler farklı varyantlarda tekrar kullanılır).

Yarıda kesilen tek-tohum çalışmasında mevcut CSV üstüne yazmayı engeller. Aynı tohum yeniden çalıştırılacaksa dosyaları yedekle veya `--uzerine-yaz` parametresini açıkça ver. `--etiket pilot` ayrı dosyalara yazar.

**Not:** 20 OD / tohumda P90'ın örneklem belirsizliği yüksektir. Nihai sigma kararı için gerekirse OD örnek sayısı yükseltilmeli veya farklı bootstrap analizi yapılmalıdır. Testlerin geçmesi gerçek veri doğruluğu anlamına gelmez.
