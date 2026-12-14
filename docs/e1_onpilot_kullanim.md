# E1 Ön-Pilot — Kurulum ve Kapsam

## Neden bu aşama?
A–P0.5 verileri ve çalışan Streamlit v0.3 bulunuyor. Ancak E1'in ana istatistiksel deneyleri henüz yok. Ön-pilot, aynı OD'lerde *Model A* ve *TOPLAMSAL* enerji kullanarak hesaplanan hızlı/kısa/eko rotaları, σ0/30/45 DEM varyantlarını ve düz-dünya kontrolünü raporlar. **Ön-pilot sonucu gerçek tüketim/tasarruf veya 300 OD'lik ana E1 sonucu değildir.**

## Gereken dosyalar
- `data/processed/uskudar_enerji_dem0.pkl`
- `data/processed/uskudar_enerji_dem30.pkl`
- `data/processed/uskudar_enerji_dem45.pkl`
- Kadıköy için aynı ad biçimi; daha önce oluşturulmuş.
- Eklenecek kaynaklar `src/evroute/e1_oncul.py`, `scripts/e1_on_pilot.py`, `tests/test_e1_oncul.py`.

## İlk çalıştırma (Windows PowerShell, proje kökünde, .venv açıkken)
```powershell
python -m pytest -q tests\test_e1_oncul.py
python scripts\p0_5_ozet.py --ad uskudar --etiket tam
python scripts\p0_5_ozet.py --ad kadikoy --etiket tam
python scripts\e1_on_pilot.py --ad uskudar --n-cift 12 --tohum 42 --sigmalar 0 30 45 --etiket ilk
python scripts\e1_on_pilot.py --ad kadikoy --n-cift 12 --tohum 42 --sigmalar 0 30 45 --etiket ilk
```
Not: `p0_5_ozet.py` özeti zaten varsa var olan özeti kullan, üstüne yazma. `e1_on_pilot.py` de aynı etiketli dosyaları üzerine yazmaz.

## Sonuçlar
- `reports/e1_onpilot_uskudar_ilk_s42_rotalar.csv` (OD × sigma satırları)
- `reports/e1_onpilot_uskudar_ilk_s42_ozet.json` (medyan, P90, gecikme ve oracle)
- `reports/e1_onpilot_uskudar_ilk_s42_manifest.json` (input ve kod hashleri)
- Kadıköy için aynı biçim.

## Tasarım notları
- OD'ler aynı düğümlerdir, 3 DEM varyantında grafın topolojisi ve temel hız/uzunluk değerleri eşit olmalıdır; aksi durumda test durur.
- 6 deterministik coğrafi/irtifa yönü + kalan rastgele uzak OD; bu tabakalı bir İstanbul örneklemi sayılmaz.
- Düz dünya kontrolü aynı graf üzerinde `dh=0` ağırlıklarıyla ekonomik rotayı **yeniden hesaplar**. Bu sayı eğimin tek başına nedensel etkisini tanımlamaz; hız/mesafe ve alternatif yol bileşimini de içerir.
- Bellman-Ford oracle ilk iki OD için her sigma varyantında hesaplanır. Başarısızsa çıktı üretilmez.
- B ve C modelleri yalnızca P0.5 duyarlılık üyeleridir; burada enerji grafı dosyaları Model A'dır.
- SoC doyma ve rezerv, şarj durağı ve trafik yoktur.
