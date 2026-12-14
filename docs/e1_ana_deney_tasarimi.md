# E1 ana deney tasarımı — ilk çalıştırma kılavuzu

> Model A (uç-nokta), TOPLAMSAL maliyet, referans elektrikli araç. Bu, gerçek sürüş verisiyle kalibre edilmiş enerji modeli değildir.

## Neden bu değişiklik?

12 OD'li E1 ön-pilotun Üsküdar CSV'sinde bazı rotalarda negatif net Wh; her iki ilçenin CSV'sinde `ilce` sütunu boş. Kadıköy 6 ve 8 örneklerinde çok yüksek enerji farkları gözlendi. Büyük deney bu örneklerin etkisini araştıracaktır.

## Örneklem tasarımı

- Her ilçede önerilen `300 OD = 150 ters yönlü fiziksel düğüm çifti`.
- Kaynak ve hedefleri **gerçekten** ters çeviren iki ayrı rota hesabı yapılır.
- Her yönde ve her DEM varyantında aynı OD'ler değerlendirilir.
- Düğümler ortak güçlü bağlı bileşenden seçilir.
- Üç kuş-uçuş mesafe tertili × üç **mutlak** yükseklik farkı tertili × iki baskın eksen (doğu-batı/kuzey-güney) olmak üzere 18 tabaka. Eşikler deneydeki rastgele aday havuzuna göre ve ilk DEM varyantının node yüksekliklerine göre belirlenir.
- Gruplar olabildiğince eşit örneklenir. Kat doluluğu raporlanır. Bu seçili örneklem **İstanbul'daki bütün yolculukların nüfus temsili değildir**; bu çalışmanın hedefi koşullara göre duyarlılık profilini ölçmektir.
- `sigma=30` *önceden belirlenmiş kıyas referansıdır*, bilimsel olarak en doğru DEM anlamına gelmez. `sigma=0` ve `sigma=45` hassasiyet için.
- Gidiş ve dönüş aynı kök çiftten geldiği için bağımsız sayılmaz. Güven aralığı tabaka içinde çift grupları üzerinde yeniden örneklenerek hesaplanır; şehre genelleme yapılmaz.
- Düz dünya her rotayı yeniden optimize eder. Bu senaryo **eğimin nedensel katkısı değildir**.
- Negatif batarya enerjisi silinmez; `negatif_net_enerji=1` olarak etiketlenir. SoC, bataryanın doyumuyla fiziksel uygulanabilirliği, enerji tüketiminin doğruluğu henüz hesaplanmaz.
- Ölçütler: medyan/p90 Wh, medyan/p90 ek süre, koşullu tasarruf yüzdesinin tanımlı oranı, rota hashinin DEM ile değişme sayısı, negatif net enerji sayısı, örneklem tabakaları, örneklemeli Bellman-Ford uyumu.

## 1. Kurulum ve testler

ZIP dosyasını `EV-EcoRouting` projesi kök dizinine aç. Mevcut dosyaların hiçbiri değiştirilmez; yalnızca 2 kaynak/komut dosyası, bir test ve bu doküman eklenir.

```powershell
Expand-Archive -Path '.\EV_EcoRouting_E1_Ana_Deney_Hazirlik.zip' -DestinationPath '.' -Force
python -m pytest -q tests\test_e1_ana.py tests\test_e1_oncul.py
```

## 2. ÖNCE örneklem kontrolü (enerji hesabı çalıştırmaz)

```powershell
python scripts\e1_ana_deney.py --ad uskudar --n-od 300 --tohum 42 --sadece-orneklem
python scripts\e1_ana_deney.py --ad kadikoy --n-od 300 --tohum 42 --sadece-orneklem
```

İki ilçede de `18/18 tabaka` hedeflenir. Daha az ise rapora bakıp yorumlamadan önce tasarımı tekrar ele alalım.

## 3. Önce küçük bir doğrulama (36 OD)

```powershell
python scripts\e1_ana_deney.py --ad uskudar --n-od 36 --tohum 42 --etiket deneme --oracle 4 --bootstrap 200
```

Test başarılıysa Kadıköy'ü de aynı şekilde çalıştırabilirsin:

```powershell
python scripts\e1_ana_deney.py --ad kadikoy --n-od 36 --tohum 42 --etiket deneme --oracle 4 --bootstrap 200
```

`reports/e1_ana_uskudar_deneme_s42_n36_ozet.json` ve `reports/e1_ana_kadikoy_deneme_s42_n36_ozet.json` çıktılarını inceleyelim. Eğer beklenen sınırlamalar ve sayılar makulse sonraki turda `--n-od 300 --etiket ana` çalıştırılır.

## Kaynak ve karar ayrımı

Rota motoru/enerji modeli değiştirilmez. Bu paketin sonucu **güncel v0.3 Streamlit pilotunu değiştirmez**. Trafik, araç profilleri, SoC, şarj planı ve Pareto hâlâ geliştirme listesindedir. Ana E1 deneyinin kaynaklar/araç/darboğazları öğretim üyesiyle teyide açıktır.
