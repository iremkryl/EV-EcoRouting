# Post-hoc / keşifsel ölçüt kaydı — SCR

**Eklenme gerekçesi:** D5b deney sonuçları görüldükten sonra, normalize pişmanlık `R / D` tasarruf potansiyelinin ne kadarının kaybedildiğini göstermediği için Claude'un eleştirel değerlendirmesinde SCR önerildi. Bu nedenle **önceden belirlenmiş doğrulayıcı ölçüt değil**, sonuçlardan sonra eklenen **keşifsel ölçüt** olarak kullanılacaktır.

Tanımlar: sentetik doğru arazide en hızlı yol enerjisi `E_hizli`; gerçek minimum enerjili yol `E_opt`; yanlış/gerçek DEM tahmininde seçilen ekonomik yolun **doğru arazideki** enerjisi `E_secilen`; `D_hizli` hızlı yolun düz-yeryüzü eşdeğer enerjisi.

`SCR = (E_hizli - E_secilen) / (E_hizli - E_opt)`.

**Kapsam koşulu:** `T* = E_hizli - E_opt >= τ·D_hizli`, burada `τ=0.02`. T* küçükse payda kararsız olduğundan SCR `None` raporlanır; çıkarılan OD payı hesaplanır. SCR kırpılmaz; yanlış seçilen rota hızlı rotadan fazla enerji tüketirse SCR negatiftir. İdeal `SCR=1`, hızlı rotayı seçmek `SCR=0` verir. Bu tanımlar yalnızca doğru arazi bilinen P0.3 sentetik deneyinde doğrulanabilir.

**Sürüm disiplini:** Bu belgedeki değişiklik, daha önceki D5 karar kurallarının parçasıymış gibi gösterilmeyecek. Gerekirse bu belge **ayrı bir Git commit'iyle** `docs: P0.3 post-hoc SCR keşifsel ölçütünü belgele` olarak kaydedilecek. P0.3 deney sonuçları elde edilmeden başka eşik düzenlemesi yapılmayacak. Danışmanın τ ve ölçüt kapsamı için onayı bekleniyor.
