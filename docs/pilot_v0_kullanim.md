# EV-EcoRouting Pilot v0 — Kullanım ve Sınırlar

Bu ilk GUI yalnızca Üsküdar'daki önceden oluşturulmuş enerji graflarını kullanır.
Yöntem: **TOPLAMSAL**, uç-nokta enerji, referans araç. Ne gerçek tüketim doğrulaması, ne SoC optimizasyonu ne de şarj durağı planlaması içerir.

## Girdiler

- `data/processed/uskudar_enerji_dem0.pkl`
- `data/processed/uskudar_enerji_dem30.pkl`
- `data/processed/uskudar_enerji_dem45.pkl`
- `data/raw/uskudar_yol_agi.graphml`

Eksikse `python scripts/gercek_enerji_grafi_olustur.py --ad uskudar` çalıştırılır.

## Çalıştırma

1. `python -m pytest -q tests/test_pilot_servis.py`
2. `python -m pytest -q`
3. `python -m streamlit run scripts/pilot_uygulama.py`

Harita altlığı (OpenStreetMap) için internet gerekir. Ağ hesabı yereldir.

## Pilot ekranı

- Güçlü bağlı bileşendeki gerçek graf düğümlerinden 6 örnek başlangıç-hedef çifti
- Koordinatla başlangıç ve hedef seçimi (UTM KD-tree ile en yakın düğüm)
- En hızlı (kırmızı), en kısa (gri), en ekonomik (yeşil) rota
- Yol geometrisi varsa OSM WKT, yoksa düz kenar; gerçek eğriyi uydurmaz
- Mesafe, süre, model Wh/kWh, Wh/km, çıkış/iniş, negatif enerji kenarı
- Yükseklik profili ve kümülatif net enerji grafiği
- 3 DEM varyantının kendi optimumlarına göre enerji/tasarruf duyarlılık tablosu
- Düğmeye basınca Bellman-Ford karşılaştırması

Belirsizlik aralığı **istatistiksel güven aralığı değildir**. Üç DEM'de enerji değerlerinin farklılığı yapısal duyarlılığı gösterir. Yol başlangıç-hedef çifti yönlü ağın en büyük güçlü bağlı bileşeninden seçilir.

## Sunumdan önce önerilen duman testi

Ağ açıldığında örnek 1, örnek 2 seç ve her biri için rota ve grafiklerin çizildiğini kontrol et. BF doğrulamasını bir kez çalıştır ve sonucu kaydet. Bağlantı kesilirse Folium OSM altlığı görünmeyebilir; ağın graf verileri ve önceden alınmış ekran görüntüleri yedekte kalır.

## Teknik sınırlamalar

- Uygulamada yüzde tasarruf yalnızca enerji paydası yeterince büyükse gösterilir.
- Enerji eksi olabilir; fiziksel SoC doyma etkisi optimize edilmez.
- DEM işleme sigma değerleri gerçek hata olarak tanımlanmaz.
- Trafik, yol kesit içi hız değişimi ve sinyal bekleme süreleri yoktur.
- P0.5 ana model seçimi tamamlanmadan pilotta uç-nokta enerjisi kullanılır.
- Folium `st_folium` yalnızca görsel; haritaya tıklama ile düğüm seçimi v1'de planlıdır.
