# EV-EcoRouting — Pilot v0.4.2: sol panel yön etiketi

## Sorun
Hazır güzergâh değişince veya gidiş/dönüş ters çevrilince sağ panel yeni
başlangıç/varış değerlerini gösterdiği halde sol taraftaki `st.caption`
eski senaryonun metnini göstermeye devam edebiliyordu.

## Düzeltme
`st.sidebar` içinde tek seferlik `st.caption` yerine `st.empty()` yer tutucusu
oluşturulur. Sol açıklama, **rota grafındaki gerçek başlangıç–hedef düğümleri
ve session_state seçim/etiket eşleşmesi doğrulandıktan sonra** doldurulur.
Böylece sol ve sağ panel aynı `gorunen_baslangic` / `gorunen_hedef`
değerlerini kullanır. Seçim değişmiş ancak henüz hesap yapılmamışsa eski
etiket gösterilmez.

Bu sürüm Pareto algoritmasını, süre/enerji hesaplarını, harita çizimini veya
deney sonuçlarını değiştirmez.

## Kullanım ve kontrol
1. Streamlit'i durdurup güncelleme paketini proje köküne çıkarın.
2. `python -m pytest -q tests\test_pilot_v041.py tests\test_pilot_v042.py`
3. `python -m streamlit run scripts\pilot_uygulama.py`
4. Kuzey → Güney seçin; sol ve sağda Kuzey/Güney görünmeli.
5. Yön değiştir düğmesine basın; iki panel de Güney/Kuzey göstermeli.
6. Doğu → Batı gibi başka bir hazır güzergâha geçin; eski isimler kalmamalı.

Not: Bu düzeltmenin tarayıcıdaki son davranışı proje bilgisayarında kontrol edilmelidir.
