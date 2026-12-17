# P2.1.2 — SoC doyumu karşı olgusal kontrolü

## Neden gerekiyor?

P2.1.1'de Üsküdar `Alçak → Yüksek` için başlangıç SoC %25'te SoC-optimum
Model A enerjisi 1.272,51 Wh, %100'de 1.296,37 Wh oldu ve **seçilen yol değişti**.
Yüksek SoC'deki yolun kendisinde depolanamayan rejenerasyon sıfır olduğu için
bu tek başına doyum etkisini kanıtlamaz. Eski (%25'te seçilen) yolu da
%100'de yeniden simüle etmek gerekir.

Bu kontrol aynı yönlü graf ve OD için iki SoC-optimum yolunu bulur; sonra
**iki yolu da %25 ve %100'de** simüle ederek aşağıdaki değerleri raporlar:
model net Wh, batarya farkı Wh, depolanamayan rejenerasyon Wh, varış ve
minimum SoC. İki koşulda da varış SoC optimalitesinin çapraz sıralaması denetlenir.

`DOYUM_ETKISIYLE_ACIKLANABILIR` yalnız şu durumda yazılır: düşük SoC yolunun
model net enerjisi daha düşük olduğu halde, %100'deki depolanamayan geri kazanımı
yüzünden gerçek batarya farkı yüksek SoC yolundan daha büyüktür. Aksi halde
fark varsa `FARK_VAR_NEDEN_BELIRSIZ` yazılır.

**Sınır:** Bu doğrulama L1/Model A referans simülasyonunun iç tutarlılığıdır;
araç saha ölçümü, kenar içi SoC kontrolü, gerçek şarj/termal sınırlar yoktur.

## Üsküdar kontrol komutu

```powershell
python -u scripts\p2_1_doyum_capraz_kontrol.py --ad uskudar --sigma 30 --ornek "Alçak → Yüksek" --beklenen-kaynak 1198543971 --beklenen-hedef 1799538900 --etiket karsi1
```

## Kadıköy kontrol komutu

```powershell
python -u scripts\p2_1_doyum_capraz_kontrol.py --ad kadikoy --sigma 30 --ornek "Alçak → Yüksek" --beklenen-kaynak 2246296630 --beklenen-hedef 10769688292 --etiket karsi1
```

Raporlar `reports/p2_1_doyum_*_karsi1.json` oluşturur. Var olan dosyaları
silmez ve üzerine yazmaz. Temel P2 algoritma dosyalarına dokunmaz.
