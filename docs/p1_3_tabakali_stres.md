# P1.3 — Tabakalı gerçek-graf Pareto stres testi

## Neden?

P1.2 gerçek graf duman testinde 4/4 Üsküdar ve 4/4 Kadıköy sorgusu tamamlandı.
Fakat 4 OD/ilçe güçlü ölçeklenebilirlik kanıtı değildir. E1 ana deneyindeki
18 mesafe–mutlak kot farkı–yön tabakasının her birinden gidiş/dönüş eşli OD
seçerek zor koşulları da test ediyoruz.

## Değişiklikler

- `src/evroute/p1_orneklem.py` yeni, deterministik tabakalı OD seçimi.
- `scripts/p1_gercek_dogrulama.py` içine `--secim tabakali --tohum-secim 42`.
- Sonuç CSV'sinde her rota için `orneklem_kati` sütunu; JSON'da tabaka dağılımı,
  başarısız OD'lerin tabakalara dağılımı, seçim türü/tohumu.
- Önceki `--secim duman` davranışı korunur ve varsayılandır.
- Enerji modeli, A* motoru, Pareto çekirdeği, Streamlit ve E1 verileri değişmez.

## Önce test

```
python -m pytest -q tests\test_p1_tabakali_orneklem.py tests\test_pareto_rota.py tests\test_p1_gercek.py tests\test_p1_hedef_budama.py
```

## Gerçek veri stres testi

Her ilçede **18 çift = 36 yönlü OD**, 18/18 tabaka, sigma30.

```
python -u scripts\p1_gercek_dogrulama.py --ad uskudar --secim tabakali --tohum-secim 42 --n-cift 18 --etiket tabaka1 --max-etiket 25000 --saniye 30
python -u scripts\p1_gercek_dogrulama.py --ad kadikoy --secim tabakali --tohum-secim 42 --n-cift 18 --etiket tabaka1 --max-etiket 25000 --saniye 30
```

**Başarı kapısı:** Her iki ilçede 36/36, hiç etiket/süre sınırı aşımı yok,
Pareto hızlı ve eko uçları A* ile uyumlu. GECMEDI olursa başarısız tabakaları,
üretilen etiket sayısını ve Pareto süre dağılımını incele; sınırı doğrudan
büyütme. Bu seçim İstanbul geneli için istatistiksel temsil sağlamaz.

Yalnızca `tabaka1` adlı yeni raporlar üretilir; önceki `duman1/duman2` raporları
değişmez. `reports` altında dört rapor dosyası oluşur (sonuç CSV, özet JSON,
manifest JSON ve Pareto noktaları CSV; tam küme olmaması halinde Pareto noktaları
kısmi doğrulanan OD'lere ait olabilir).

**Not:** Model A, toplamsal enerji, referans araç; SoC, şarj, trafik yok.
'Balanced' uzlaşma kuralı halen danışman onayı bekliyor. Gerçek araç tüketimi
ölçülmemiştir.
