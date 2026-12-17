# P1 — Gerçek Üsküdar/Kadıköy grafında Pareto doğrulaması (ön aşama)

## Durum ve amaç

P1 çekirdeğinin altı sentetik testi daha önce geçti. Bu pakette **gerçek enerji graflarında doğrulama için** E1 ana deneyinden başlangıç–hedef çiftleri seçiliyor. Henüz ilçe verileri bu ortamda bulunmadığından gerçek İstanbul koşularının başarı durumu **kullanıcının bilgisayarında** ölçülecek.

Hedef: Pareto kümesinin **en hızlı** ve **en az enerjili** uçlarını mevcut `RotaMotoru` A* sonuçlarıyla enerji ve süre maliyeti bakımından karşılaştırmak; kümenin tamlığı ve çalışma maliyetini izlemek. Her sonuç için rota toplamlarını, seçilen dengeli rotayı, Pareto küme boyutunu, üretilen/genişletilen etiketleri ve hesaplama süresini raporlar.

## Dosyalar

- `src/evroute/pareto_rota.py` — mevcut P1 çekirdeğinin geriye uyumlu güncellemesi: `zaman_siniri_s` ve `istatistik` parametreleri. Varsayılan kullanım eskisi gibi çalışır. Süre sınırında **ParetoZamanAsimi**, etiket sınırında **ParetoKapasiteHatasi** yükselir; yarım küme dönmez.
- `src/evroute/p1_gercek.py` — E1 çift seçimi, hızlı/eko A* oracle karşılaştırması, baskınlık ve maliyet testleri, dengeli seçimin ölçümleri.
- `scripts/p1_gercek_dogrulama.py` — gerçek `data/processed/{ilce}_enerji_dem30.pkl` grafını ve `reports/e1_ana_{ilce}_ana_b1_s42_n300_rotalar.csv` verisini okuyan raporlama aracı.
- `tests/test_p1_gercek.py` — 8 ek test.

## Kullanım (PowerShell / .venv)

ZIP'i proje köküne çıkar. Çalışan Streamlit uygulaması etkilenmez.

```powershell
Expand-Archive -Path '.\EV_EcoRouting_P1_Gercek_Graf_Dogrulama_v1.zip' -DestinationPath '.' -Force
python -m pytest -q tests\test_pareto_rota.py tests\test_p1_gercek.py
```

Beklenen sonuç: **14 passed** (6 eski + 8 yeni test).

Önce Üsküdar'da iki gidiş-dönüş grubunu (**4 yönlü OD**) hesapla:

```powershell
python -u scripts\p1_gercek_dogrulama.py --ad uskudar --n-cift 2 --etiket duman1 --max-etiket 25000 --saniye 30
```

Sonra Kadıköy:

```powershell
python -u scripts\p1_gercek_dogrulama.py --ad kadikoy --n-cift 2 --etiket duman1 --max-etiket 25000 --saniye 30
```

**Not:** Özellikle küçük, kısa-orta mesafeli bir kontrol için E1'deki 300 OD içinden deterministik 2 gidiş/dönüş çifti seçilir. Bu 4 OD istatistiksel olarak kenti temsil etmez. E1'in 300 OD sonuçlarını yeniden hesaplamaz.

Aynı etiketli sonuç dosyaları varsa üzerine yazılmaz; `--etiket duman2` gibi yeni etiket kullan.

## Çıktıların yorumu

Her ilçe için `reports/p1_gercek_{ilce}_duman1_n4_*` altında:

1. `_ozet.json` — toplam OD, `tam_kume_kapisi`, medyan Pareto küme sayısı, süre, dengeli seçimin etkileri.
2. `_sonuc.csv` — her OD için ayrıntı, üretilen/ genişletilen etiket sayıları ve karşılaştırmalar.
3. `_manifest.json` — graf, E1 CSV ve kod SHA256 kayıtları.
4. `_pareto_noktalari.csv` — hesaplanan Pareto süre–enerji noktaları (sadece en az bir başarılı OD varsa).

`DOGRULANDI`: Tam Pareto kümesi süre ve etiket bütçesi içinde üretildi; iki optimum uç A* ile eşleşti. `ETIKET_SINIRI` veya `ZAMAN_SINIRI`: Tam Pareto hesaplanamadı; bu OD için **dengeli rota yokmuş gibi değil, hesaplanmamış gibi** raporlanır. Bu durumda sınırları plansız artırmadan önce graf ve performans karakteristiğini inceleyelim.

Bütün OD'ler `DOGRULANDI` ise `tam_kume_kapisi = GECTI`. Bu küçük duman testinin geçmesi gerçek ağın bütün OD'leri için başarı garantisi vermez.

## Fiziksel ve bilimsel sınırlamalar

- Amaçlar süre (`sure_s`) ve toplam net batarya enerjisi (`batarya_j`). Negatif ham enerji kenarları potansiyelle yeniden ağırlıklandırılır.
- **SoC**, %100 doluluk sınırı, rezerv, şarj, trafik, hızın gerçek kalibrasyonu ve Togg/Tesla profilleri hâlâ yoktur.
- `dengeli_rota_sec`: Zaman ile enerjinin kendi Pareto aralıklarında normalize edilmiş **maksimum pişmanlığını** en aza indiren, henüz danışman onayı almamış bir uzlaşma seçimi. Bir fiziksel optimum iddiası değildir.
- `zaman_siniri_s` kontrollü süre sınırıdır; algoritmik geri dönüşlerde kontrol edildiği için gerçek çalışma süresi küçük miktarda sınırı aşabilir. İşletim sistemi düzeyinde kesin süreç kesme garantisi yoktur.
- Bu test tamamlandığında önce 4 OD sonuçlarını inceleyeceğiz. Sonra 8–10 OD ve farklı mesafe sınıflarında performans; ancak sonra Streamlit'te “Dengeli rota” görünümü.
