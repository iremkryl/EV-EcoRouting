# P1.2 — Hedef yönelimli, tam Pareto budaması

## Neden?
P1.1 gerçek graf duman testi (2 gidiş–dönüş çifti/ilçe, 25.000 etiket, 30 s):
- Kadıköy: 4/4 OD doğrulandı; medyan Pareto kümesi boyutu 1, toplam 6 Pareto yol.
- Üsküdar: 1/4 doğrulandı; 3/4 `ETIKET_SINIRI`; **tam küme kapısı geçmedi**.
- Bu aşamada etiket bütçesini yükseltmeden etiket üretimini azaltmaya çalışıyoruz.

## Yöntem
- `RotaMotoru` ile bulunan mevcut **en hızlı** ve **en ekonomik** tam yol, Pareto araması için doğrulanmış üst sınır / *incumbent* olarak kullanılır.
- Ters yönlü graf üzerinde, her düğümden hedefe ulaşmak için gereken **asgari süre** ve **asgari indirgenmiş enerji** iki ayrı Dijkstra çalıştırılarak hesaplanır.
- Bir ara etiketin maliyeti + ayrı alt sınırları, tamamlanmış bir Pareto adayı tarafından her iki amaçta da baskılanıyorsa o dal silinebilir. Bu bir **kesin budamadır**, yaklaşım / epsilon Pareto değildir. Alt sınırların ayrı ayrı en iyiler olması budamayı güvenli kılar.
- Hedefe ulaşamayan düğümler atlanır. Yeni bulunan tamamlanmış yollar üst sınır adaylarını iyileştirebilir.
- Negatif ham enerji mevcut fiziksel yükseklik potansiyeli ile yeniden ağırlıklandırılmaya devam edilir. İndirgenmiş enerjinin negatif olmaması zorunludur.
- A* ile optimum uç kontrolleri ve rota maliyeti kontrolleri korunur.
- Bütçe aşılırsa **kısmi Pareto kümesi ve dengeli rota döndürülmez**. Gerçek başarı henüz doğrulanmadı.

## Değişen dosyalar
- `src/evroute/pareto_rota.py`: `hedef_budama` ve `bilinen_rotalar` opsiyonları eklendi. Varsayılan eski, budamasız arama davranışı korunur.
- `src/evroute/p1_gercek.py`: Gerçek yol testi güvenli budamayı kullanır; sonuç CSV'sine `hedef_budama_etkin=True` bilgisi eklenir.
- `tests/test_p1_hedef_budama.py`: Küçük graflarda tam doğruluk, negatif enerji, erişilemez düğüm ve kapasite regresyon testleri.

## Doğrulamalar
- Önceki 14 test ve 7 yeni test: **21/21 geçti**.
- 80 sabit tohumlu küçük yönlü graf üzerinde budanmış / budanmamış sonuçlar, tüm basit yolların maliyetleriyle karşılaştırıldı.
- Küçük uçtan uca komut satırı denemesinde 2/2 OD tamamlandı. Bu örnek gerçek İstanbul grafı **değildir**.

## Üsküdar yeniden doğrulaması
Aynı seçilmiş OD ve aynı bütçe ile (`--n-cift 2`, `--max-etiket 25000`, `--saniye 30`) yalnızca `--etiket duman2` değişerek yeniden çalıştırılır. Etiket limitinin çözülmesi garanti değildir. Özetin yanında `_sonuc.csv`, tercihen iki ilçe için, gönderilmelidir.

**Karar kapısı:** Her iki ilçe 4/4 `DOGRULANDI`, optimum uçlar uyuştu, hiçbir bütçe aşılmadıysa daha büyük P1.3 performans taramasına geçilir. Üsküdar başarısız kalırsa `uretilen_etiket`, `genisleyen_etiket`, `hedef_budanan` ve `kuyruk_tepe` alanlarıyla performans stratejisi yeniden tasarlanır.

## Sınırlılıklar
TOPLAMSAL Model A, referans araç ve DEM σ30. SoC, %100 doyum, güvenlik rezervi, şarj ve trafik yok. Dengeli rota kuralı geçici, danışman onayı bekler. Tam Pareto yalnızca kapasite/süre sınırları içinde biten sorgular için iddia edilir.
