# P2.1.1 — Başlangıç SoC duyarlılık taraması

## Amaç

P2.1 ilk gerçek ağ denemelerinde hem Üsküdar hem Kadıköy için SoC-optimum yol, TOPLAMSAL ekonomik yol ile eşleşti. Bu sonuç hata değildir; bu iki sabit OD ve %21,2 koşulu SoC'nin farklı rota seçmesine neden olmadı.

P2.1.1, aynı altı coğrafi örnek OD üzerinde başlangıç SoC'sini değiştirir. Önceden hesaplanmış σ30 L1 referans enerji grafını değiştirmez. En hızlı / en kısa / ekonomik rotalar ile SoC-optimum arasındaki uygulanabilirlik ve seçim farklarını raporlar.

### Ana parametreler

- Başlangıç SoC: %20,5, %21,0, %21,1, %21,2, %25 ve %100.
- Rezerv: %20 (bütün deneylerde sabit).
- Kullanılabilir referans batarya kapasitesi: 50 kWh.
- İlçeler: Üsküdar ve Kadıköy; varsayılan 6 yönlü coğrafi örnek OD / ilçe.
- İki bölge birlikte toplam 72 deney koşulu. Bu bir popülasyon örneklemi değildir.

### Doğruluk kontrolleri

1. Temel rota uygunken SoC-optimum rotanın bulunamaması hata olarak işaretlenir.
2. SoC-optimum varış SoC'si uygun herhangi bir temel rotanınkinden daha düşük olamaz.
3. Varış SoC değişimi = model net enerji + doyumda depolanamayan rejenerasyon.
4. Aynı OD'de başlangıç doluluğu arttığında SoC uygulanabilirliği kaybolmamalıdır.
5. SoC farklı rota üretmezse bunu başarısızlık gibi değil, gerçek bir sonuç gibi raporla.

### Notlar ve sınırlar

- Sadece batarya düğüm sonlarındaki SoC sınırlarına uyulması koşulunu kontrol eder. Uzun bir kenarın içindeki tepe SoC tüketimi dikkate alınmaz.
- Şarj, trafik, sıcaklık, gerçek Togg/Tesla parametreleri ve gerçek tüketim ölçümleri yoktur.
- L1 referans enerji grafı SoC değişince tekrar hesaplanmaz. SoC'ye bağlı araç verimliliği/azami rejenerasyon gücü şimdilik modellenmez.
- İleri aşamada E1 300 OD örnekleminden seçilmiş zor rotalarda ek stres deneyleri planlanır.

### Komutlar

```powershell
python -m pytest -q tests\test_p2_1_duyarlilik.py
python -u scripts\p2_1_soc_duyarlilik.py --ad uskudar --sigma 30 --soclar 20.5 21.0 21.1 21.2 25 100 --rezerv 20 --etiket tarama1
python -u scripts\p2_1_soc_duyarlilik.py --ad kadikoy --sigma 30 --soclar 20.5 21.0 21.1 21.2 25 100 --rezerv 20 --etiket tarama1
```

Raporlar: `reports/p2_1_duyarlilik_{ilce}_sigma30_tarama1_sonuc.csv` ve `_ozet.json`.

Raporun her SoC satırındaki `soc_opt_eko_ile_farkli` yalnızca **uygun olup yolu farklı olan** durumları sayar; SoC optimum rota bulunamadığında `null` tutulur.
