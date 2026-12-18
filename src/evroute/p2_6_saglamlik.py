"""P2.6: sabit bir rotada enerji belirsizliği / SoC dayanıklılık testi.

Pozitif kenar enerjisi +delta, negatif kenarda geri kazanım -(1-delta) ile
şüpheci senaryo kurulur. Yüzdeler kalibrasyon/istatistiksel güven aralığı DEĞİLDİR.
SoC her kenarın sonunda ve batarya üst sınırında değerlendirilir.
"""
from __future__ import annotations

import math


def _sonlu_sayi(x, ad):
    if not isinstance(x,(int,float)) or not math.isfinite(float(x)):
        raise ValueError(f'{ad} sonlu sayı olmalı')
    return float(x)


def rota_soc_dayaniklilik(G,yol,*,kapasite_kwh,baslangic_soc,rezerv_soc,
                          sapmalar=(0.,0.10,0.20)):
    """Mevcut yolun nominal ve muhafazakâr kenar enerjileri altında SoC sınırını test et.

    Dönüş: ayrı senaryo satırları, en düşük düğüm-sonu SoC ve rezerv marjı.
    *Sadece sabit yol*; yeni optimum rota bulunmaz ve gerçek güvenilirlik iddia edilmez.
    """
    kapasite=_sonlu_sayi(kapasite_kwh,'kapasite_kwh')
    baslangic=_sonlu_sayi(baslangic_soc,'baslangic_soc')
    rezerv=_sonlu_sayi(rezerv_soc,'rezerv_soc')
    if kapasite<=0 or not 0<=rezerv<=baslangic<=100:
        raise ValueError('Kapasite / SoC / rezerv geçersiz')
    if not yol or len(yol)<2 or any(n not in G for n in yol):
        raise ValueError('Geçerli ve en az iki düğümlü yol gerekli')
    if not sapmalar:raise ValueError('En az bir sapma gerekli')
    kap_wh=kapasite*1000.
    satirlar=[]
    for sapma in sapmalar:
        sapma=_sonlu_sayi(sapma,'sapma')
        if not 0<=sapma<=1:raise ValueError('Sapma [0,1] aralığında olmalı')
        kalan=kap_wh*baslangic/100.
        minimum=kalan
        kayip=0.
        ihlal_kenari=None
        sonlu_mu=True
        for i,(u,v) in enumerate(zip(yol[:-1],yol[1:]),start=1):
            if not G.has_edge(u,v):raise ValueError(f'Graf kenarı eksik: {u}->{v}')
            e=_sonlu_sayi(G[u][v]['batarya_j'],'batarya_j')/3600.
            # Şüpheci varsayım: enerji ihtiyacı artar, rejenerasyon azalır.
            e=e*(1+sapma) if e>=0 else e*(1-sapma)
            yeni=kalan-e
            if yeni>kap_wh:
                kayip+=yeni-kap_wh
                yeni=kap_wh
            kalan=yeni
            minimum=min(minimum,kalan)
            if ihlal_kenari is None and kalan<kap_wh*rezerv/100.-1e-8:
                ihlal_kenari=i
            if kalan < -1e-8:sonlu_mu=False
        marj=(minimum-kap_wh*rezerv/100.)
        durum='BATARYA_BITTI' if not sonlu_mu else ('REZERV_IHLALI' if ihlal_kenari is not None else 'UYGUN')
        satirlar.append({'enerji_sapmasi_yuzde':round(100*sapma,3),
            'durum':durum,'varis_soc_yuzde':round(100*kalan/kap_wh,6),
            'min_soc_yuzde':round(100*minimum/kap_wh,6),
            'rezerv_marji_wh':round(marj,4),
            'depolanamayan_rejen_wh':round(kayip,4),
            'ilk_rezerv_ihlal_kenari':ihlal_kenari})
    return tuple(satirlar)
