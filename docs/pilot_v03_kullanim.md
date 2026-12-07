# EV-EcoRouting — Pilot v0.3 (sunum metinleri)

Bu sürüm **Streamlit v0.2'nin görsel ve dil güncellemesidir**. Rota motoru, enerji formülleri, DEM verileri ve önceki deney çıktıları değişmez.

## Değişiklikler

- Kullanıcıya görünen başlıklar ve açıklamalar kısaltıldı; teknik olarak yanlış anlaşılabilecek "model içi / odak rota / varyant" dili sadeleştirildi.
- Sol panel ve hesaplanan sonucun başlangıç–varış etiketleri aynı hesap kaydı ile ilişkilendirildi. Gidiş/dönüşten sonra isimlerin geride kalması engellendi.
- Hazır güzergâhlarda örnek nokta adları sadeleştirildi; **gerçek sokak adresi olduğu iddia edilmez**.
- Çok dar sağ panelde kesilen uzun metrik etiketleri kısaltıldı.
- Bilimsel sınırlamalar kaldırılmadı; "Yöntem ve sınırlamalar" sekmesinde daha anlaşılır dille sunuldu.
- P0.5 sonuçları gözetilerek **uç-nokta enerji modeli geçici pilot modeli olarak korundu**. Profil filtreli/filtersiz modeller kesin üstün kabul edilmedi.

## Yükleme (GitHub Desktop değişikliklerini önce inceleyin)

```powershell
Expand-Archive -Path ".\EV_EcoRouting_Streamlit_Pilot_v0_3.zip" -DestinationPath "." -Force
python -m pytest -q tests\test_pilot_servis.py tests\test_pilot_gorseller.py tests\test_pilot_v02.py tests\test_pilot_v03.py
python -m streamlit run scripts\pilot_uygulama.py
```

Kontrol: Doğu → Batı; yönü değiştir; hem solda hem sağda Batı → Doğu etiketini gör, rota ve enerji değişsin. DEM sekmesini ve Bellman-Ford kontrolünü aç.

## Raporlama sınırları

Bu uygulamadaki enerji, referans araç ve varsayımsal hızlar altında **hesaplanan** net batarya enerjisidir, ölçülmüş tasarruf değildir. SoC doyumu ve şarj planlaması optimizasyonun parçası değildir. Üç yükseklik sürümünün verdiği aralık istatistiksel güven aralığı değildir.
