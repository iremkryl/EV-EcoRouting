# EV-EcoRouting — Streamlit Pilot v0.2

Bu paket yalnızca `scripts/pilot_uygulama.py` ve `src/evroute/pilot_gorseller.py` dosyalarını günceller; `tests/test_pilot_v02.py` ve bu belgeyi ekler. `pilot_servis.py`, enerji modeli, graf verileri veya P0 deneyleri değişmez.

## Kurulum (Windows PowerShell)

Streamlit çalışıyorsa `Ctrl + C` ile durdur.

```powershell
Expand-Archive -Path ".\EV_EcoRouting_Streamlit_Pilot_v0_2.zip" -DestinationPath "." -Force
python -m pytest -q tests\test_pilot_servis.py tests\test_pilot_gorseller.py tests\test_pilot_v02.py
python -m streamlit run scripts\pilot_uygulama.py
```

## v0.2 yenilikleri

- Önceden seçilmiş OD için doğru yöndeki örnek nokta etiketleri; **gerçek sokak adresi değil**.
- Başlangıç/hedefi ters çevir düğmesi; yeni yönde **üç rota otomatik yeniden hesaplanır**. Bağlantılar yönlü olduğu için eski rota ters çevrilmez, yeniden çözülür.
- "Haritada öne çıkar" odağı: seçili rota kalın ve üstte, diğerleri soluk fakat açık; bütün katmanlar harita kontrolünden gizlenebilir.
- Sağ panelin mesafe, süre, Wh, Wh/km ve negatif kenar bilgisi **odak rotaya** göre değişir.
- Teknik düğüm ID'leri ayrıntı bölümünde; temel panelde okunabilir adlar.
- Seçili rotanın düğüm, enlem, boylam, yükseklik, kümülatif mesafe ve net enerji CSV çıktısı.

## Demo kontrolü

1. Doğu → Batı, σ30, Üç rotayı hesapla. v0.1'deki enerji/süre sonuçları değişmemeli.
2. En hızlı odağını seç: kırmızı rota kalınlaşır; sağ panelde 653 Wh civarı görünür (örnek graf aynıysa).
3. En ekonomik odağı seç: yeşil vurgulanır, panelde yaklaşık 541 Wh görünür.
4. Yönü ters çevir: başlangıç/hedef yer değiştirir, **yeniden yönlü rota hesaplanır**, eski tasarruf değeri kopyalanmaz.
5. En kısa odağı seç: kesikli gri rota belirginleşir. Katman kontrolü açık kalır.
6. Seçili rota düğümlerini CSV indir, satır sayısı rota düğüm sayısıyla aynı olmalı.
7. BF doğrulama düğmesi yeni yönün OD'sini doğrulamalı.

## Bilimsel sınırlar

Örnek nokta etiketleri konumsal tanımlardır; coğrafi adres veya POI değildir. Üç rota TOPLAMSAL, uç-nokta modelindeki **tahmini enerji** ile optimizasyon yapar. Rota motoru ve DEM varyantları aynen kalır. Enerji farkı gerçek dünya araç tasarrufu değildir. Düzey ve toplam belirsizlik verilerinin yorumunu arayüzde koru.
