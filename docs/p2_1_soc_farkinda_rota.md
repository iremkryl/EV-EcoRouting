# P2.1 — SoC farkında rota seçimi: deneysel entegrasyon

## Bu aşamada yapılan

- Önceki projede yer alan `src/evroute/soc_kisitli_yol.py` algoritması yeniden kullanıldı: **varış SoC'sini maksimize eden**, şarjsız ve düğüm-bazında kısıtlı yol.
- L1 referans aracın önceden hesaplanmış yönlü enerji grafı kullanılıyor. Togg/Tesla enerji grafı **hesaplanmıyor**.
- SoC değerleri kullanıcı girişinde **0–100 yüzde**, eski arama çekirdeğinde **0–1 oran**. Dönüşüm ayrı ve testli.
- Her kenardan sonra en az rezerv SoC korunuyor; negatif enerji kenarlarında %100 sınırı uygulanıyor. Enerji joule ve Wh olarak doğru çevriliyor.
- Bütün yol grafında `c'(u,v) = batarya_j + m g h(u) - m g h(v)` indirgenmiş maliyet kontrol ediliyor: negatif maliyet varsa güvenilir optimum iddiasında bulunmadan hata veriyor.
- Arama sonucu P2.0 `yol_soc_kontrolu` ile tekrar simüle edilip varış SoC değeri kontrol ediliyor.
- Önceki `hizli`, `kisa`, `eko` yollarıyla yeni **SOC_OPT** karşılaştırılıyor; eski üç rota değiştirilmedi.

## Optimizasyonun amacı

Bu algoritma **varışta mümkün olan en yüksek SoC'yi** hedefler. En hızlı uygulanabilir yol veya çok amaçlı Pareto/SoC dengesi **henüz değil**. Şarj durağı ve şarj sırasında SoC artışı **henüz değil**.

## Sınırlar / varsayımlar

- Kenar içindeki kısa rampalar nedeniyle SoC dalgalanması yok: rezerv kontrolü **kenar sonunda**.
- Hızlar/kenar enerjileri hâlâ L1 referans araca ve önceki veri sürümüne ait.
- Arama, potansiyelle yeniden ağırlıklandırılmış kenarların negatif olmadığı ön koşuluna bağlı. Gerçek graflarda kontrol edilmeli.
- Kullanılabilir batarya 50 kWh; SoC rezervi kullanıcı tarafından belirleniyor. `soc_baslangic` ve `soc_rezerv` oran değil yüzde olarak CLI'dan giriliyor.
- %100 üzerinde rejenerasyon depolanamaz. Rejenerasyon/SoC termal limitleri, güç limitleri, yaşlanma, trafik yok.
- `ROTA_YOK` yalnızca mevcut ağ ve modelle, şarj kullanmadan ve seçilen rezervle uygulanabilir yol bulunmadığı anlamına gelir; başka şarjlı yolun bulunamayacağı anlamına gelmez.

## Kurulum ve kontrol

Bu paket var olan aşağıdaki dosyalara gereksinim duyar:

- `src/evroute/soc_kisitli_yol.py` (önceki SOC_FARKINDA araştırma çekirdeği)
- `src/evroute/soc_simulasyon.py` (P2.0)
- `src/evroute/pilot_servis.py` (Streamlit rota servisi)

```powershell
Expand-Archive -Path '.\EV_EcoRouting_P2_1_SoC_Farkinda_Rota_On_Dogrulama.zip' -DestinationPath '.' -Force
python -m pytest -q tests\test_p2_1_soc_rota.py tests\test_p2_1_cli.py tests\test_soc_kisitli_yol.py tests\test_soc_simulasyon.py
python -u scripts\p2_1_soc_rota_dogrula.py --ad uskudar --sigma 30 --soc 21.2 --rezerv 20 --etiket ilk
python -u scripts\p2_1_soc_rota_dogrula.py --ad kadikoy --sigma 30 --soc 21.2 --rezerv 20 --etiket ilk
```

Her ilçe için rapor: `reports/p2_1_<ilce>_sigma30_ilk.json`. Mevcut dosya üstüne yazılmaz, aynı komutu tekrar çalıştıracaksan farklı `--etiket` ver.

## Kabul kapıları

1. Tüm testler geçer.
2. Gerçek Üsküdar ve Kadıköy graflarında indirgenmiş maliyet ön koşulu ihlal edilmez.
3. `SOC_OPT` bulunursa P2.0 simülasyonuyla aynı varış yüzdesi hesaplanır; bütün kenar sonlarında rezerv korunur.
4. `SOC_OPT` bulunmazsa yanlışlıkla uygulanabilir rota üretilmez.
5. En ekonomik TOPLAMSAL rotanın ön kontrolündeki uygunluk durumu ile SoC arama sonucunun yorumları tutarlıdır.

Bu kapılardan sonra P2.1 gerçek-graf deneyini genişletip SoC düzeylerine göre rota değişimini raporlayabiliriz. Streamlit'e entegrasyon sonraki aşamadır. `Hazır güzergâh` seçeneğinin yön ters çevirince değişmeme sorunu da o UI aşamasında giderilecek.
