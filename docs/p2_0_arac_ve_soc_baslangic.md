# P2.0 — Araç katalog profilleri ve SoC yol uygunluk kontrolü

## Kapsam

Bu sürüm **mevcut** enerji grafından seçilen rotanın batarya rezervi ve %100 SoC
sınırıyla yürütülmesini hesaplar. SoC'yi durum değişkeni alarak **yeni rota
arama**, şarj istasyonu, gerçek araç tüketimi, sıcaklık, batarya yaşlanması
ve anlık trafik **henüz yoktur**. Streamlit ve önceki enerji modeli değişmedi.

## Katalog karşılaştırması (18 Aralık 2026 araştırması)

| Kayıt | Üretici kaynaklı değerler | Kullanılabilir batarya | Model varsayımı |
|---|---|---|---|
| L1 referans | **Gerçek araç değil**; 1.800 kg, 50 kWh | 50 kWh **varsayımsal** | L1 Crr=0.010, CdA=0.64, ηd=0.90, ηregen=0.65, Paux=500 W |
| Togg T10X V2 RWD Uzun Menzil (2025 katalog) | 88,5 kWh **brüt**, 523 km WLTP, 19,1 kWh/100 km, boş kütle 2.126–2.162 kg | **Bilinmiyor** | CdA, lastik, verimler ve yük henüz seçilmedi |
| Tesla Model Y RWD (Türkiye 2026 sayfası) | 534 km WLTP, 13,1 kWh/100 km, boş kütle 1.906 kg | **Bilinmiyor** | Batarya brüt kapasitesi de burada yayımlanmıyor; verimler henüz seçilmedi |

**Togg katalog revizyonu uyarısı:** Togg'un farklı tarihli kataloglarında T10X için
88,5 ve 89,6 kWh gibi farklı *brüt* değerler bulunabilir. Bu kaydı 2025 kaynak
sürümüne sabitledik. 2026 karşılaştırmasına başlamadan katalog sürümünü seçip
yeniden doğrulayacağız; verileri tek bir otomobile karıştırmayacağız.

Kaynaklar:
- Togg resmî T10X katalog teknik tablosu: https://trumore-cdn.togg.cloud/ToggT10XKatalog_en.pdf
- Tesla Türkiye Model Y RWD ürün sayfası: https://www.tesla.com/tr_TR/modely
- Önceki referans araç: `src/evroute/enerji_modeli.py`

**WLTP tüketimi, proje rotalarının gerçek tüketim ölçümü değildir.** Batarya brüt
kapasitesini kullanılabilir kapasiteymiş gibi hesaplamaya sokmuyoruz. Bu nedenle
Togg/Tesla özel SoC simülasyonu ancak doğrulanmış veya açıkça **deneysel varsayım**
olarak işaretlenmiş kullanılabilir batarya kapasitesi girilince açılır.

## SoC denklemi

Kenarın `batarya_j` net enerji maliyetini Wh'ye çeviriyoruz. `E_e` pozitifse
batarya azalır, negatifse rejenerasyon baskındır:

`E_son = min(C, E_once - E_e)`

Burada `C = kullanılabilir_kWh × 1000`. Yeni enerji rezervin altındaysa rota
**uygunsuz** işaretlenir ve simülasyon durur. Negatif kenarın bataryaya sığmayan
enerjisi kayıp olarak kaydedilir ve daha sonra harcanabilir enerji sayılmaz.

**Sınırlılıklar:** Hesap kenar uçlarında yapılır; kenar içinde önce tüketim sonra
rejenerasyon oluyorsa ayrıntılı batarya davranışı gözden kaçar. Ayrıca `batarya_j`
şimdilik *referans araç* için önceden hesaplanmış; Togg/Tesla için kullanılmamalı.
SoC uygunluk kontrolü ≠ SoC-kısıtlı optimum rota araması.

## VS Code ve PowerShell

1. ZIP'i proje ana klasörüne açın.
2. `python -m pytest -q tests\\test_arac_profilleri.py tests\\test_soc_simulasyon.py`
3. Katalog: `python scripts\\p2_0_soc_on_kontrol.py --araclari-goster`
4. Gerçek graf (referans araç):
   `python scripts\\p2_0_soc_on_kontrol.py --ad uskudar --sigma 30 --soc 21 --rezerv 20`
5. Düşük SoC örneği:
   `python scripts\\p2_0_soc_on_kontrol.py --ad uskudar --sigma 30 --soc 20.5 --rezerv 20`

Bu deney sadece STDOUT üretir; önceki `reports` dosyalarını değiştirmez.

## Sonraki aşamalar

P2.1: SoC'yi durum uzayına alarak kısıtlı rota optimizasyonu; %100 doygunluk,
%15/%20 rezerv, negatif kenarlar, ayrıklaştırma doğru/yanlış negatif analizi,
referans basit graf üzerinden optimum oracle ve sayısal doğruluk.

P2.2: Araç sürümlerine özgü doğrulanmış kütle/payload, net kapasite ve belgelendirilmiş
veya kalibre edilmiş fizik katsayıları ile **kenar enerjisini yeniden hesaplama**;
Togg/Tesla karşılaştırmalarında aynı referans grafın önbellek Wh'sini yeniden
kullanmak kesinlikle yasak.

P2.3: Şarj istasyonu verisi, erişilebilirlik/soket gücü ve iki aşamalı şarj rotası.

Bir sonraki Streamlit değişikliğinde kalan **Hazır güzergâh seçeneği / ters yön**
senkronizasyon sorunu da çözülecek; P2.0 uygulamayı değiştirmedi.
