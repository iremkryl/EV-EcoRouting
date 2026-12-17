# P1 — Pareto rota çekirdeği / sentetik doğrulama paketi

**Bu bir ilk prototiptir.** Ana Streamlit uygulamasına bağlanmamıştır, gerçek Üsküdar/Kadıköy grafıyla çalıştırıldığı henüz doğrulanmamıştır. Mevcut rota, enerji, P0.5 ve E1 kodlarını değiştirmez.

## Amaç

Aynı başlangıç ve hedef için iki ayrı maliyet: yolculuk süresi `sure_s` (s) ve net enerji `batarya_j` (J). Bir rota hem daha uzun sürüyor hem de daha fazla enerji tüketiyorsa başka bir rota tarafından **baskılanır**; baskılanmayan yollar Pareto kümesini oluşturur.

Çekirdek, negatif enerji kenarları nedeniyle eski `potansiyel` yaklaşımını kullanır: `w'(u,v) = w(u,v)+π(u)-π(v)`. Böylece `w' >= 0` doğrulandığında iki amaçlı etiket yöntemi kullanılabilir. Sabit başlangıç/hedef için bütün yol maliyetleri aynı sabit potansiyel kayması alır; Pareto sıralaması değişmez.

`dengeli_rota_sec` işlevi Pareto kümesinden **normalize zaman ve enerji pişmanlıklarının maksimumunu en aza indiren** uzlaşma noktasını seçer. Bu ölçüt geçici, ön tanımlı bir tasarım kararıdır; danışmanla konuşulmalıdır.

## Doğrulama ve sınırlar

- **Tam Pareto**, eps-approximation değil; belirlenen etiket sınırına gelindiğinde sahte kesin sonuç döndürmek yerine hata verir.
- Her kenarda `sure_s > 0`, indirgenmiş enerji >= 0 kontrol edilir.
- Çok etiketli yöntem büyük graflarda bellek/çalışma maliyeti yaratabilir.
- SoC, %100 doyum, rezerv, trafik, şarj ve gerçek Togg/Tesla profilleri dahil değildir.
- Gerçek graf testleri ve alternatif brute-force oracle çalışılmadan ana uygulamaya alınmamalıdır.

## Kurulum

ZIP içindeki dosyalar proje köküne çıkarılabilir. Mevcut dosyaları değiştirmez; sadece yeni `src/evroute/pareto_rota.py`, test ve doküman ekler.

```powershell
python -m pytest -q tests\test_pareto_rota.py
```

## Sonraki kapılar

1. Küçük rastgele sentetik graflarda tüm basit yolları enumerate ederek Pareto tamlık/doğruluk oracle testi.
2. Üsküdar ve Kadıköy'de başlangıç/hedefli 5–10 OD; Pareto en hızlı ve en ekonomik uçları eski motorla maliyet bazında eşleşmeli.
3. Etiket sayısı, maksimum bellek, zaman aşımı ve kapanış durumları kaydedilmeli.
4. Rota sayısı yönetilebilir ve doğruluk sağlanıyorsa Streamlit'e “Dengeli” rota eklenmeli.
5. Daha sonra araç profilleri/SoC modeline bağlanmalı; `P1` kendi başına SoC güvenliği garantisi vermez.
