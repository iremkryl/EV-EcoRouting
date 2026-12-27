# EV-EcoRouting

**İstanbul’da Elektrikli Araçlar için Enerji-Optimal Rota Planlama**

EV-EcoRouting, elektrikli araçların enerji tüketimini, yolculuk süresini ve batarya durumunu dikkate alan bir rota planlama uygulamasıdır. İstanbul'un gerçek yol ağı ve yükseklik verileri kullanılarak geliştirilmiştir.

**İrem Karayel — Kocaeli Üniversitesi, Bilişim Sistemleri Mühendisliği Bitirme Projesi**  
**Sürüm:** v1.0.0

## Projenin amacı

Klasik rota planlamada mesafe ve yolculuk süresi ön plandadır. Elektrikli araçlarda ise yol eğimi, araç kütlesi, rejeneratif frenleme ve batarya rezervi de önem taşır. Bu proje, enerji tüketimini azaltan alternatif rotalar üretmeyi ve kullanıcıya zaman–enerji dengesi sunmayı amaçlar.

## Özellikler

- İstanbul geneli ve Üsküdar, Kadıköy, Beşiktaş, Kartal pilot ilçelerinde rota planlama.
- Hazır güzergâh, haritadan konum seçimi ve koordinat girişi.
- En hızlı, en kısa, en ekonomik ve dengeli rota karşılaştırması.
- DEM tabanlı yol eğimi, enerji tüketimi ve rejeneratif frenleme modeli.
- Bellman-Ford, Dijkstra, A* ve çift yönlü A* karşılaştırması.
- Referans araç, Tesla Model Y ve Togg T10X profilleri.
- Batarya kapasitesi, başlangıç doluluğu (SoC) ve minimum rezerv seçimi.
- Serbest, orta ve yoğun trafik senaryoları; kavşak beklemesi ve dur-kalk modeli.
- Batarya rezervine uygun rota ve gerektiğinde tek şarj duraklı aday.
- Etkileşimli harita, yükseklik ve enerji grafikleri, CSV çıktıları.

## Rota seçenekleri

| Rota | Hedef |
|---|---|
| En hızlı | Yolculuk süresini azaltmak |
| En kısa | Yol uzunluğunu azaltmak |
| En ekonomik | Net batarya enerjisini azaltmak |
| Dengeli | Enerji tüketimi ile süre arasında denge kurmak |

## Hesaplama yöntemi

OpenStreetMap sürüş ağı yönlü graf olarak oluşturulur. Copernicus DEM GLO-30 verisiyle yükseklik ve eğimler hesaplanır. İstanbul enerji grafında 30 m yumuşatma uygulanır.

Enerji modelinde yuvarlanma ve hava direnci, yerçekimi, araç kütlesi, tahrik verimi, rejenerasyon ve yardımcı güç tüketimi dikkate alınır.

İnişlerde oluşabilen negatif enerji maliyetleri, potansiyelle yeniden ağırlıklandırılarak Dijkstra ve A* ailesine uygun hale getirilir. Bellman-Ford, ham enerji maliyetinin doğrulanmasında kullanılır. İstanbul ölçeğinde performans için SciPy CSR/Dijkstra motorundan yararlanılır.

Dengeli rota, süre ve enerji arasındaki normalleştirilmiş ödünleşime göre seçilir. İstanbul'da sınırlı aday kümesi kullanılır; tam Pareto optimumu garantisi verilmez.

### Araç ve batarya modeli

| Araç | Kütle | Deneysel kullanılabilir kapasite |
|---|---:|---:|
| Referans araç | 1.800 kg | 50 / 60 kWh |
| Tesla Model Y RWD | 1.906 kg | 55 / 65 kWh |
| Togg T10X V2 RWD Uzun Menzil | 2.144 kg | 70 / 80 kWh |

SoC (State of Charge), batarya doluluk oranıdır. Rota boyunca düğüm sonlarında minimum rezerv ve %100 doluluk sınırı kontrol edilir. Gerekirse bir şarj adayı üzerinden iki aşamalı rota ve şarj süresi hesaplanır.

Tesla ve Togg kütleleri katalog kayıtlarına dayanır. Referans araç, batarya kapasiteleri ve diğer fizik parametreleri deneysel model varsayımlarıdır.

## Teknolojiler

| Alan | Kullanılan teknolojiler |
|---|---|
| Dil | Python |
| Yol ağı ve coğrafi veri | OSMnx, OpenStreetMap, GeoPandas, Shapely, Rasterio |
| Graf ve sayısal hesaplama | NetworkX, NumPy, SciPy |
| Arayüz ve görselleştirme | Streamlit, Folium, Altair, Matplotlib |
| Test | pytest |

## Kurulum ve çalıştırma

Windows / PowerShell — proje klasöründe:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
python -m pip install --no-deps -e .
python -m pip check
```

Nihai kabulün arşivlenen çalışma ortamı Python 3.14.2, NetworkX 3.7 ve SciPy 1.18.1'dir.

### Veri hazırlığı

İstanbul verileri hazır değilse:

```powershell
python -u scripts\p3_4_istanbul_veri_kabul.py --hazirla --sadece-hazirla
```

Yalnızca şarj verisi eksikse:

```powershell
python -u scripts\p3_4_istanbul_veri_kabul.py --sadece-sarj
```

Dört pilot ilçenin ham yol ve yükseklik verileri mevcutsa eksik enerji grafları şu komutla hazırlanabilir:

```powershell
python -u scripts\pilot_dort_ilce_dogrulama.py --hazirla-eksik
```

İlk veri hazırlığı uzun sürebilir ve internet bağlantısı gerektirir.

### Uygulamayı başlatma

```powershell
python -m streamlit run scripts\pilot_uygulama.py
```

1. Bölgeyi ve başlangıç–hedef konumlarını seçin.
2. Rotaları hesaplayıp karşılaştırın; istediğiniz rotanın ayrıntılarını inceleyin.
3. **Batarya ve SoC** sekmesinde araç, kapasite, trafik ve rezerv ayarlarını belirleyin.
4. **Rotamı hesapla** düğmesiyle batarya kısıtlı sonuçları görüntüleyin.

Temel rota karşılaştırması referans araç ve serbest akış içindir. SoC sekmesi seçilen araç ve trafik senaryosuyla yeniden hesaplanır.

## Testler ve deney sonuçları

```powershell
python -m pytest -q
python -u scripts\p4_1_nihai_kabul.py
```

Nihai kabul için İstanbul ve Kadıköy işlenmiş grafları ile İstanbul şarj CSV'si gereklidir.

v1.0.0 otomatik test paketi 717 testten oluşur.

23 Aralık 2026 tarihli arşivlenmiş P4.1 model kabulü:

| Ölçüt | Sonuç |
|---|---:|
| Nihai kabul kontrolleri (P4.1) | 16/16 başarılı |
| İstanbul yol düğümü | 196.820 |
| Yönlü yol kenarı | 508.270 |
| En büyük güçlü bağlı bileşen | %98,57 |
| Negatif enerji kenarı | 186.609 |
| Eksik veya geçersiz kenar | 0 |
| İncelenen güzergâh / temel rota | 7 / 28 |
| CSR–A* optimum karşılaştırması | 21/21 eşit |
| OSM kayıt / filtreyi geçen aday | 113 / 14 |

### Enerji tasarrufu

| Güzergâh | Ekonomik rota | Dengeli rota |
|---|---:|---:|
| Beşiktaş → Üsküdar | %8,23 | %6,75 |
| Üsküdar → Beşiktaş | %2,22 | %0,20 |
| Üsküdar → Kartal | %20,59 | %13,59 |
| Kartal → Üsküdar | %34,57 | %28,74 |
| Silivri → Beşiktaş | %26,34 | %19,02 |
| Üsküdar → Şile | %19,91 | %9,06 |
| Serbest koordinat / kısa | %13,20 | %11,95 |
| **Aritmetik ortalama** | **%17,87** | **%12,76** |

Yedi seçili güzergâhta en hızlı rotaya göre model içi enerji tasarrufu hesaplanmıştır. Ekonomik rotanın ortalaması, projenin %15–30 hedefini karşılamıştır. Sonuçlar tüm İstanbul'u temsil eden istatistiksel bir tahmin değildir.

Kadıköy testinde dört algoritma da **914,8337 Wh** minimum enerji maliyeti bulmuştur. Seçili İstanbul güzergâhlarında üç temel rota aramasının toplamında CSR, A*'a göre yaklaşık 5,10 kat hızlanma sağlamıştır. Bu süreler donanıma ve sorguya bağlıdır; arayüz gecikmesi dahil değildir.

Ayrıntılı sonuçlar: [Kabul özeti](docs/nihai_kabul/ozet.json) · [Rotalar](docs/nihai_kabul/rotalar.csv) · [Algoritmalar](docs/nihai_kabul/algoritmalar.csv) · [Performans](docs/nihai_kabul/performans.csv) · [SoC](docs/nihai_kabul/soc.csv) · [Şarj planı](docs/nihai_kabul/sarj_planlari.csv)

## Proje yapısı

```text
EV-EcoRouting/
├── src/evroute/        # Enerji modeli, rotalama, SoC ve şarj
├── scripts/            # Veri hazırlığı, arayüz ve kabul betikleri
├── tests/              # Otomatik testler
├── data/
│   ├── raw/            # Ham OSM ve DEM verileri
│   ├── processed/      # İşlenmiş enerji grafları
│   └── charging/       # OSM şarj kayıtları
├── docs/nihai_kabul/   # Kaydedilen kabul sonuçları
├── reports/            # Yerel deney çıktıları
├── requirements.lock.txt
└── README.md
```

## Veri kaynakları

- [OpenStreetMap](https://www.openstreetmap.org/copyright) — yol ağı ve şarj kayıtları. © OpenStreetMap katkıda bulunanları.
- [Copernicus DEM GLO-30](https://copernicus-dem-30m.s3.amazonaws.com/) — sayısal yükseklik verisi.
- [Tesla Model Y Türkiye](https://www.tesla.com/tr_TR/modely) — araç kütlesi, proje katalog kaydı.
- [Togg T10X AB kataloğu](https://trumore-cdn.togg.cloud/eu_catalog/T10X_eu_catalog_de.pdf#page=27) — araç kütlesi, 2025 katalog kaydı; kullanılan değer aralığın orta noktasıdır.

## Modelin sınırları

- Araç tüketimi, trafik ve kavşak beklemesi simülasyondur; canlı ölçüm değildir.
- DEM kaynaklı eğim hataları ve yol bağlantısı eksikleri bulunabilir.
- SoC kontrolü yol düğümlerinde yapılır; kenar içi rezerv garantisi yoktur.
- OSM şarj adayları erişim, soket, güç ve müsaitlik açısından saha doğrulaması taşımaz.
- Gerçek araçlarla saha kalibrasyonu yapılmamıştır.

**EV-EcoRouting akademik bir prototiptir; gerçek sürüşte güvenlik açısından kritik kararlar için tek başına kullanılmamalıdır.**