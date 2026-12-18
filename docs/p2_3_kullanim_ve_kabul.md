# P2.3 — Toplu batarya kapasite–SoC ve şarj prototipi

## Kapsam

Bu ZIP **önceki dosyaların üzerine yazmaz**, yeni modüller ve testler ekler.

- 2 ilçe × 6 pilot OD × 3 katalog kütlesi × 2 **varsayımsal kullanılabilir kapasite** × 4 SoC = **288 şarjsız SoC tarama satırı**.
- Aynı O-D için ekonomik rotanın SoC uygunluğu ve SoC-odaklı optimum yeniden hesaplanır.
- Yeniden hesaplanan enerjiler ilgili kütleyle oluşturulan grafı kullanır; eski graf mutasyona uğramaz.
- Şarj planlayıcı çekirdeği, verilen istasyon düğümü, sabit şarj gücü ve son SoC seçenekleri ile iki bacaklı **aday plan** üretir. Bu, küresel en hızlı şarj rotası değildir.
- Şarj demosundaki 3 düğüm ve 1 istasyon **tamamen sentetiktir**; İstanbul'da gerçek bir konum temsil etmez.

## Varsayımsal kapasiteler

| Kayıt | Kullanılabilir kWh seçenekleri | Doğruluk etiketi |
|---|---|---|
| L1 referans | 50, 60 | 50 önceki deney varsayımı, 60 senaryo |
| Togg T10X 2025 kütle kaydı | 70, 80 | **Sadece SENARYO**; 88,5 kWh brüt değerle karıştırmayın |
| Tesla Model Y 2026 kütle kaydı | 55, 65 | **Sadece SENARYO**; üretici onaylı batarya değeri değil |

Diğer araç katsayıları (Crr, CdA, verim, yardımcı güç) L1 varsayımlarında kalır. Bu hesap Togg/Tesla tüketim tahmini olarak **sunulmamalıdır**.

## Komutlar (Windows PowerShell, projenin ana klasöründe)

```powershell
Expand-Archive -Path ".\EV_EcoRouting_P2_3_Toplu_Batarya_ve_Sarj_Altyapisi.zip" -DestinationPath "." -Force
python -m pytest -q tests\test_p2_3_buyuk_paket.py
python -u scripts\p2_3_hepsi.py --etiket toplu1
```

Sonuç: `reports/p2_3_iki_ilce_toplu1_n6.zip`. Aynı etiketle tamamen başarılı çalışmayı yeniden başlatmayın. Yarım kalırsa kod daha önce SHA256 ile doğrulanmış ilçe kayıtlarını yeniden hesaplamadan kullanabilir.

## Şarj istasyonu verisi

Modül `istasyon_csv_yukle(path, G)` için şema:

```csv
kimlik,dugum,guc_kw,kaynak,verim
SENTETIK_1,123456789,50,KULLANICI_TESTI,0.90
```

**Bu bir örnek şemadır, gerçek istasyon değildir**. `dugum` geçerli graf düğüm kimliği olmalıdır; modül haritada en yakın düğümü otomatik seçmez. Kaynak alanı kanıt/teyit değil, yalnızca metaveridir. Gerçek şarj entegrasyonundan önce koordinatlar ve haritaya bağlanma, soket uyumluluğu, güncellik, servis durumu, şarj eğrisi ve lisans kontrol edilecektir.

## Kısıtlar ve bir sonraki büyük paket

- Şimdilik **düğüm sonu** SoC kontrolü kullanılır; kenar içindeki tepe tüketimi kontrol edilmez.
- Şarj algoritması en fazla 1 durak ve önceden belirlenmiş SoC hedefleri dener; gerçek istasyon olmadan şarj rotası hesaplanmaz.
- Şarj süresi sabit güç ile yaklaşık hesaplanır; batarya sıcaklığı, güç eğrisi, istasyon kuyruğu modellenmez.
- Sonraki blok: kaynaklı gerçek istasyon veri hazırlığı, OSM/operatör kayıtlarıyla uyum ve bağlantı kalite testi, trafik hızı/kavşak model senaryoları ve UI entegrasyonu. Kaynaklar onaylanmadan gerçek müsaitlik iddiası olmayacak.
