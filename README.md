# EV-EcoRouting

**İstanbul’da Elektrikli Araçlar için Enerji-Optimal Rota Planlama**

OSMnx, sayısal yükseklik modeli (DEM) ve graf tabanlı optimizasyonla, elektrikli araçlar için enerji tüketimini ve yolculuk süresini karşılaştıran bitirme projesi. Prototip, İstanbul il sınırındaki yönlü sürüş ağını kullanır ve batarya rezervi ile şarj ihtiyacını modelleyen bir Streamlit arayüzü sunar.

**Uygulama sürümü:** v0.12.2 · **Nihai model kabulü:** P4.1, 23 Aralık 2026 — başarılı.

## Özellikler

- İstanbul geneli ve dört pilot ilçe: Üsküdar, Kadıköy, Beşiktaş, Kartal.
- Hazır güzergâh, haritadan nokta seçimi veya koordinat girişi; başlangıç ve varış yönünü değiştirme.
- En hızlı, en kısa, en ekonomik ve deneysel dengeli rota karşılaştırması.
- Yönlü yol ağı, DEM tabanlı eğim, rejeneratif frenleme ve enerji profili.
- Bellman-Ford, Dijkstra, A* ve çift yönlü A* ile algoritmik doğrulama; şehir ölçeğinde seyrek CSR motoru.
- Araç kütlesi, kullanılabilir batarya kapasitesi, başlangıç SoC ve minimum rezerv seçenekleri.
- Serbest, orta ve yoğun trafik senaryoları; isteğe bağlı kavşak beklemesi ve dur-kalk enerji hesabı.
- SoC-uygun ekonomik/hızlı rota ve gerektiğinde tek duraklı şarj adayı; harita, grafik ve CSV çıktıları.

## Kurulum ve çalıştırma (Windows / PowerShell)

Proje klasöründe sanal ortamı etkinleştirin. Mevcut sanal ortam ve hazırlanmış veriler varsa yeniden kurulum veya indirme gerekmez.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Depodaki kilitli bağımlılık listesini kullanın ve projeyi düzenlenebilir paket olarak kurun:

```powershell
python -m pip install -r requirements.lock.txt
python -m pip install --no-deps -e .
python -m pip check
```

Nihai kabul Python 3.14.2, NetworkX 3.7 ve SciPy 1.18.1 ile çalıştırılmıştır. Kilit dosyası güncel çalışma ortamıyla karşılaştırılmalıdır.

### Veri hazırlığı

İstanbul grafı daha önce hazırlanmadıysa:

```powershell
python -u scripts\p3_4_istanbul_veri_kabul.py --hazirla --sadece-hazirla
```

İlk indirme uzun sürebilir; OSM/Overpass ve DEM servislerine internet erişimi gerekir. Yalnız şarj verisi eksikse, grafı yeniden oluşturmadan:

```powershell
python -u scripts\p3_4_istanbul_veri_kabul.py --sadece-sarj
```

Dört ilçenin ham yol ağı ve yükseklik verileri mevcutsa eksik enerji graflarını hazırlama ve denetleme:

```powershell
python -u scripts\pilot_dort_ilce_dogrulama.py --hazirla-eksik
```

### Arayüz

```powershell
python -m streamlit run scripts\pilot_uygulama.py
```

1. İstanbul geneli veya hazır pilot ilçeyi seçin.
2. Hazır güzergâh seçin ya da haritadan/koordinatla başlangıç ve hedefi belirleyin.
3. Rotaları hesaplayın ve temel rota karşılaştırmasını inceleyin.
4. Batarya ve SoC sekmesinde araç, kapasite, trafik, başlangıç pil yüzdesi, minimum rezerv ve şarj tercihini ayarlayın.
5. Rotamı hesapla düğmesiyle batarya kısıtlı sonuçları görün.

Temel rota karşılaştırması referans araç ve serbest akış içindir; SoC sekmesi seçilen araç ve trafik koşullarıyla yeniden hesaplama yapar. Bunlar farklı senaryolardır. İnternet gerektiren harita altlığı ve yeni veri indirme dışında hesaplama yereldir. İlk şehir grafı/SoC hazırlığı zaman alabilir.

## Yöntem

### Yol ağı ve enerji

OpenStreetMap sürüş ağı yönlü graf olarak işlenir; tek yön ve ağ bağlantısı korunur. DEM ile düğüm yükseklikleri ve kenar eğimleri hesaplanır. Varsayılan İstanbul enerji grafında 30 m yumuşatma kullanılır (mesafe parametresi, DEM doğruluk ölçüsü değildir). Ana model uç-nokta yükseklik farkını kullanır; kenar içi profil ve DEM duyarlılık çalışmaları araştırma geçmişinde korunur.

Model; yuvarlanma ve aerodinamik direnç, yerçekimi bileşeni, araç kütlesi, tahrik/geri kazanım verimleri ile yardımcı güç tüketimini dikkate alır. Deneysel kavşak modeli bekleme ve dur-kalk maliyetini ayrıca ekler. İnişte negatif net enerji oluşabilir; bu, teorik geri kazanımı temsil eder.

Ham negatif enerji kenarları için Bellman-Ford referans olarak çalıştırılır. Dijkstra ve A* ailesi, yükseklik potansiyeliyle yeniden ağırlıklandırılmış, negatif olmayan maliyetleri kullanır. Sabit başlangıç ve hedef için potansiyel farkı sabit olduğundan optimum yol maliyeti sıralaması korunur. Sonuçlar ham net enerji birimine geri çevrilir. İstanbul arayüzünde derlenmiş SciPy CSR/Dijkstra motoru kullanılır; Python A* karşılaştırma için korunur.

### Rota hedefleri

| Rota | Minimize edilen hedef |
|---|---|
| En hızlı | Yolculuk süresi |
| En kısa | Yol uzunluğu |
| En ekonomik | Net batarya enerjisi |
| Dengeli | Enerji ve süre arasındaki normalleştirilmiş ödünleşim |

Şehir ölçeğinde dengeli rota, hızlı ve ekonomik uç çözümler ile en fazla beş ağırlıklı aramadan elde edilen adayların baskınlık filtresi ve normalleştirilmiş kayıp seçimiyle üretilir. Tam Pareto kümesi garantisi yoktur. Pilot ilçelerde etiket ve zaman sınırlarıyla ayrı Pareto araması kullanılır.

### Batarya ve şarj

SoC (State of Charge), batarya doluluk oranıdır. Kullanılabilir kapasite ve başlangıç doluluğu ile enerji bütçesi belirlenir. Rota boyunca düğüm sonunda minimum rezerv denetlenir; rejenerasyon bataryayı %100 üzerine çıkaramaz. Şarj ihtiyacında durak üzerinden iki bacak ve deneysel şarj süresi değerlendirilir. Adaylar erişim, yola yakınlık ve soket etiketleri gibi filtrelere tabidir. Eksik OSM kaydı gerçek istasyon bulunmadığını göstermez; örnek durak gerçek istasyon değildir.

| Araç | Model kütlesi | Deneysel kullanılabilir kapasite seçenekleri |
|---|---:|---:|
| Referans L1 | 1.800 kg | 50 / 60 kWh |
| Tesla Model Y RWD (Türkiye 2026 kaydı) | 1.906 kg | 55 / 65 kWh |
| Togg T10X V2 RWD Uzun Menzil (2025 AB katalog kaydı) | 2.144 kg | 70 / 80 kWh |

Togg kütlesi katalogdaki 2.126–2.162 kg aralığının orta noktasıdır. Referans kütle ve tüm seçilebilir kapasiteler model senaryolarıdır; Tesla ve Togg kapasiteleri üreticinin doğruladığı kullanılabilir kapasite olarak sunulmaz. Tahrik verimi, sürtünme ve diğer fizik parametreleri deneysel olup gerçek araca özel kalibrasyon yapılmamıştır.

## Nihai kabul sonuçları — P4.1

23 Aralık 2026 tarihli yerel Windows koşusunda 16/16 kontrol başarılıdır. Ayrıntılar [nihai kabul özeti](docs/nihai_kabul/ozet.json) ve aynı klasördeki özgün çıktı tablolarında yer alır.

| Ölçüt | Sonuç |
|---|---:|
| İstanbul grafı | 196.820 düğüm, 508.270 yönlü kenar |
| En büyük güçlü bağlı bileşen | 194.013 düğüm (%98,57) |
| Negatif enerji kenarı | 186.609 |
| Eksik/geçersiz kenar | 0 |
| Güzergâh / temel rota | 7 / 28 |
| CSR–A* optimum hedef karşılaştırması | 21/21 eşit |
| OSM kayıt / filtreyi geçen doğrulanmamış aday | 113 / 14 |
| Nihai kabul süresi | 55,54 sn |

### Enerji ve süre karşılaştırması

Aşağıdaki yüzdeler, her güzergâhın en hızlı rotasına göre net enerji tasarrufudur. Tek araç, serbest trafik ve DEM30 grafı kullanılmıştır.

| Güzergâh | Ekonomik | Dengeli | Dengeli ek süre (dk) |
|---|---:|---:|---:|
| Beşiktaş → Üsküdar | %8,23 | %6,75 | 0,26 |
| Üsküdar → Beşiktaş | %2,22 | %0,20 | 0,03 |
| Üsküdar → Kartal | %20,59 | %13,59 | 3,63 |
| Kartal → Üsküdar | %34,57 | %28,74 | 5,58 |
| Silivri → Beşiktaş | %26,34 | %19,02 | 18,38 |
| Üsküdar → Şile | %19,91 | %9,06 | 8,74 |
| Serbest koordinat / kısa | %13,20 | %11,95 | 0,47 |
| **Aritmetik ortalama** | **%17,87** | **%12,76** | — |

Enerji-optimal rota için %15–30 tasarruf hedefi, bu seçili yedi güzergâhın ortalamasında sağlanmıştır. Örneklem İstanbul geneli için istatistiksel temsil iddiası taşımaz. [Rota tablosu](docs/nihai_kabul/rotalar.csv).

### Algoritma doğrulaması ve performans

Kadıköy pilotundaki Batı → Doğu testinde dört algoritma da 914,8337 Wh minimum enerji bulmuştur.

| Algoritma | Süre (ms) |
|---|---:|
| Bellman-Ford | 56,92 |
| Dijkstra | 16,06 |
| A* | 17,01 |
| Çift yönlü A* | 31,42 |

Ortak hazırlık 22,15 ms olup arama sürelerine dahil değildir. Bellman-Ford erişilen düğümleri, diğer algoritmalar genişletilen düğümleri raporlar; sayılar doğrudan eşdeğer değildir. Şehir ölçeğindeki 7 güzergâhta üç temel rota araması için CSR toplamı A* toplamından yaklaşık 5,10 kat daha hızlıdır; kısa sorgularda A* daha hızlı olabilir. Ölçümler tek çalıştırmaya ve donanıma bağlıdır; arayüz gecikmesi dahil değildir. [Algoritmalar](docs/nihai_kabul/algoritmalar.csv) · [Performans](docs/nihai_kabul/performans.csv).

SoC testinde yetersiz rezerv senaryosu beklenen şekilde elenmiş, sentetik zorunlu şarj başarılı olmuş ve gerçek OSM adayı için iki bacaklı plan doğrulanmıştır. Son örnekte doğrudan yol da uygundur; saha doğrulaması veya zorunlu gerçek şarj başarısı anlamına gelmez. [SoC sonuçları](docs/nihai_kabul/soc.csv) · [Şarj planı](docs/nihai_kabul/sarj_planlari.csv).

## Test ve yeniden üretim

```powershell
python -m pytest -q
python -u scripts\p4_1_nihai_kabul.py
```

Nihai kabul yerel İstanbul ve Kadıköy grafları ile İstanbul şarj CSV'sini gerektirir. Her koşu yeni bir rapor ZIP'i üretir. Kaynak dosya SHA-256 özetleri ve çalıştırma ortamı, kabul JSON'unda kayıtlıdır. Veriler yeniden indirilirse OSM güncellemeleri nedeniyle sonuçlar değişebilir. İstanbul tam Bellman-Ford karşılaştırması varsayılan koşunun parçası değildir; isteğe bağlı ayrı CLI seçeneği uzun sürebilir.

## Proje yapısı

```text
src/evroute/          Enerji modeli, graf, algoritmalar, SoC ve şarj modülleri
scripts/             Veri hazırlama, pilot arayüz, deney ve kabul komutları
tests/               Sentetik, regresyon ve entegrasyon testleri
data/raw/            Ham OSM, DEM ve kaynak kayıtları
data/processed/      İşlenmiş enerji grafları (yerel)
data/charging/       OSM şarj istasyonu anlık veri kopyaları
reports/             Yerel deney çıktıları
docs/nihai_kabul/     Sürümle saklanan küçük nihai kabul tabloları
```

Büyük ham ve işlenmiş veri dosyalarını Git'e eklemek yerine güvenli yerel yedekte tutun. Kaynak kayıtlarını, kabul sonuçlarını ve üretim betiklerini koruyun. Pickle graf dosyalarını yalnızca güvenilir kaynaktan yükleyin.

## Veri kaynakları

- [OpenStreetMap](https://www.openstreetmap.org/copyright) — © OpenStreetMap katkıda bulunanları; yol ağı ve şarj adayları.
- [Copernicus DEM GLO-30](https://copernicus-dem-30m.s3.amazonaws.com/) — yükseklik verisi; karo kaynak ve dosya özetleri veri hazırlığında kayıt altına alınır.
- [Tesla Model Y Türkiye](https://www.tesla.com/tr_TR/modely) — proje katalog kaydı (22.12.2026).
- [Togg T10X 2025 AB katalogu](https://trumore-cdn.togg.cloud/eu_catalog/T10X_eu_catalog_de.pdf#page=27) — teknik tablo, s. 27–28.

Verilerin yeniden dağıtımı söz konusu olduğunda ilgili kaynakların güncel atıf ve lisans metinleri ayrıca uygulanmalıdır. Bu depo için lisans seçimi proje sahibine aittir.

## Modelin sınırları

- Gerçek yol ağı kullanılmıştır; tahminler gerçek araç ölçümü, canlı trafik veya sahada doğrulanmış navigasyon değildir.
- Hızların bir bölümü OSM etiketlerinden, kalanları yol tipi tablosundan gelir. Trafik ve kavşak modeli deneysel senaryodur.
- DEM kaynaklı yüksek eğimler bulunabilir: kabul grafında %25 üzeri eğime sahip 2.201 kenar, maksimum mutlak eğim %47,609. Bunlar fiziksel yol eğiminin saha kanıtı değildir.
- SoC düğüm sonunda denetlenir; tam kenar içi garanti veya kalibre edilmiş batarya modeli yoktur.
- Şehir ölçeğinde dengeli rota sınırlı aday kümesine dayanır. Arama limitleri ve veri eksikleri açıkça raporlanır.
- Şarj adayı gerçek giriş, erişim, güç, soket uyumu ya da müsaitlik garantisi taşımaz.
- Adalar gibi bağlantısız bileşenlerde ana kara sürüş bağlantısı varsayılmaz.

**Akademik prototip:** gerçek sürüşte veya güvenlik açısından kritik kararlar için tek başına kullanılmamalıdır.
