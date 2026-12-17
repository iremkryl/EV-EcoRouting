# Streamlit Pilot v0.4.1 — gidiş–dönüş ekran tutarlılığı

Bu güncelleme **yalnızca arayüz yönetimine** yöneliktir. Pareto çekirdeği,
enerji modeli, E1/P0.5 deney sonuçları ve mevcut graf verileri değiştirilmedi.

## Gözlenen durum

v0.4 ekran görüntüsünde soldaki yön **Batı → Doğu** iken sağda
**Doğu → Batı** rotasının eski özeti görünüyordu. Bunun Streamlit yeniden çizimi
sırasında geçici görüntü olup olmadığı yalnızca statik ekranla anlaşılamaz.

## Alınan önlemler

1. Gidiş/dönüş düğmesi, `on_click` callback'i ile yönü **ana sayfa yeniden
   çalıştırılmadan önce** değiştirir.
2. Eski rota seçimi, başlangıç/varış etiketleri ve Bellman-Ford oracle sonucu
   geçersiz kılınır. Aynı kullanıcı tıklamasında yeni rota otomatik hesaplanır.
3. Hesaplama öncesinde son seçim **düğüm + DEM + etiket** eşleşmesi doğrulanır.
4. Hesaplanan rota sonuçlarının `baslangic` ve `hedef` düğümleri aktif
   seçimle uyuşmuyorsa harita ve metrikler **gösterilmez**.
5. Pareto, mevcut üç temel rota, DEM duyarlılığı ve CSV çıktıları değişmez.

## Kabul kontrolü

- Üsküdar, Doğu → Batı, 30 m yumuşatma, dengeli rota açık.
- Başlangıç Doğu / Varış Batı isimleri ve haritadaki mavi/pembe işaretler
  aynı yönde görünmeli.
- Gidiş/dönüş düğmesine **bir kez** bas. Yeni hesap sonrası sol ve sağ
  etiketler Başlangıç Batı / Varış Doğu olmalı ve haritadaki başlangıç işareti
  batıya geçmeli. Tablo ve Pareto grafiği yeniden hesaplanmalı.
- Düğmeye tekrar basınca Doğu → Batı geri gelmeli.
- Yalnız hazır güzergâh değişirse sonuç alanında eski rota yerine yeniden
  hesaplama uyarısı görünmeli.

Bu değişiklik gerçek yol grafı ile tarayıcıda kullanıcı tarafından
son bir kez sınanacaktır.
