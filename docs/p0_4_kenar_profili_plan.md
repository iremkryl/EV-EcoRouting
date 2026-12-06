# P0.4 — Kenar içi profil ablasyonu (önceden belirlenmiş karar)

## Soru
Sadeleştirilmiş OSMnx yol kenarlarında yalnızca iki uçtan hesaplanan enerji,
yolun içindeki gerçek iniş-çıkışları kaçırıyor mu? Fark rota seçimlerini değiştiriyor mu?

## Girdiler
`data/raw/{ilce}_yol_agi.graphml` (orijinal geometriler, hiçbir değişiklik yapılmaz),
`data/processed/{ilce}_enerji_dem0.pkl` ve `...dem30.pkl`, Copernicus GLO-30
karoları (mevcut D5a veri hattı).

- İşlenmiş graf `geometry` saklamadığı için ham GraphML'den `(u,v)` ve
  **seçilen uzunluk** eşleştirilir. Eşleşmeyen/geometrisiz kenarlarda düz çizgi
  fallback sayılır; raporda geometri kapsamı açıkça belirtilir.
- Yol boyunca EPSG:32635 metre koordinatında yaklaşık `<=20 m` aralıkla
  DEM örneklenir. Her alt-parçanın uzunluğu, OSM'nin seçilmiş toplam uzunluğuna
  orantılı dağıtılır; kenarın uç yükseklikleri grafınkiyle birebir eşit kalır.
- `E_profil=sum(kenar_enerjisi(L_i, dh_i, hiz))`. Teoremin sonucu:
  `sum(E_i-m*g*dh_i)=E_profil-m*g*(h(v)-h(u)) >= -1e-6 J`.
- Aynı OD için iki arama: uç-nokta grafıyla eko rota, profil grafıyla eko rota.
  Profil modeli altındaki karşılaştırmalar gerçek ölçüme göre **doğruluk değil**,
  iki modelin birbirinden farklılığını gösterir.
- Ana enerji farkı ölçütü:
  `abs(E_profil(P_uc)-E_uc(P_uc)) / D_duz(P_uc)`; P90 ayrıca raporlanır.
  Karar: medyan fark `<1%` **ve** rota değişimi `<2%` ise uç model
  korunur, aksi halde profil önerilir.
- Bir rotadan geçen köprü/tüneller ayrı `ozel_yol_icerme_payi` ve
  `ozel_yol_haric` alt grubu olarak raporlanır. DEM, yer altı tünellerinin
  veya köprü tabliyesinin gerçek yükseklik profilini vermez.

## Uyarılar
- Bu sonuçlar **TOPLAMSAL**, SoC'den bağımsız ve referans araç varsayımıyla.
- Sigma0/30 birer duyarlılık varyantıdır; gerçek en iyi sigma seçilmiyor.
- Üsküdar ve Kadıköy için 100 OD × iki DEM varyantı; istenirse dört ilçe
  için önce `gercek_enerji_grafi_olustur.py` ile enerji grafları üretilebilir.
- Ölçüm: yol yüksekliği ölçümü değil, iki DEM tabanlı model karşılaştırmasıdır.
- Geometri eşleştirme/fallback uzunluk payı yüksekse P0.4 kararı önce veri kalitesi
  incelemesiyle gözden geçirilmeli; fallback ile güvenilirlik iddiası kurulmaz.
