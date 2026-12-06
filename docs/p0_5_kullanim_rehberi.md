# P0.5 başlangıç: Windows / PowerShell

Mevcut proje kodunu değiştirmez, yalnızca yeni dosyalar ekler.

## 0) Ön kayıt

`docs/p0_5_on_kayit.md` ve bu aşamanın kodunu **pilot çalıştırmadan önce** GitHub Desktop ile ayrı bir commit olarak kaydet. Metrikler sonuç görüldükten sonra belirlenmiş gibi görünmemeli. P0.4'teki eski eşikler değiştirilmez.

## 1) Kurulum/test

```powershell
Expand-Archive -Path ".\EV_EcoRouting_P0_5_M1_M2_Pilot_On_Kontrol.zip" -DestinationPath "." -Force
python -m pytest -q
```

Yerel birleştirme ortamında önceki 181 teste eklenen 9 yeni testle **190 test geçti**. Kullanıcının kendi ortamında önceden 185 test varsa **194** beklenir. Bu rakam koşulsuz garanti değildir; hata olursa çıktı paylaşılmalı.

## 2) Streamlit Python 3.14 bağımlılık kontrolü (uygulama henüz yok)

```powershell
python -m pip install "streamlit>=1.64" "streamlit-folium>=0.28" folium
python scripts\pilot_bagimlilik_kontrol.py
```

Başarılı import, çalışan GUI garantisi değildir. İkinci bir Python 3.12 ortamına önceden geçme.

## 3) P0.5 M1 **tek** küçük pilot (gerçek şehir DEM'i değil)

```powershell
python -u scripts\p0_5_ikiz_deneyi.py --ad kadikoy --tohum 0 --etiket pilot --puruz 1.5 --gurultu 3 --korelasyon 65 --sigma 0 30 --aralik 20 --n-cift 4
```

Beklenen `TAMAMLANDI: 2 senaryo (x3 model)`. Çıktılar `reports/p0_5_kadikoy_pilot_tohum0_{sonuc.csv,manifest.json}`. Tohum kesilirse aynı parametrelerle `--devam` eklenebilir. `--devam` manifest ve girdi/kod hash'lerini de kontrol eder. Mevcut bitmiş dosyanın üzerine gelişigüzel yazma.

**Not:** P0.5 büyük ağda tüm kenarlar üzerinde gerçek/rastersal profil taradığından uzun sürebilir; pilotu görmeden beş tohumlu tam deney çalıştırma.

## 4) M2 gerçek graf imzalı teşhisi

```powershell
python scripts\p0_5_m2_teshis.py --ad uskudar --sigma 30
python scripts\p0_5_m2_teshis.py --ad kadikoy --sigma 30
```

Eski P0.4 JSON'ları kenar bazlı **imzalı uzunluk sınıfı** değerlerini içermez; bunlar yeniden hesaplanacaktır. `reports/p0_5_m2_...json` üretilir. Köprü/tünel kenarları ana profil hesabında uç-nokta enerjisine döner; *diagnostik* ham profil farkları raporda korunur. Bu analiz modeli gerçek enerji ölçümüne göre kalibre etmez.

## 5) Pilot başarılı olursa tam deney

Varsayılan 2 pürüz ×2 gürültü×2 korelasyon×3 sigma×2 profil adımı = **48 senaryo/tohum/ilçe**, 3 model. Önce Kadıköy, tohum 0; sonuçları incelemeden tüm tohumları başlatma.

```powershell
python -u scripts\p0_5_ikiz_deneyi.py --ad kadikoy --tohum 0
```

Daha sonra tohumlar 0..4 her ilçede tamamlanırsa:

```powershell
python scripts\p0_5_ozet.py --ad kadikoy
python scripts\p0_5_ozet.py --ad uskudar
```

M1 ana model kararı bunların ardından verilecek; P0.4 sonucu tek başına B modelini ana yapmaz.

## Sınırlar

Model TOPLAMSAL, SoC optimizasyonu yok. Sentetik doğru enerji, gerçek tüketim doğrulaması değil; tünel/köprü için zemin DSM'i kullanılmaz. Yeni kabul kuralı danışman onayını bekleyen keşifsel karardır. P0.4 geçmiş kararlarını geriye dönük değiştirme.
