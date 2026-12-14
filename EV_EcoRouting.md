# EV-EcoRouting — Sunum Konuşmacı Notları

Toplam 51 slayt · ilk 30 ana anlatım; devamında teknik ekler ve tüm dosya envanteri.
Sunumdaki deney değerleri proje CSV/JSON ve kullanıcının ekran görüntülerinden alınmıştır.

## 1. Kapak

Sunumu, en kısa veya en hızlı rotanın her zaman en az enerji tüketen rota olmadığı problemiyle aç. Proje mevcut haliyle gerçek yol ağını alıyor, yükselti ve araç fiziği ile kenar maliyetleri hesaplıyor, sonra en kısa/en hızlı/en ekonomik rotaları karşılaştırıyor. Kritik bilimsel katkı yalnızca bir harita üretmek değil: negatif enerji kenarları altında rota algoritmasının doğru çalışmasını göstermek ve DEM belirsizliğinin seçilen güzergâhı ne kadar değiştirdiğini araştırmak. Bu bir prototiptir; gerçek araç tüketimi henüz ölçülmedi.

## 2. Bir yol, üç farklı “en iyi” tanımı

Önce klasik navigasyonun çoğunlukla mesafe ve yolculuk süresine odaklandığını açıkla. Elektrikli araç açısından üçüncü amaç batarya enerjisidir. Bir rotanın daha kısa olması, çok dik yokuşlar içeriyorsa onu enerji açısından daha iyi yapmaz. En hızlı rota yüksek hızdan ötürü aerodinamik kayıpları artırabilir. Burada “en ekonomik” terimini modelde hesaplanan net batarya enerjisi minimumu olarak kullanıyoruz, para/tarife maliyeti olarak değil. Üç rota yalnızca seçili başlangıç ve hedefe ve mevcut hız/yükseklik varsayımlarına göre kıyaslanır.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/rota_motoru.py · RotaMotoru.en_hizli / en_kisa / en_ekonomik
Çalıştıran script: scripts/pilot_uygulama.py
Nasıl işliyor: Her rota aynı OD ile farklı kenar ağırlığını minimize eder. RotaMotoru içindeki üç ayrı metodu göster.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 3. Somut örnek: Üsküdar’da aynı hedefe üç rota

Bu sayıların her biri kullanıcının pilot uygulama ekran görüntüsünden alınmıştır. En kısa rota ile en ekonomik rota farklıdır. En hızlı 653,25 Wh iken ekonomik 540,84 Wh; fark yaklaşık 112,4 Wh eder. Yüzde fark hızlı rotaya göre yaklaşık %17,21 olarak hesaplanır. Ekonomik rota 2,99 dakika daha uzundur. Bu kesinlikle gerçek araç üzerinde ölçülmüş %17 tasarruf değildir; hızlar büyük ölçüde yol sınıfı varsayımlarına ve kullanılan DEM seçimine bağlıdır. Ekran görüntüsünü canlı göstereceğimiz yere not al: Üsküdar Doğu→Batı, σ30, üç rota açık.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/pilot_servis.py · rota_hesapla
Çalıştıran script: scripts/pilot_uygulama.py
Nasıl işliyor: Üç rota için uzunluk/süre/Wh değerleri modelin sonucu; canlı arayüzden aynı senaryoyu göster.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 4. Sistem nasıl çalışıyor?

Sistemi tek bir algoritmadan ibaret göstermeyelim. Birinci katman OpenStreetMap yollarını OSMnx ile indirir, yönlü ağ üretir. İkinci katman gerçek DEM karolarını okuyarak düğümlerin kotlarını eşleştirir. Üçüncü katman her yol kenarına uzunluk, hız, seyahat süresi ve fizik modelinden net enerji ekler. Dördüncü katmanda en kısa ve en hızlı yol pozitif metriklerle, en ekonomik yol ise negatif kenarları güvenli biçimde ele alan potansiyelli A* ile hesaplanır. En üstte Streamlit/Folium kullanıcıya rotaları ve grafiklerini gösterir. Konuların hepsini sunumun ilerleyen kısmında açacağız. Canlı VS Code gösterimi için osm_yol_agi_indir.py, graf_yukseklik_ekle.py, enerji_modeli.py, yol_algoritmalari.py, pilot_uygulama.py dosyalarını sıralamak yeterli.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/graf_hazirlama.py → enerji_grafi.py → rota_motoru.py
Çalıştıran script: scripts/osm_yol_agi_indir.py → graf_yukseklik_ekle.py → gercek_enerji_grafi_olustur.py
Nasıl işliyor: Veri akışını dosya girişi → düğüm kotu → her kenara enerji → rota olarak açıkla.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 5. Neden bu dört ilçe?

İlçe seçimimiz bilimsel örneklem çeşitliliği ve yönetilebilir başlangıç kapsamı için. Üsküdar daha engebeli; Kadıköy daha düz ve DEM gürültüsünün oransal etkisini görmek için karşılaştırma zemini sunuyor. Beşiktaş ve Kartal farklı topoğrafik ve yol ağı örüntüleriyle ilk coğrafi kapsama girdi. Tablodaki düğüm ve kenar sayıları başlangıç OSM kayıtlarına ait; sonraki enerji grafında bazı paralel, döngü ve sıfır uzunluklu kenarlar ayıklandığı için Üsküdar 14.626, Kadıköy 6.440 kenara iniyor. Bunları karıştırmayalım. İstanbul geneli henüz hazır değil. İleride bütünleşik yönlü ağ, daha fazla DEM kapsaması, kaynak/varış örnekleme ve performans benchmarkları gerekecek.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/osm_analizi.py / graf_hazirlama.py
Çalıştıran script: scripts/osm_yol_agi_indir.py
Nasıl işliyor: GraphML ağları karşılaştır. Sayıların ham ağ mı, temizlenmiş DiGraph mı olduğuna dikkat et.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 6. Bataryadan tekerleğe: enerji akışı

Bataryadaki enerji güç elektroniği ve motor üzerinden tekerleğe gider. Pozitif tekerlek enerjisi talebinde verim %100 olmadığı için bataryadan daha fazla enerji çekilir: Eteker/ηd. İniş sırasında araçta frenleme gerektiren negatif tekerlek enerjisi doğarsa motor jeneratör gibi çalışır; kaybın tamamı bataryaya dönmez, yaklaşık ηr ile çarpılır. Gerçek sistemde batarya sıcaklığı, şarj seviyesi, güç limiti, hız ve sürüş kontrolü önemli; pilot bunları sabit verimlerle sadeleştiriyor. Bu nedenle rejeneratif frenlemeyi doğrudan ve koşulsuz enerji kazancı olarak tanımlamıyoruz.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/enerji_modeli.py · AracParametreleri
Çalıştıran script: scripts/oyuncak_demo.py
Nasıl işliyor: Tahrik ve rejenerasyon veriminin ayrı olduğunu araç parametrelerinde göster.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 7. L1 enerji modeli: dört fiziksel bileşen

DÜZELTİLEN NOTASYON: E₍teker₎, E₍bat₎, E₍aux₎ alt indisleri Microsoft PowerPoint düzenlenebilir rich text olarak yazıldı. Alt indisler çarpma değildir. 
E_yuvarlanma=m·g·Crr·L, E_hava=(1/2)·ρ·CdA·v²·s, E_yer=m·g·Δh; L yatay kenar uzunluğu, s=√(L²+Δh²) gerçek yol mesafesi, v hız (m/s). E_teker=bu üç terimin toplamı. E_aux=P_aux·s/v. E_teker≥0 iken tahrik kaybı nedeniyle E_bat=E_teker/η_d+E_aux; E_teker<0 iken geri kazanımda E_bat=η_r E_teker+E_aux. Negatif tekerlek enerjisi, yardımcı güç yüzünden net batarya enerjisinin her zaman negatif olduğu anlamına gelmez. İşlem tamamen src/evroute/enerji_modeli.py içinde kenar_enerjisi fonksiyonunda: yuvarlanma=..., aero=..., yercekimi=..., tekerlek=..., sure=..., yardimci=..., if tekerlek>=0: batarya=... else: batarya=... . Birimler J ve s; 1 Wh=3.600 J. Sunumda formülün içindeki dört terimi kodun aynı adlı değişkenleriyle yan yana açıkla. 

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/enerji_modeli.py · kenar_enerjisi / kirilma_egimi
Çalıştıran script: scripts/oyuncak_demo.py
Nasıl işliyor: kenar_enerjisi fonksiyonunda yuvarlanma, aero, yerçekimi, tekerlek ve batarya değişkenlerini sırayla göster.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 8. Yokuş aşağı gitmek ne zaman enerji kazandırır?

ÖNCEKİ GRAFİKTEKİ HATA: İki çizgi soldan sağa yükseldiği için iniş şeması doğru değildi. Şimdi soldan sağa gidildiğinde her iki yolun yüksekliği azalıyor; hafif iniş az, dik iniş çok düşüyor. Üçüncü bir şart olarak iki çizginin birbirine eşit olması amaçlanmıyor. Aynı olduklarını göstermeye çalışmıyoruz. Yatay kesik çizgiler yalnızca eğim referansı/hizadır. Fizik: Δh<0; E_teker=E_yuvarlanma+E_hava+mgΔh. Hafif inişte yerçekimi kazancı dirençleri karşılayamaz: E_teker>0 ve tekerlek için hâlâ enerji gerekir. Dik inişte E_teker<0 olur ve rejenerasyon olabilir. E_teker=0 eşiği 50 km/sa varsayımsal referans araçta yaklaşık −%1,42'dir. Bu tekerlek eşiğidir: E_bat=E_aux sıfır değildir. Kod: src/evroute/enerji_modeli.py::kirilma_egimi ve kenar_enerjisi; test: tests/test_enerji_modeli.py::test_kirilma_egimi_tekerlek_enerjisini_sifirlar, ::test_hafif_inis_tuketim_surer, ::test_dik_inis_negatif_maliyet. Kullanıcıya 'İnişte her zaman batarya dolar' dememeliyiz.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/enerji_modeli.py · kirilma_egimi / kenar_enerjisi
Çalıştıran script: scripts/oyuncak_demo.py
Nasıl işliyor: kirilma_egimi tekerlek enerji eşiğini bulur; yardımcı güç varsa batarya enerji eşiği farklıdır.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 9. SoC: toplam enerji ile uygulanabilir yol farklıdır

SoC = State of Charge, batarya doluluk oranı. Hesaplamada c kenar enerjisi (negatif olabilir), B kapasite. Enerji cinsinden b’=min(b−c,B) ve b’≥bmin gibi koşullar ortaya çıkar. Sentetik oyuncak örneğimizde %100 başlangıçta iniş→düz→çıkış sonrası varış %99,214 iken çıkış→düz→iniş sıralaması %99,506; ilkinin yaklaşık 0,1458 kWh geri kazanım fırsatı dolu bataryada kayboluyor. %60 başlangıçta her iki sıra için %59,506 elde edilmişti. Aynı kenar enerji toplamları farklı SoC sonucuna yol açar. Şu an arayüzdeki güzergâh optimizasyonu bu kısıtı içermez. Sentetik SoC algoritması test edilmiş fakat canlı pilotla entegre edilmemiştir.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/soc_simulasyonu.py · yol_soc_simulasyonu
Çalıştıran script: scripts/oyuncak_demo.py
Nasıl işliyor: Simülasyon doygunluk/kayıp gösterir. src/evroute/soc_kisitli_yol.py ayrı sentetik aramadır; Streamlit pilotunda kullanılmaz.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 10. Sokak haritası bilgisayarın anlayacağı grafa dönüşür

Graph G=(V,E): düğümler V, kenarlar E. OSMnx başlangıçta MultiDiGraph sağlar; aynı düğüm çifti arasında birden çok kenar bulunabilir. Örnekte S başlangıç, T hedef. A ve B alternatif geçiş düğümleri. Yönlü kenar A→B varsa B→A zorunlu değildir. Sokakların kesişmesi her zaman aynı seviyede bağlantı anlamına gelmez: viyadük ve tünel kavşak sanılmamalıdır. Sadeleştirme ara şekil noktalarını birleştirirken gerçek kavşak bağlarını korur. Kapsam içindeki bazı algoritmalar için MultiDiGraph kontrollü şekilde DiGraph’a dönüştürülüyor; paralel kenar kaybı ayrıca denetlendi. Aynı graf farklı ağırlıklarla farklı optimum yollar doğurur.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/graf_hazirlama.py · cokluyu_tekle
Çalıştıran script: scripts/osm_yol_agi_indir.py
Nasıl işliyor: OSMnx çoklu yönlü grafından analize uygun DiGraph. Tek yön ve paralel kenar ayrımını açıklayın.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 11. OSMnx: yol ağından işlenmiş grafa

İlk komutlardan biri python scripts\\osm_yol_agi_indir.py --place "Üsküdar, Istanbul, Turkey" oldu. Overpass yanıtı büyük olduğundan indirme bazen uzun sürer; sunum esnasında tekrar indirmeyeceğiz. Sonuç GraphML dosyası data/raw altında tutuldu. Örneğin Üsküdar grafı 5.696 düğüm ve 14.682 yönlü kenarla kaydedilmişti. Yol uzunlukları OSMnx tarafından hesaplanır; ham OSM maxspeed etiketleri çok eksik olduğu için sonraki aşamada yol sınıflarına dayalı hız varsayımları gerekmiştir. OSMnx’in ham koordinatları coğrafidir (boylam/enlem), metre cinsinden mesafe ve A* heuristiği için projeksiyon kullanıyoruz. Düğüm/kenar geometri değişirse deneylerin kaynak izlerini tutmak önemlidir.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/osm_analizi.py / graf_hazirlama.py
Çalıştıran script: scripts/osm_yol_agi_indir.py
Nasıl işliyor: Graf kaydı, projeksiyon ve kenar temizleme basamaklarını yerel koddan aç; yeni indirme başlatma.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 12. Düğümlere yükseklik, kenarlara eğim ve enerji

Yükseklik bir düğüm niteliği olarak tutularak enerji teoremiyle tutarlılık sağlanır. Bir kenar u→v için Δh=h(v)−h(u). Basit eğim tanımı g=Δh/L; L yolun yatay/harita mesafesi yaklaşıklığıdır. Sadeleştirilmiş kenar çok uzun olabilir, bu nedenle sadece uç yükseklikleriyle gerçek kenar içi iniş-çıkışları kaçırma riski var: P0.4 ve P0.5 bunu inceliyor. Düğüm yansıtmaları için Copernicus DEM okundu ve UTM’ye projeksiyon yapıldı. VS Code: scripts/graf_yukseklik_ekle.py, src/evroute/enerji_modeli.py ve scripts/gercek_enerji_grafi_olustur.py. Ham graf ve işlenmiş enerji grafı arasındaki ayrımı vurgula.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/graf_hazirlama.py · yukseklik_ekle / egim_ekle
Çalıştıran script: scripts/graf_yukseklik_ekle.py
Nasıl işliyor: Düğüme kot; komşu düğüm farkından dh ve grade; src/evroute/enerji_grafi.py batarya_j/sure_s yazar.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 13. DEM ≠ yol kotunun kesin ölçümü

DEM “sayısal yükseklik modeli”nin genel adıdır; DTM çıplak araziyi, DSM yüzey üzerindeki bina/ağaç gibi objeleri de temsil edebilir. Copernicus GLO-30 bir DSM ürünüdür, SRTM radar kaynaklı yüzey yüksekliğini temsil eder. İki ürün yaklaşık 1 yay-saniyesi aralıkta örneklenir; İstanbul enleminde enlem ve boylam piksellerinin metre karşılığı eşit değildir. Copernicus EGM2008, SRTM EGM96 düşey referansını kullanır. Çalışmamızda yükseklik farkı karşılaştırmasından önce düşey datum dönüşümü yapılmadı; bu nedenle iki kaynak arasındaki RMSE gerçek doğruluk hatası değildir. Bina çatısı ve yol yüzeyi karışabilir. Resmî ürün kaynakları: dataspace.copernicus.eu ve usgs.gov (sunum sonundaki kaynakça).

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/dem_karolari.py / dem_ornekleme.py
Çalıştıran script: scripts/dem_indir.py / d5d_dem_karsilastir.py
Nasıl işliyor: DEM karoları ve interpolasyon; SRTM–Copernicus düşey datum karşılaştırması gerçek hata ölçümü değildir.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 14. Gerçek veri: yükseklikler ve eğim dağılımı

Bu görüntüler projemizin gerçek D3 raporlarından. Sol taraf her ilçe grafının düğüm yüksekliklerini, sağ taraf mutlak eğim histogramını gösteriyor. Üsküdar 5.696 düğüm 14.626 işlenmiş kenar, Kadıköy 3.104 düğüm ve 6.440 işlenmiş kenar içerir. Üsküdar yükseklik aralığı yaklaşık 0–256 m, Kadıköy yaklaşık 0–81 m. Fakat ham veride %35–53 gibi olağandışı uç eğimler görülüyor. Bunların gerçek asfalt yokuşları olduğunu varsaymamalıyız; kısa kenarlarda yükseklik yüzeyi ve piksel çözünürlüğü sorunlu olabilir. “Şekil bir harita gibi güzel görünüyor” doğruluk garantisi vermez; kalite analizi bunun için yapıldı.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/kalite_analizi.py · uc_egim_anatomisi
Çalıştıran script: scripts/kalite_analizi_calistir.py
Nasıl işliyor: Kısa kenarlar ve yüksek uç eğimleri. Var olan PNG ve raporları göster; uzun DEM işi çalıştırma.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 15. Veri temizliği: daha düzgün her zaman daha doğru değildir

D5c sentetik, gürültüsüz sinüzoidal kısa rampalar üzerinde yapılan bir koruma deneyi. Grafikte yumuşatma ölçeği arttıkça farklı dalga boylarının genliği ne kadar korunuyor gösteriliyor. 60–100 m gibi kısa rampa bileşenleri güçlü Gauss yumuşatmayla neredeyse tamamen bastırılır. 200–400 m özellikler daha fazla kalır. Piksellerin örnekleme etkisi ayrıca var. Gerçek DEM’de hem gürültü hem gerçek kısa yokuşlar mevcut olabilir; filtre bunları otomatik olarak ayıramaz. Projede ham/σ30/σ45 gibi varyantları karşılaştırmamız bu belirsizlik yüzünden. Burada gösterilen deney gerçek yol kesitinin fiziksel ölçümü değil, bilinen sentetik rampaya verilen sistem yanıtıdır.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/rampa_koruma.py
Çalıştıran script: scripts/rampa_koruma_deneyi.py
Nasıl işliyor: Çoklu dalga boylarında filtre sonrası rampa genliği; kaybolan fiziksel detayın etkisi.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 16. Üç algoritma, farklı doğruluk şartları

Dijkstra düğümlerin en iyi mesafesini kesinleştirdiğinde daha sonra negatif kenardan daha ucuz yol gelebileceğini hesaba katmaz. Bellman–Ford negatif ağırlıklı kenarlarda optimum referans verir fakat negatif çevrimde en kısa yol tanımsızlaşır. A* düz Dijkstra’ya ek olarak hedefe kalan maliyet için sezgisel alt sınır kullanır. Kapalı-küme sürümünde tutarlı sezgisel kullanılmalıdır. Biz enerji kenarlarındaki olası negatif değerleri potansiyel yöntemiyle negatif olmayan indirgenmiş ağırlıklara çevirerek A* kullanıyoruz. Buradaki 'potansiyelli' ifadesi genel Johnson algoritmasındaki sanal kaynak potansiyeliyle karıştırılmasın: fizik modelinden doğrudan π(v)=mgh(v) bulunabiliyor.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/yol_algoritmalari.py · dijkstra / bellman_ford / astar
Çalıştıran script: scripts/algoritma_demo.py
Nasıl işliyor: Tüm algoritmalar tek grafı farklı koşullarla çözer. Negatif enerji kenarında düz Dijkstra garantisiz.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 17. Negatif kenar neden normal Dijkstra’yı yanıltır?

Bu örnek scripts/algoritma_demo.py raporunda ve Aşama C notlarında açıkça var: S→A=2, S→B=3, B→A=−2, A→T=1,5. S→A→T=3,5. Oysa S→B→A→T=3−2+1,5=2,5. Normal Dijkstra A’yı erken kesinleştirip B üzerinden gelen daha iyi maliyeti kaçırabilir. Bellman-Ford 2,5 bulur. Potansiyelli Dijkstra da güvenli indirgenmiş ağırlıklarla 2,5 bulur. Bu küçük grafı çizerek algoritma fikrini öğret; gerçek Üsküdar 5.696 düğümlüdür. VS Code’da scripts/algoritma_demo.py üzerinden gerçek çıktının ilk bölümünü göster.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/yol_algoritmalari.py · dijkstra / bellman_ford
Çalıştıran script: scripts/algoritma_demo.py
Nasıl işliyor: S–A, S–B, B–A ve A–T kenar maliyetlerini küçük grafikle birlikte göster.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 18. Potansiyel dönüşümüyle enerji-optimal A*

Matematiği açıkça anlat: π(v)=mgh(v). c’(u,v)=c(u,v)+π(u)−π(v)=c(u,v)−mgΔh. Yol boyunca potansiyel terimleri teleskopik toplanır; her ara düğümün + ve − değeri birbirini siler. Bu yüzden belirli s,t için indirgenmiş toplam maliyet ile orijinal toplam maliyet arasındaki fark sabittir: π(s)−π(t), argmin yol değişmez. Fizik modelinde ηd 0<ηd≤1, ηr 0≤ηr≤1 ve kayıp bileşenleri pozitifse c’ negatif değildir. Bu ayrıca negatif toplam maliyetli çevrim olamayacağını gösterir (çevrimde π farkı sıfır). Not: Bu matematiksel güvence toplamsal sabit-verimli model içindir; batarya kapasitesi doyumu ve ayrı SoC optimizasyonunu kapsamaz. VS Code: src/evroute/yol_algoritmalari.py, potansiyel/indirgenmiş ağırlık/A* işlevleri; gerçek isimleri çalıştırdığın kodda Ctrl+F ile doğrula.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/yol_algoritmalari.py · yukseklik_potansiyeli / potansiyelle_astar
Çalıştıran script: scripts/gercek_graf_dogrulama.py
Nasıl işliyor: Eğime dayalı potansiyel ve indirgenmiş ağırlıklar; A* çıktı maliyetinin BF ile eşitliği.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 19. Geliştirme çizgisi: altyapıdan doğrulanmış pilota

Kronoloji bir yöntem zinciridir. Önce grafik verisi ve yazılım kurulumu, sonra enerji modeli; ardından algoritmaların sentetik karşı örneklerle doğru ve yanlış durumları; sonrasında gerçek DEM verisi ve kalite testleri. D5 aşamalarında algoritma gerçek graf üzerinde Bellman-Ford ile karşılaştırıldı, yükseklik gürültüsü ve rampa filtre etkisi test edildi, SRTM ile çapraz kaynak karşılaştırması yapıldı. P0 aşamalarında karar kuralları ve profil modelinin sentetik-ikiz doğrulaması araştırıldı. En son Streamlit pilotu eklendi. Hocaya 'her basamağı tamamladıktan sonra bir sonraki basamağa geçtik' demek anlamlıdır. Ancak E1 büyük ölçekli İstanbul deneyleri ve gerçek araç kalibrasyonu henüz başlamadı.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/sentetik_ikiz.py / kenar_profili.py / p0_5_profil.py
Çalıştıran script: scripts/sentetik_ikiz_deneyi.py → p0_4_kenar_profil_ablasyonu.py → p0_5_ikiz_deneyi.py
Nasıl işliyor: Araştırma sorusu ve doğrulama aşamaları sırasını kronolojik anlat.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 20. D5a: gerçek graf üzerinde optimum doğrulaması

Gerçek graf D5a: Üsküdar σ0 ve σ45, Kadıköy σ0 ve σ45 varyantlarında her biri 100 OD çifti, toplam 400 sorgu. Potansiyelli A* ve Bellman-Ford enerji maliyetleri 400/400 örnekte eşit; ayrıca rota graf üzerinde geçerli mi ve hesaplanan maliyetle rapor edilen maliyet tutuyor mu kontrol edildi. Bu ciddi algoritma doğrulamasıdır. Kontrolsüz Dijkstra yanlış sayıları 81,77,39,26; toplam 223/400. Buradan ‘her graf ve her model için kesin %55,8 hata’ gibi genelleme yapma. Sadece test ettiğimiz OD ve varsayımlarda sonuç böyle. Bu durum negatif enerjili kenarları yok saymanın neden tehlikeli olduğunu gösterir. Doğru algoritma sonucunun fiziksel modelin gerçek otomobilde de doğru olduğu anlamına gelmediğini ayrıca vurgula. Canlı sonuç için önceden kaydedilmiş reports/d5a_oracle_* dosyalarını aç, yeniden çalıştırmak zorunda değilsin.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/oracle_dogrulama.py · oracle_dogrulama
Çalıştıran script: scripts/gercek_graf_dogrulama.py
Nasıl işliyor: A* sonuç yolunun maliyeti yeniden toplanır ve Bellman-Ford optimumuyla karşılaştırılır.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 21. D5b–D5c: DEM gürültüsü ile rampayı koruma dengesi

D5b gerçekte doğru araziyi bildiğimiz sentetik ikiz üstünde çalışır; matematiksel ölçüler olarak pişmanlık (regret) ve hatalı tasarruf tahminlerini hesaplar. D5c sadece sinüzoidal rampayı tutar, ayrıca gürültü yoktur. Yani bunlar birbirini tamamlayan ama tek başlarına kesin cevap olmayan deneylerdi. D5b’de arazi pürüzsüzse güçlü filtre kazanabilir, D5c ise güçlü filtrenin gerçek rampayı sildiğini gösterir. Bu fark bizi P0.3 birleşik gerçek arazi pürüzlülüğü + gürültü deneyine götürdü. Sunumda 'σ30 en doğru' demek yerine neden ham/σ30/σ45 varyantı kullandığımızı savun.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/rota_dayanikliligi.py / rampa_koruma.py
Çalıştıran script: scripts/rota_dayaniklilik_deneyi.py / rampa_koruma_deneyi.py
Nasıl işliyor: İki deney farklı soruyu yanıtlar: rastgele DEM hatası ve aşırı yumuşatmayla gerçek rampanın kaybı.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 22. D5d: iki DEM farklı değerler veriyor

Copernicus GLO-30 ve SRTM eşleşen graf düğümlerinde karşılaştırıldı: Üsküdar 5.696/5.696, Kadıköy 3.104/3.104 ortak. Ham fark RMSE sırasıyla 2,8112 m ve 2,8774 m. Medyan ofset çıkarıldıktan sonra yaklaşık 2,7976 m ve 2,8228 m. Eğimin fark RMSE yaklaşık 0,052 ve 0,051 yani yaklaşık 5,2 ve 5,1 yüzde puanı. İki ürünün düşey referansları EGM2008/EGM96, dönüşüm yapılmadı. Aradaki farkın hangi kısmı gerçek arazi değişimi, ürün üretim süreci veya yanlış yol kotu kaynaklı bilinmez. Bu yüzden gerçek hata veya 'şu DEM en iyi' çıkarımı yapılamaz.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/dem_karsilastirma.py
Çalıştıran script: scripts/d5d_dem_karsilastir.py
Nasıl işliyor: İki yükseklik ürünü ortak düğümlerde karşılaştırılır; ofset ve RMSE ikinci ürünle uyuşmazlıktır.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 23. P0.1–P0.3: belirsizliği ölçebilecek deney düzeni

P0.1 üç kalite kontrol kapısı çerçevesini kurar: kaynakların tutarlılığı, DEM varsayımları ve matematiksel negatif olmayan indirgenmiş maliyet kontrolü. P0.2 deneyinde Copernicus−SRTM fark alanına deneysel semivariogram fit edildi, Üsküdar range95 yaklaşık 193,94 m, Kadıköy yaklaşık 194,54 m bulundu. Bu sadece fark alanının tanısal mekânsal ölçeğidir; tek başına doğru DEM gürültüsü standard sapması veya fiziksel korelasyon değildir. P0.3 sentetik gerçek arazinin kısa ölçekli pürüzlülüğünü de gürültüyle aynı deneyde birleştirerek 'bir sigma her koşulda iyi' hipotezini test eder. 5 tohum kullanılması tek örneklem rastlantılarını azaltır, ama bunlar bağımsız saha denemesi değildir.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/uzamsal_fark_analizi.py / birlesik_ikiz.py
Çalıştıran script: scripts/p0_2_dem_fark_variogrami.py / p0_3_birlesik_ikiz_deneyi.py
Nasıl işliyor: Variogram fark alanının uzamsal ölçeğini tanılar; sentetik ikiz bilinen doğruda hata ölçer.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 24. P0.4: uç-nokta ve kenar içi profil farkı

İşlenmiş OSM kenarı yüzlerce metre uzun olabilir. Yalnız uç yüksekliklerinden hesaplanan A modeli bu kenarın içindeki yokuş çıkış/iniş salınımlarını kaçırabilir. B profil modelinde kenar geometrisi boyunca örneklenen alt segmentler kullanılıyor. Ancak ham DSM dalgalanmaları, sabit hızlı verim asimetrisi nedeniyle enerji toplamını yapay olarak artırabilir. Grafik P0.4’ün 100 OD üzerinden medyan enerji düzeyi farkını gösterir: Üsküdar ham ≈%22,23, σ30 ≈%5,28; Kadıköy ham ≈%41,32, σ30 ≈%5,90. Profil dünyasında uç-nokta yolunun P90 pişmanlığı σ30’da Üsküdar ≈%1,20 ve Kadıköy ≈%1,01 oldu. Rota düğüm dizilerinin değişmesi yüzde olarak çok daha fazla olsa da bu maliyet farkının büyük olduğunu otomatik göstermez. Bu iki fenomeni ayır.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/kenar_profili.py
Çalıştıran script: scripts/p0_4_kenar_profil_ablasyonu.py
Nasıl işliyor: A aynı kenarın iki ucunu, B yol geometrisi boyunca ara DEM noktalarını kullanır.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 25. P0.5: hiçbir model bütün koşullarda yeterli değil

İki ilçe × beş tohum × 48 senaryo = 480 senaryo ve üç model = 1.440 değerlendirme. Geçici seçim kuralında A uç-nokta, B işaretli profil, C ε=2 m filtreli profil. Üç eşik: medyan mutlak normalize enerji hatası ≤%3, P90 mutlak hata ≤%10, P90 normalize rota pişmanlığı ≤%5. En basit yeterli model sırası A→C→B. Birleşik sonuç: A 94, B 23, C 20, hiçbiri 343. “Hiçbiri” %71,46. Bu, sentetik ikizin belirli pürüzlülük-gürültü senaryolarında ürettiği sonuçtur; gerçek araç yüzde hata ölçümü değildir. Ana model A olarak arayüzde geçici tutuluyor; bunun her koşulda en doğru olduğuna dair iddia yok. Nihai eşikler danışman onayı beklemektedir. En kritik bilimsel dürüstlük burada.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/p0_5_profil.py
Çalıştıran script: scripts/p0_5_ikiz_deneyi.py / p0_5_ozet.py
Nasıl işliyor: A, B, C karşılaştırması; medyan hata, P90 hata, P90 pişmanlık ve geçici seçim kuralı.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 26. Streamlit pilotu: üç rotayı aynı ekranda karşılaştırma

Burada esas canlı gösterimi yap. Kullanıcı sol panelden hazır Doğu→Batı güzergâhı seçer, isterse yönü çevirir veya koordinat girer. Yükseklik verisi ham/σ30/σ45 arasında seçilir. Hesapla düğmesi aynı başlangıç hedef için 3 rota üretir. Kırmızı en hızlı, gri kesikli en kısa, yeşil en ekonomik; harita geometrileri OSM yollarından gelir. Sağda seçilen rota uzunluk, süre, enerji, eğim ve düğüm gibi bilgileri gösterir. Alttaki tablo ve grafikler sonuçları açıklar. Bu görüntü önceki ekran görüntüsünden alındı; v0.3 ekranını kullanıcının kendisinin yeniden çekmesi önerilir. Ekran görüntüsü senaryosu: Üsküdar, Doğu→Batı, σ30, üç rota birlikte, %100 ekran ölçeği, başlık/harita/sağ özet.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/pilot_servis.py / pilot_gorseller.py
Çalıştıran script: scripts/pilot_uygulama.py
Nasıl işliyor: Kullanıcı seçimi → rota_hesapla → Folium katmanları ve tablolar. Önceden çalıştırılmış DEM grafı okunur.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 27. Pilot arayüzünde neleri kanıtlıyoruz?

İlk grafik üç rotanın yol boyunca kotunu gösterir: Δh girişini takip etmeyi sağlar. İkinci grafik kümülatif net batarya enerjisini gösterir: bazı aşağı yönlü bölümlerde model net geri kazanım hesapladığı için eğri azalabilir. Ama SoC doyumu dahil değildir. DEM duyarlılığı sekmesi aynı başlangıç/hedef için ham, σ30, σ45 ile karşılaştırma yapar; aralık istatistiksel güven aralığı değildir. Algoritma kontrol panelinde seçili ekonomik rota A* ile Bellman-Ford maliyetini karşılaştırır: örnek 540,84196 Wh ve 540,84196 Wh. Bu doğru algoritma göstergesidir, gerçek fiziksel tüketim doğrulaması değil. Görseller önceki pilot sürümünden; v0.3’te sekme isimleri sadeleşmiştir.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/pilot_gorseller.py / pilot_servis.py
Çalıştıran script: scripts/pilot_uygulama.py
Nasıl işliyor: profil_satirlari, dem_satirlari ve oracle_dogrula ile grafik, DEM ve algoritma kontrolleri.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 28. Neler tamamlandı, neler tamamlanmadı?

En çok dikkat edilecek söz: prototipin algoritmik optimumu test edildi; gerçek tüketim kalibrasyonu henüz yapılmadı. Batarya doluluk oranı ile rota optimizasyonu ve şarj durağı bu Streamlit sürümünde yok. Modelin hızları yol sınıfından türetiliyor ve trafik ışığı/dur-kalk modele henüz entegre değil. Togg ve Tesla için isim verilmiş ama kalibre edilmiş araç profilleri henüz yok. İstanbul geneli için tek bir büyük graf ve geniş örnekleme gerekecek; pilot ilçelerde yapılan deney doğrudan şehir geneline genellenemez. Bu eksikleri açık sunmak hocayla sonraki dönem kapsamını belirlemek için önemlidir.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/soc_simulasyonu.py / soc_kisitli_yol.py
Çalıştıran script: scripts/pilot_uygulama.py
Nasıl işliyor: Arayüz tek amaçlı toplamsal. Ayrı SoC modülü sentetik deneyde var ama canlı pilota entegre değil.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 29. İlk hedef: doğruluğu koruyarak kapsamı genişletmek

Burada danışmandan pilot sunum sonrası alınacak kararları gruplandır. İlk iş mevcut P0.5 eşiklerinin ve ε=2 m toleransının onayı, ana araç profili ve gerçek ölçüm gerekip gerekmediğinin netleşmesidir. Ardından rota seçiminde hem süre hem enerji hedefini sağlayacak Pareto/dengeli yöntem ve SoC kısıtı eklenecek. Şarj gerektiğinde bir istasyon üzerinden iki aşamalı veya entegre arama seçilecek. İstanbul geneli genişletilirken ilçe grafı dosyalarını birbirine basitçe eklemek topolojik bağlantı ve tutarlılık sorunları çıkarabilir; yeniden birleştirilmiş OSM grafı, DEM karoları ve performans deneyleri gerekir. Hedef yüzde tasarruf değil, doğrulanabilir/koşullu enerji azaltımı raporlamaktır.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/graf_hazirlama.py / rota_motoru.py
Çalıştıran script: scripts/gercek_enerji_grafi_olustur.py
Nasıl işliyor: Önce model ve gerçek tüketim kalibrasyonu, sonra SoC–şarj, birleşik İstanbul grafı ve ölçek testi.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 30. Sonuç

Kapanış cümlesi: Bu çalışma en ekonomik çizgiyi haritaya koymanın ötesinde, hangi enerji modelinde ve hangi yükseklik verisi koşullarında rota seçiminin savunulabileceğini test ediyor. Potansiyel yeniden ağırlıklandırma ile negatif enerji kenarlarına rağmen matematiksel optimum güvence altında. DEM karşılaştırması ve sentetik ikiz deneyleri modelin sınırlarını gösteriyor. Arayüz çalışan bir pilot. Bundan sonraki aşamada fiziksel kalibrasyon, SoC ve İstanbul ölçeği ile araştırmayı genişleteceğiz. Bu slayttan sonra hocaya canlı Streamlit demosunu 2–3 dakika göstermek uygundur, ardından tartışma ve danışman kararları.

VS CODE / KOD KARŞILIĞI
Modül: src/evroute/oracle_dogrulama.py / p0_5_profil.py
Çalıştıran script: scripts/pilot_uygulama.py
Nasıl işliyor: Matematiksel optimum + model belirsizliği + çalışan arayüz üçlüsünü özetle.
Sunumda: Dosyayı aç, ilgili fonksiyonun girdilerini ve çıktısını göster; uzun deneyleri yeniden başlatma.

## 31. Ek A — Referans araç parametreleri

Kullanıcının L1 enerji modeli açıklamalarında geçen referans parametrelerdir. Bunlar herhangi bir araç marka modeliyle test edilmiş ve kalibre edilmiş değerler değil. Sayısal örnek verirken referans olduğunu özellikle belirt. Hava yoğunluğunun kodda kullanılan tam değeri bu oturumda doğrulanmadığı için tabloya eklenmedi.

## 32. Ek B — Fiziksel modelin hesap sırası

Bu slayt ana sunumun 7. sayfasındaki L1 fizik modelini düzenlenebilir alt indislerle tamamlar. Her satır src/evroute/enerji_modeli.py::kenar_enerjisi fonksiyonundaki bir hesap adımına karşılık gelir. Son satırda iki ayrı batarya enerjisi koşulu yer alır. Gerçek kod if tekerlek >= 0: ... else: ... dallanması kullanır. 1 Wh=3.600 J. E_teker<0 ise η_r ile sınırlandırılmış enerji geri kazanılır; yardımcı sistem enerjisi yine eklenir. Batarya kapasite/SoC sınırı bu tek kenar hesabının içinde yoktur; ayrıca simüle edilir.

## 33. Ek C — Potansiyel teoreminin kısa ispatı

R = Eyuv+Eaero≥0. Ewheel=R+mgΔh. Yüksekliği düğüm özniteliği tuttuğumuzda potansiyeller kenarlarda tutarlı kalır. İndirgenmiş kenar maliyetleri negatif olamaz, çevrimde potansiyeller sıfırlanır, dolayısıyla negatif çevrim yok. P0.4 profil alt parçalarında da uç potansiyelleri graf düğümleriyle eş tutulduğu için aynı mekanizma korunur. Ancak normalizasyon ve daha zengin fizik/SoC eklendiğinde yeniden ispat ve test gerekecektir.

## 34. Ek D — Kod haritası: graf ve enerji

Canlı kod sunumu öncesi bu dosyaların güncel repodaki içeriklerini VS Code’da gözden geçir. Kaynaktan doğrulanamayan satır numarası üretmedik. Seçmeli sunum akışı: önce osm_yol_agi_indir.py içinde graf_from_place ve kaydetme, ardından enerji_modeli.py içinde Eteker ve Ebat ayrımı, sonrasında yol_algoritmalari.py içinde potansiyel ve A* fonksiyonları, en son Streamlit. Her fonksiyonun kodunu ayrıntılı satır satır okumak yerine giriş–işlem–çıktı olarak açıklamanı öneririm.

## 35. Ek E — Kod haritası: yükseklik kalitesi

Bunlar kullanıcı tarafından daha önce çalıştırılmış ve çıktıları bu konuşmada görülen dosyalardır. Kodun birebir fonksiyon isimleri bu oturumda güncel kaynak ağacına erişilemediği için doğrulanmadı; VS Code Ctrl+F ile işlemi yapan fonksiyonu aç. DEM dosyaları çok büyük olduğu için bu aşamayı canlı çalıştırmak yerine d3_egim PNG, d5d JSON ve p0_2 JSON dosyalarını göster. Öğretici anlatım: veri nereden geldi → hatanın hangi ölçeğini ölçtük → bu hatanın rota seçimini nasıl etkileyebileceğini neden test ettik.

## 36. Ek F — Kod haritası: doğrulama ve pilot

Hocaya projeyi öğrenmeden önce tüm scriptleri ezberlemiş gibi görünmeye çalışma; verilerin akışı ve neden o aşamada o dosyanın yazıldığı daha önemlidir. Bu slayt sadece senin referansın. Ana sunum sırasında kod gösterimi: scripts/gercek_enerji_grafi_olustur.py ile hız kaynağı, scripts/gercek_graf_dogrulama.py ile maliyet eşitliği, scripts/p0_5_ikiz_deneyi.py ile model karşılaştırma ızgarası ve scripts/pilot_uygulama.py ile giriş/çıktı. Tam fonksiyon isimlerini güncel kodda doğrula.

## 37. Ek G — Canlı gösterim akışı

Önceden test ettiğin komutları kullan. İnternet harita altlığı için gerekiyor; Overpass indirimi bu gösterime dahil değil. Tüm testlerin yaklaşık 10 saniye veya sürüme göre daha uzun olabileceğini bil, canlı bir sunumda zaten test çıktısı önceden hazır olabilir. Streamlit başlatmadan önce .venv aktif olsun; PowerShell’de proje klasöründe bulun. Sekmeleri açınca görüntülerin hazır olduğundan emin ol. Yön değiştirince başlangıç/varış etiketlerinin de ters döndüğünü kontrol et. DEM duyarlılığı daha uzun sürebilir, görüntüsü önceden alınabilir.

## 38. Ek H — Ekran görüntüsü listesi (v0.3)

Bu ekran görüntülerini sen kendi çalışan v0.3 arayüzünden çekmelisin; eski v0.2 ekranları sunumda yalnızca yer tutucu olarak bulunmaktadır. İlk ekran: uygulamayı %90–100 zoomda, harita/özet ve enerji karşılaştırma tablo görünür çek. İkinci grafik sekmesini ayrı PNG olarak çek. Üçüncü Bellman-Ford karşılaştırmasında A* ve referans maliyet aynı sayıları göstersin. Dördüncü ters yön, sağ ve soldaki etiketleri birlikte görünür tut. Beşinci DEM duyarlılık sekmesinin altında uyarı ve sonuçlar görünsün. Ekran çekiminde bilmediğin bir sonucu etiketleme veya sayıları gizlice değiştirme.

## 39. Kaynakça ve kullanılan proje verileri

Literatür ve veri kaynakları: OSMnx belgeleri OSM yönlü grafları ve metriklerin anlamını açıklar. Copernicus resmi ürün dokümanı GLO-30 DSM ve EGM2008 bilgilerini, USGS SRTM arşivi yaklaşık bir arc-second ve EGM96 referansını sunar. Fiori vd. 2016 güç tabanlı EV enerji tüketimi modeli bağlam sağlar; bizim L1 modelimiz onun birebir kodu veya saha doğrulaması değildir. Sunumdaki proje deney sayıları kullanıcının kaydettiği terminal çıktıları ve aktardığı JSON/CSV dosyalarına dayanır. Görünür docs belgesi gösterilmeyecek; bunların kaynağı doğrudan ölçüm/veri çıktılarıdır.

## 40. Kod gösterimi 1 — Yol ağı → enerji grafı

KOD GÖSTERİMİ — ilk üç işlem farklı scriptler, fonksiyonlar src altında. 1. scripts/osm_yol_agi_indir.py yol ağını indirir; sunumda indirme başlatma. 2. src/evroute/graf_hazirlama.py fonksiyonları cokluyu_tekle, utm_ekle, yukseklik_ekle, egim_ekle; scripts/graf_yukseklik_ekle.py çalıştırır. 3. src/evroute/enerji_grafi.py::enerji_ozniteliklerini_ekle içinde for _, _, d in G.edges(data=True): hiz, kaynak=hiz_belirle(d); e=kenar_enerjisi(...); d['sure_s']=e.sure_s; d['batarya_j']=e.batarya_j. 4. src/evroute/rota_motoru.py::RotaMotoru en_hizli('sure_s'), en_kisa('uzunluk_m'), en_ekonomik('batarya_j') çağırır. Bu fonksiyon adları önceki paylaşılan gerçek Python dosya içeriklerine dayanır. Yeni kod satırları kullanıcıdaki çalışma kopyasında değişmiş olabilir; sunumdan önce Ctrl+F ile doğrula.

## 41. Kod gösterimi 2 — Fizik denklemi Python’da

Bu satırlar kullanıcının önceki paylaştığı kaynak src/evroute/enerji_modeli.py dosyasının kenar_enerjisi fonksiyonundaki gerçek hesaplardan alınmıştır (sunumda yalnızca tekerlek satırının başında küçük boşluk var; hesap aynı). Fonksiyon gerçek kodda def kenar_enerjisi(uzunluk_m, dh_m, hiz_ms, arac) olarak tanımlıdır. Fizik: s=math.hypot ile eğimli yol uzunluğu, yuvarlanma yatay uzunluk L, aero hızın karesi, yercekimi düğümler arası dh, tekerlek toplam enerji, yardımcı = güç×süre. Son iki dal batarya/tekerlek iki yönlü verim asimetrisidir. Test: tests/test_enerji_modeli.py. Kendi VS Code kaynağında bu bölümün değişmemiş olduğunu sunumdan önce kontrol et.

## 42. Kod gösterimi 3 — En ekonomik yol nasıl seçiliyor?

BU KOD PARÇASI önceki kullanıcının paylaştığı gerçek src/evroute/rota_motoru.py fonksiyonundan alınmıştır. G grafı ve arac parametrelerini kullanarak düğümler için mg·h potansiyeli çıkarılır. Önce indirgenmiş batarya ağırlıkları hesaplanır. Ardından sezgisel katsayıları test edilir. Rota talebinde potansiyelle_astar çağrılır; dönen yol negatif enerji maliyetlerine rağmen, model altında doğru optimumdur. Potansiyelli A* algoritması src/evroute/yol_algoritmalari.py içinde. Karşılaştırmalı kontrolü scripts/gercek_graf_dogrulama.py yürütür, gerçek ölçüm doğruluğunu kanıtlamaz.

## 43. Kod gösterimi 4 — Deneylerden pilot arayüzüne

Bu slayt canlı gösterime hazırlık içindir. Tek tek kodda kaybolmak yerine her sorunun ayrı cevabı olduğunu anlat: gerçek graflarda algoritma optimumu, DEM farklılığı, fizik modeli karşılaştırması ve pilot gösterim. A/B/C değerlendirmesi için 5 tohum × 48 senaryo × 2 ilçe =480 senaryo. Deneyler uzun sürdüğü için tekrar başlatma; JSON/CSV çıktılarını önceden aç. Streamlit pilot için python -m streamlit run scripts/pilot_uygulama.py. Bütün dosyalar bilgisayardaki proje konumuna göredir; bu slayt dosyaların içeriğini tamamen aktarmıyor.

## 44. Ek I — Çalıştırma scriptleri (1/2)

Bu ek sayfa, kullanıcının paylaştığı gerçek scripts/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
algoritma_demo.py — Negatif kenar; Dijkstra/BF/A* ve SoC demo
capa_incele.py — Köprü–tünel bileşenlerinin kot incelemesi
capa_tanilama.py — Çapa noktaları ve interpolasyon tanısı
d4_ozet_tablo.py — D4 kalite raporlarından özet tablo
d5d_dem_karsilastir.py — Copernicus–SRTM fark ve eğim kıyası
d5d_karo_kontrol.py — SRTM/DEM karo bütünlük kontrolü
dem_indir.py — Copernicus DEM karolarını edinme
gercek_enerji_grafi_olustur.py — Hız, süre ve Wh/J maliyetli yol grafı
gercek_graf_dogrulama.py — Gerçek ağda A*–Bellman-Ford oracle testi
graf_yukseklik_ekle.py — OSM düğüm kotu, kenar eğimi ve UTM
kalite_analizi_calistir.py — Kısa kenar ve aşırı eğim tanıları
osm_yol_agi_indir.py — İlçe yol ağını OSMnx ile GraphML indir
oyuncak_demo.py — Fizik L1, kısa yol ve SoC küçük örneği
p0_2_dem_fark_variogrami.py — İki DEM farkının semivariogramı
p0_3_birlesik_ikiz_deneyi.py — Çok ölçekli arazi + gürültü deneyi
p0_3_birlesik_ikiz_ozet.py — P0.3 tohumları ve σ kararlarını derleme

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

## 45. Ek I — Çalıştırma scriptleri (2/2)

Bu ek sayfa, kullanıcının paylaştığı gerçek scripts/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
p0_4_kenar_profil_ablasyonu.py — Uç-nokta ve ara nokta profil kıyası
p0_5_ikiz_deneyi.py — A/B/C model sentetik ikiz tam deneyi
p0_5_m2_teshis.py — Köprü/tünel profil maskesi M2 teşhisi
p0_5_ozet.py — P0.5 model seçimi raporunun özeti
paralel_kenar_kalitesi.py — Çoklu yol kenarları eleme etkisi
pilot_bagimlilik_kontrol.py — Pilot arayüz paketlerinin bağımlılık testi
pilot_uygulama.py — Streamlit rota seçimi ve ekran
rampa_koruma_deneyi.py — Yumuşatmada kısa rampanın korunması
rota_dayaniklilik_deneyi.py — DEM hatasına göre rota duyarlılığı
rota_dayaniklilik_ozeti.py — Dayanıklılık deneylerinin özetlenmesi
sentetik_ikiz_deneyi.py — Bilinen doğru yükseklikle kontrollü test
yukseklik_duzelt.py — DEM/graf yükseklik düzeltme seçenekleri

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

## 46. Ek J — Hesaplama modülleri (1/3)

Bu ek sayfa, kullanıcının paylaştığı gerçek src/evroute/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
__init__.py — Python paketinin tanımı
birlesik_ikiz.py — P0.3 çok ölçekli sentetik arazi ve gürültü
dem_karolari.py — Coğrafi DEM karo adresi, indirme, kayıt
dem_karsilastirma.py — Copernicus ile SRTM arasındaki fark
dem_ornekleme.py — Raster okuma, interpolasyon, yumuşatma
dizinler.py — Proje klasörlerinin ortak yolları
enerji_grafi.py — Kenarların hız, süre ve enerji öznitelikleri
enerji_modeli.py — L1 fizik, rejenerasyon ve kırılma eğimi
gercek_dem.py — Gerçek graf için DEM kapsamını seçme
graf_hazirlama.py — MultiDiGraph→DiGraph, UTM, kot, eğim
hiz_tablosu.py — OSM maxspeed ve yol sınıfı hız ataması
kalite_analizi.py — Aşırı eğim/mesafe/kot kalite ölçümleri
kenar_profili.py — OSM yol geometrisi boyunca DEM profili
kopru_inceleme.py — Tünel ve köprü alt ağlarını inceleme
oracle_dogrulama.py — BF referansına göre optimum kontrolü
osm_analizi.py — İlçe yol ağı yapısının ilk analizi

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

## 47. Ek J — Hesaplama modülleri (2/3)

Bu ek sayfa, kullanıcının paylaştığı gerçek src/evroute/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
oyuncak_graf.py — Küçük enerji örnek grafının kurulumu
p0_5_profil.py — A/B/C profil ve sentetik ikiz değerlendirme
paralel_kenar_analizi.py — Paralel yol elemesinin kalite analizi
pilot_gorseller.py — Harita katmanları, grafik, CSV hazırlığı
pilot_servis.py — Üç rota, koordinat, DEM ve BF servisi
rampa_koruma.py — İnce rampaların filtreyle değişimi
rastgele_graflar.py — Algoritmalar için rastgele kontrollü graf
rota_dayanikliligi.py — Rota pişmanlığı ve değişim testleri
rota_motoru.py — En hızlı / en kısa / en ekonomik seçim
rota_olcutleri.py — Pişmanlık, düz enerji ve tasarruf ölçütleri
sentetik_ikiz.py — Bilinen arazi/bozulmuş veri çiftleri
soc_kisitli_yol.py — SoC kısıtlı sentetik en iyi yol araması
soc_simulasyonu.py — Seçilen yol boyunca batarya doluluğu
srtm_karolari.py — NASA SRTM dosyalarıyla çalışma
uzamsal_fark_analizi.py — DEM farkı için uzamsal örüntü analizi
yol_algoritmalari.py — Dijkstra, BF, A*, potansiyel yöntemleri

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

## 48. Ek J — Hesaplama modülleri (3/3)

Bu ek sayfa, kullanıcının paylaştığı gerçek src/evroute/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
yukseklik_duzeltme.py — Tünel/köprü kotu ve Gauss düzeltme

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

## 49. Ek K — Test dosyaları (1/3)

Bu ek sayfa, kullanıcının paylaştığı gerçek tests/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
test_birlesik_ikiz.py — Birleşik sentetik ikizin temel özellikleri
test_birlesik_ikiz_ozet.py — Çoklu tohum özet hesabı
test_dem_karolari.py — DEM karoları ve coğrafi kapsam
test_dem_karsilastirma.py — İki DEM fark hesabı
test_dem_ornekleme.py — Raster okuma ve bilinear interpolasyon
test_enerji_grafi.py — Hız/süre/enerji özniteliklerinin tutarlılığı
test_enerji_modeli.py — Fizik formülleri, kırılma eğimi ve birimler
test_graf_hazirlama.py — Projeksiyon, kot ve kenar eğimi
test_hiz_tablosu.py — maxspeed ve hız varsayımları
test_kalite_analizi.py — Aşırı eğim ve uzunluk tanıları
test_kenar_profili.py — Yol üzeri ara DEM profili
test_kopru_inceleme.py — Köprü/tünel bileşenleri
test_kurulum.py — Kurulum ve paket dizini
test_oracle_dogrulama.py — A*–BF matematiksel optimum eşleşmesi
test_osm_analizi.py — OSM yol ağı öznitelikleri
test_oyuncak_graf.py — Örnek grafın topolojik ve fizik tutarlılığı

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

## 50. Ek K — Test dosyaları (2/3)

Bu ek sayfa, kullanıcının paylaştığı gerçek tests/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
test_p0_4_ablasyon.py — Uç-nokta / kenar profili karşılaştırması
test_p0_5_ozet.py — P0.5 eşik ve özet kontrolleri
test_p0_5_profil.py — P0.5 A/B/C profil modelleri
test_paralel_kenar_analizi.py — Paralel kenar seçimi etkisi
test_pilot_gorseller.py — Folium ve görselleştirme veri çıktısı
test_pilot_servis.py — Üç rota ve pilot servis davranışı
test_pilot_v02.py — Yön değiştirme ve seçili rota arayüzü
test_pilot_v03.py — Yeni etiket ve görünüm kontrolleri
test_rampa_koruma.py — Rampa filtresi duyarlılığı
test_rota_dayanikliligi.py — Sentetik rota dayanıklılığı
test_rota_dayaniklilik_ozeti.py — Dayanıklılık toplu özetleri
test_rota_motoru.py — Üç rota ve optimum rota hesabı
test_rota_olcutleri.py — Enerji ve pişmanlık hesapları
test_sentetik_ikiz.py — Sentetik DEM/gerçek yüzey yaklaşımı
test_soc_kisitli_yol.py — SoC kısıtlı arama ve referans
test_soc_simulasyonu.py — Batarya doluluğu ve doyum davranışı

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

## 51. Ek K — Test dosyaları (3/3)

Bu ek sayfa, kullanıcının paylaştığı gerçek tests/ klasörü ekran görüntüsündeki dosya isimlerini eksiksiz listeler.
test_srtm_karolari.py — SRTM karoları, yükseklik okumaları
test_uzamsal_fark_analizi.py — Semivariogram/uzamsal fark
test_yol_algoritmalari.py — Dijkstra/BF/A* doğru çalışma şartları
test_yukseklik_duzeltme.py — Yükseklik yumuşatma ve köprü/tünel

İçerik tanımı dosya adı ve erişilebilir önceki aşama kod parçaları/çalışma kayıtlarına göre özetlenmiştir. Her dosyanın güncel içindeki kesin fonksiyon adları açılmadan satır numarası iddia etmeyelim. tests altında test fonksiyonlarının tamamını tek tek okumak yerine, hangi bilimsel varsayımı koruduklarını açıkla.

\n# Terimler ve danışman sorularına hazırlık\n\n## Kavram sözlüğü\n\n- **EV:** Electric Vehicle, elektrikli araç.\n- **SoC:** State of Charge, batarya doluluk oranı.\n- **OSM:** OpenStreetMap, coğrafi yol ağı verisi.\n- **OSMnx:** OSM yol ağını yönlü grafa aktaran Python kütüphanesi.\n- **Graf / düğüm / kenar:** Bağlantı yapısı / bağlantı noktası / geçiş.\n- **MultiDiGraph:** Aynı düğüm çifti arasında birden fazla yönlü kenarı tutabilen graf.\n- **SCC:** Strongly Connected Component; her düğümden diğerine yönlü yolun bulunduğu alt ağ.\n- **DEM/DSM/DTM:** Sayısal yükseklik / sayısal yüzey / çıplak arazi modeli.\n- **UTM / EPSG:32635:** İstanbul için kullanılan metre bazlı koordinat projeksiyonu.\n- **EGM96 / EGM2008:** Yüksekliklerin düşey referans modelleri; dönüştürmeden karşılaştırmada ofset bulunabilir.\n- **RMSE:** Karekök ortalama kare fark; iki DEM için gerçek hataya otomatik eşit değildir.\n- **Semivariogram:** İki konum arasındaki fark değişkenliğinin aralığa bağlı ölçüsü.\n- **Gauss σ:** Uygulanan uzamsal yumuşatmanın metre cinsinden ölçeği; DEM’in doğruluğu değildir.\n- **Oracle:** Sonucun doğruluğunu sınamak için kullanılan güvenilir referans hesap. Burada Bellman–Ford.\n- **Heuristic:** A* algoritmasının hedefe kalan maliyet için alt sınır/tahmin işlevi.\n- **Potansiyel π(v):** Düğüme atanan m g h(v) değeri; kenar ağırlıklarını güvenli yeniden düzenler.\n- **İndirgenmiş maliyet:** c′(u,v)=c(u,v)+π(u)−π(v).\n- **Negatif kenar / çevrim:** Enerji geri kazanımının kenarda eksi maliyet vermesi / toplam maliyeti negatif kapalı tur. İkincisi bu modelde teorik olarak dışlanır.\n- **Rejenerasyon:** Frenleme enerjisinin bir kısmının bataryaya geri dönmesi.\n- **Pişmanlık (regret):** Seçilen yolun bilinen doğru model optimumuna göre fazla maliyeti.\n- **Ablasyon:** Bir modelleme varsayımını değiştirip sonucu kıyaslama.\n- **Sentetik ikiz:** Yol grafının geometrisini koruyup bilinen sentetik araziyi/DEM hatasını kullanarak sonuç doğrulama.\n- **Pareto:** Bir amaçta iyileştirmenin diğerini kötüleştirmeden mümkün olmadığı çözüm kümesi.\n\n## Danışmandan gelebilecek sorular\n\n### 1. Bu %17,21 tasarruf gerçek mi?\nHayır. Üsküdar Doğu→Batı σ30 pilottaki referans araç ve hız varsayımlarının sonuçları. Aynı parametrelerle en hızlı ve en ekonomik rota farkı; ölçülmüş gerçek araç tasarrufu değildir.\n\n### 2. Neden Dijkstra değil?\nNegatif net enerji kenarları bulunuyor. Kontrolsüz Dijkstra'nın düğüm kesinleştirme varsayımı burada bozulabilir. D5a gerçek graf deneylerinde dört varyantın 223/400 sorgusunda yanlış maliyet bulması bunu gösterdi.\n\n### 3. Negatif enerji varsa sonsuz kez döngü çizip enerji üretilebilir mi?\nHayır, bu sade fiziksel modelde c′=c−mgΔh≥0 ve her kapalı turda toplam Δh=0; negatif çevrim oluşmaz. Bu güvence batarya doyumu ve başka fizik modelleri için ayrıca incelenmelidir.\n\n### 4. Bellman–Ford eşitliği neyi doğrular?\nAynı sabit ağırlıklı grafın matematiksel en düşük maliyeti doğru bulunduğunu; fiziksel modelin gerçek araç için doğru olduğunu kanıtlamaz.\n\n### 5. Copernicus–SRTM farkı neden bir ölçüm hatası değildir?\nBağımsız gerçeğe karşı değil, iki ürünün kendi aralarındaki farkı hesaplıyoruz. Düşey datumlar da farklı; datum dönüşümü yapılmadı.\n\n### 6. Neden her model P0.5 eşiklerini geçmiyor?\nDEM gürültüsü ile gerçek arazi pürüzlülüğü birbirinden ayrılması zor iki etki. Deneyde yüksek pürüzlülük/ses senaryolarında tek bir basit model bütün performans koşullarını karşılamıyor.\n\n### 7. O hâlde Model A'yı niçin Streamlit'te tuttuk?\nAna model kararı danışman eşiği ve saha kalibrasyonu beklediği için Model A geçici, açıkça etiketlenmiş referans model. B ve C'nin koşulsuz üstünlüğüne dair bulgu yok.\n\n### 8. DEM 30 m iken 10 m düğümler anlamlı mı?\n30 m ürün piksellerinden interpolasyonla 10 m konumlar örneklenebilir; bu işlem gerçek konumsal detay çözünürlüğünü artırmaz. Kısa kenar eğimleri daha belirsizdir.\n\n### 9. SRTM neden asıl yükseklik verisi değil?\nCopernicus daha yeni veri ve pilotta ana analiz ürünü olarak belgelendi. SRTM, iki ürün arasındaki duyarlılık ve tutarlılık için ikincil kaynak; İstanbul'da hangisinin kesin doğru olduğu saha referansı olmadan söylenemez.\n\n### 10. Şu anda “en ekonomik rota” tam enerji-optimal mi?\nMevcut sabit referans enerji modeli ve toplamsal kenar maliyetleri **içinde** evet. SoC/şarj/trafik kısıtlarını kapsayan gerçek sürüşün global optimumu olduğunu söylemiyoruz.\n\n### 11. Togg/Tesla ile test yapıldı mı?\nHenüz hayır. 1.800 kg, 50 kWh vb. bir referans parametre seti kullanıldı. Gelecekte araç profili ve kalibrasyon yapılacak.\n\n### 12. Neden çok ilçe yerine iki ilçede derin analiz?\nİlk dört ilçe topoğrafya ve graf karakterlerini genişçe karşılamak için; Üsküdar–Kadıköy eğim karakteri zıt olduğu için kontrollü deneylere başlangıç çifti olarak seçildi. Genelleme İstanbul çapında yapılmadı.\n\n### 13. Beşiktaş'taki 65,8 m düzeltme anomalisi kapandı mı?\nKöprü çapa interpolasyonu açık olduğunda görülen bir bileşen; varsayılan köprü interpolasyonu kapalı bırakıldı. Saha/OSM seviyesinde bağımsız doğrulanmış bir yol kotu diye sunulmuyor.\n\n### 14. Rota performansını hangi adımda karşılaştıracaksınız?\nİstanbul bütünleşik grafı hazırlanınca tekrarlı sorgularda A*, Dijkstra ve seçilen çift yönlü tekniklerin düğüm ziyareti, süre, bellek ve optimal maliyet uyumunu karşılaştıracağız. Mevcut küçük sentetik ms sonuçları genellenmeyecek.\n\n## VS Code hızlı başvuru\n- `python -m pytest -q` — genel regresyon testi.\n- `python scripts\\algoritma_demo.py` — sentetik yanlış Dijkstra örneği.\n- `python -m streamlit run scripts\\pilot_uygulama.py` — çalışan pilot.\n- Gerçek DEM/Overpass indirme komutlarını canlı sunumda başlatma.\n- Uzun P0.3/P0.5 deneylerini tekrar başlatma; önceki CSV/JSON çıktılarını göster.\n\n## Ekran görüntüsü çekim kontrol listesi\n1. Üsküdar Doğu→Batı, σ30, üç rota, karşılaştırma tablosu görünür.\n2. Üç rota yüksekliği ve birikimli net enerjisi aynı sekmede.\n3. Algoritma sekmesinde Bellman–Ford doğrulama sonucu.\n4. Batı→Doğu dönüşünde başlangıç ve hedef etiketleri aynı anda.\n5. DEM duyarlılığı sekmesinde ham/σ30/σ45 sonuçları ve sınırlama uyarısı.\n\nSunumdaki 26–27. slaytlarda önceki pilot ekran görüntüleri şimdilik örnek olarak kullanılmıştır. Yeni v0.3 ekranlarıyla değiştirmek daha uygundur.\n