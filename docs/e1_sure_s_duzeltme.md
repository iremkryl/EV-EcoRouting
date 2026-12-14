# E1 ön-pilot — DEM varyantlarında süre karşılaştırma düzeltmesi

## Hata
`python scripts\e1_on_pilot.py --ad uskudar --n-cift 12 --tohum 42 --sigmalar 0 30 45 --etiket ilk`
komutu, `sigma=30: kenar ... için sure_s tutarsız` hatasıyla duruyordu.

## Neden
Mevcut `kenar_enerjisi` fonksiyonunda süre, eğime bağlı üç boyutlu yol uzunluğundan hesaplanır:

`yol_uzunlugu_3b = hypot(uzunluk_m, dh_m)`

`sure_s = yol_uzunlugu_3b / (hiz_kmh / 3.6)`

DEM sigma değişince `dh_m` ve dolayısıyla `sure_s` **az miktarda değişebilir**. E1 ön-pilot yanlışlıkla `sure_s` değerlerinin varyantlar arasında birebir eşit olmasını zorunlu tutuyordu. Bu, farklı topoloji veya bozuk enerji hesabının kanıtı değildi.

## Düzeltme
- Aynı düğüm/kenar kümesi, `uzunluk_m` ve `hiz_kmh` varyantlar arasında **hâlâ zorunlu olarak eşit**.
- `sure_s` artık varyantlar arasında eşit olmak zorunda değil.
- Buna karşılık **her varyant kendi başına** fizik modelindeki süre formülünü sağlamalı; bozuk veya eksik değer varsa çalıştırma durur.
- Herhangi bir graf üzerinde değer değiştirilmez; enerji modeli, algoritmalar, Streamlit ve P0.5 raporları değişmez.

## Kurulum (proje ana klasöründe)

1. ZIP dosyasını proje köküne kopyala.
2. Açık terminalde `.venv` aktifken:

```powershell
Expand-Archive -Path ".\EV_EcoRouting_E1_sure_s_duzeltme.zip" -DestinationPath "." -Force
python -m pytest -q tests\test_e1_oncul.py
python scripts\e1_on_pilot.py --ad uskudar --n-cift 12 --tohum 42 --sigmalar 0 30 45 --etiket ilk
```

Üsküdar başarılı olunca:

```powershell
python scripts\e1_on_pilot.py --ad kadikoy --n-cift 12 --tohum 42 --sigmalar 0 30 45 --etiket ilk
```

Raporlar oluşursa sonraki adımda iki `_ozet.json` dosyasını inceleyelim. Script önce rapor varsa korur; etiket değiştirilebilir.

## Bilimsel not
Bu yama, `sure_s` alanını sabit yatay yol süresine dönüştürmez; mevcut L1 modelinin tanımını korur. Özetlerde görülen DEM'ler arası süre farkı bu yüzden az da olsa fizik modeline bağlıdır; trafik ölçümü anlamına gelmez.
