# E1 ana deney — tabakalı bootstrap düzeltmesi

## Sorun ve tanı

E1'in 36 OD'li ön-denemelerinde 18 adet ters-yönlü fiziksel nokta çifti, 18 tabakaya birer çift olarak dağılmıştı. Kod bu çiftleri **her tabaka içinde** yeniden örnekliyordu. Her tabakada tek çift bulununca her bootstrap tekrarı özgün örneklemin aynısı oldu; %95 aralığı `[medyan, medyan]` biçiminde çıktığı için sahte kesinlik izlenimi oluştu. Bu, rota/enerji hesaplarında değil **belirsizlik tahmini** aşamasında bir tasarım kusurudur.

## Düzeltme

- Bir veya daha fazla tabakada **iki bağımsız gidiş-dönüş çiftinden az** varsa, tabakalı bootstrap aralığı `null` kaydedilir ve `bootstrap_durumu=hesaplanamadi_tek_gruplu_tabaka` olarak işaretlenir. Medyan, P90 ve tüm rota sonuçları hesaplanmaya devam eder.
- Yeterli bağımsız çift bulunduğunda, her tabakadan aynı sayıda fiziksel çift yerine koymalı örneklenir; her seçilen çiftin iki yönü birlikte alınır.
- Yeni alanlar: `bootstrap_durumu`, `bootstrap_etkin_tekrar`, `bootstrap_tabaka_grup_sayilari`, `bootstrap_notu`.
- `--bootstrap 0` bootstrap'ı kapatır.
- **İki ilçenin önceki 36 OD JSON'undaki sıfır genişlikli güven aralıkları geçersizdir.** Diğer betimsel metrikler bu hatadan etkilenmez.

## Başlıca sınırlar

- İlçe başına 300 OD (150 fiziksel çift) kullanıldığında, 18 tabakanın her birinde hedeflenen 8–9 çift ile tabakalı bootstrap hesaplanabilir. Yine de gerçek İstanbul ulaşım hareketlerini temsil eden bir istatistiksel güven aralığı değildir.
- Bu işlem gerçek araç tüketimini doğrulamaz; mevcut Model A/TOPLAMSAL ve trafik dışı kabul geçerlidir.
- Ana deneyin sonuçlarını raporlamadan önce uç değerler, negatif net enerji, oracle uyumu, varyantlar arasındaki rota değişimi ve yeniden ağırlıklandırma koşulları gözden geçirilmelidir.

## Kurulum

Düzeltme ZIP'ini proje köküne çıkar, eski E1 sonuçlarını **silme**.

```powershell
Expand-Archive -Path ".\EV_EcoRouting_E1_Bootstrap_Duzeltmesi.zip" -DestinationPath "." -Force
python -m pytest -q tests\test_e1_ana.py tests\test_e1_ana_entegrasyon.py tests\test_e1_oncul.py tests\test_e1_bootstrap.py
```

`36 OD` deneyi **yeniden çalıştırma**. Sonraki ana deneyi yeni etiketle başlat; değişen kod özeti yeni manifestte kayıtlı olur.
