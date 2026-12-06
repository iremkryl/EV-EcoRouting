# P0.1 — D5a kalite kapıları

**Kayıt tarihi:** 2026-11-30. Bu belge daha önce üretilmiş D5a terminal çıktılarından derlenmiştir; yeni bir deney yapılmadı. Aşağıdaki kararlar `docs/karar_kurallari.md` içinde önceden kayıtlı eşiklere dayanır.

## 1. Beşiktaş tünel/köprü interpolasyonu

- 22 işaretli bileşen gözlemlendi.
- Karma (tünel ve köprü etiketli) bir bileşende 2 düğüm interpolasyonla değişti.
- En büyük mutlak yükseklik farkı **65,8177 m** (ikinci düğümde yaklaşık 59,74 m).
- OSM bağlantısı: https://www.openstreetmap.org/?mlat=41.060324&mlon=29.015400#map=18/41.060324/29.015400
- Bileşende 6 düğüm, 5 yönsüz işaretli kenar ve yaklaşık 5.174,668 m toplam işaretli kenar uzunluğu vardı.
- **Karar:** Köprü interpolasyonu **kapalı**; 65,8 m değişim arazi/tablîye ayrımı kontrol edilmeden gerçek yol yüksekliği kabul edilmedi.
- Not: Akor yöntemi, gerçek kıvrımlı yol geometrisi yerine uçlar arasındaki düz çizgiyi kullanıyor. Bileşen tek bir köprü olarak tanımlanamaz.

## 2. Paralel kenar sadeleştirme

| Ölçüt | Üsküdar | Kadıköy | Ön yazılı koşul |
|---|---:|---:|---|
| Paralel grup sayısı | 50 | 14 | Bilgi |
| Atılan yol uzunluğu | 7,50915 km | 1,81448 km | Bilgi |
| Atılan km payı | **%0,640** | **%0,306** | <%1 |
| Tutulan kenarın >%10 yavaş olduğu grup payı | **%0** | **%0** | <%5 |
| Yol sınıfı farklı grup payı | %30 | %21,429 | İzlenecek |

**Karar:** Her iki koşul iki ilçede de sağlandığı için `cokluyu_tekle()` korunur. Bu, enerji-optimal alternatiflerin tam korunduğunu kanıtlamaz; hız etkisi ön elemesidir.

## 3. Hız kaynağı kalitesi

| Ölçüt | Üsküdar | Kadıköy |
|---|---:|---:|
| OSM `maxspeed` kaynaklı pay | %1,716 | %11,677 |
| Yol sınıfı hız tablosu payı | %98,243 | %88,261 |
| Genel varsayılan kullanılan pay | **%0,0410** | **%0,0621** |

**Karar:** Genel varsayılan hız payı her iki ilçede <%2; kabul koşulu sağlandı. Ancak hızların çoğu ölçülmüş trafik hızı değil **model varsayımıdır**. Trafik/işaret/sinyal etkisi ayrı duyarlılık deneyi gerektirir.

## Sonuç

D5a'nın P0.1 kapsamında takip edilen üç kapısı da **kapatıldı**. Kararlar ek bir düzeltme uygulanmadan kayda geçirildi; köprü düzeltmesi ve paralel alternatiflerin enerjiye etkisi ayrı sınırlılıklardır.

Kaynak: `scripts/capa_incele.py`, `scripts/paralel_kenar_kalitesi.py`, `scripts/gercek_enerji_grafi_olustur.py` kullanıcı terminal çıktıları. Bu çıktıların asıl JSON/TXT kayıtları `reports/` altında tutulmalıdır.
