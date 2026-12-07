# EV-EcoRouting Streamlit Pilot v0.1

Bu sürüm **yalnızca kullanıcı arayüzünü iyileştirir**. `src/evroute/pilot_servis.py`, enerji modeli, rota motoru, `.pkl` grafları, P0.5 deneyleri veya belgelenmiş karar kuralları değiştirilmez.

## Kurulum

`EV_EcoRouting_Streamlit_Pilot_v0_1.zip` dosyasını proje ana dizinine kopyala.

```powershell
Expand-Archive -Path ".\EV_EcoRouting_Streamlit_Pilot_v0_1.zip" -DestinationPath "." -Force
python -m pytest -q tests\test_pilot_servis.py tests\test_pilot_gorseller.py
python -m streamlit run scripts\pilot_uygulama.py
```

Üç hazır Üsküdar enerji grafı (`uskudar_enerji_dem0.pkl`, `dem30.pkl`, `dem45.pkl`) ve OSM ham GraphML dosyası gerekir. OSM harita altlığı için internet; rota hesaplaması için internet gerekmez.

## Yenilikler

- 3 rota için bağımsız **Folium FeatureGroup** katmanı ve haritanın sağ üstünde aç/kapat. En kısa rota **gri kesikli**. Solda odak rota seçimi.
- Üç rotayı **tek grafikte karşılaştıran**, eksenleri birimli yükseklik ve kümülatif net Wh grafikleri. Her rota kendi gerçek mesafe noktalarıyla gösterilir.
- Üstte dört özet kart; aynı graf/model içinde net Wh farkı ve hızlı rotaya kıyasla ek süre; koşullu yüzde ayrı açıklanır.
- Karşılaştırma tablosuna net kWh ve CSV indirme eklendi.
- DEM duyarlılığında üç varyantın her birinde ayrı en iyi rota, yapısal min–maks Wh farkı ve yönlü kenar örtüşmesi. **İstatistiksel güven aralığı değildir.**
- BF doğrulaması ayrı sekmede; kullanılan seçimle eşleşen sonucu tutar ve J/Wh maliyetlerini gösterir.
- Hesaplanan rotalar önbelleğe alınır; harita görünürlüğü değişince A* tekrar koşmaz. `st.cache_data` ve `st.cache_resource` yalnızca yerel uygulama kapsamındadır.

## Sunumda kontrol

1. `Doğu → Batı`, `σ30`, **Üç rotayı hesapla**.
2. Haritada üstteki katman listesinden sadece **en kısa**yı görünür tutup kesikli gri çizgiyi kontrol et.
3. Grafikler sekmesinde her iki grafikte **mesafe (km)** ve **enerji (Wh) / yükseklik (m)** etiketlerini göster.
4. DEM sekmesinde üç varyantı karşılaştır; bunun güven aralığı olmadığını söyle.
5. Algoritma doğrulama sekmesinde BF düğmesine bas; optimum maliyet eşleşmeli.
6. **Karşılaştırma CSV indir** ile gerçek örnek çıktısını kaydet.

## Bilimsel sınırlamalar

Model A/uç-nokta, TOPLAMSAL. Başlangıç SoC ve batarya doyumu optimizasyonda kullanılmaz. Hızlar büyük oranda yol sınıfı tablosuna dayanır, gerçek trafik değildir. Copernicus DSM yol merkez kotu değildir. Pilot rota tasarrufları gerçek ölçüm değildir; BF yalnızca tanımlanan graf maliyetinin optimumunu doğrular. Profil modeli P0.5 sonuçları sonrasında ayrıca değerlendirilir.

### Hata durumda geri alma

`git` üzerinden önceki commit'e dönmeden de, eski sürümün **yalnızca** `scripts/pilot_uygulama.py` dosyasını geri getirmen yeterlidir. Yeni `pilot_gorseller.py` ve testi başka modülleri değiştirmediğinden silinmese de mevcut rota davranışı etkilenmez.
