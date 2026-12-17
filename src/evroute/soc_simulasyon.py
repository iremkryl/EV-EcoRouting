"""P2.0 SoC kontrolü: VAR OLAN bir yolu, kenar bazında batarya kısıtlarıyla yürütür.

ÖNEMLİ: Bu, SoC farkında *rota arama* algoritması DEĞİLDİR.
Net kenar enerjisi (batarya_j) mevcut referans fizik modelinden gelir.
Kenar içindeki alt tüketim/rejenerasyon dalgalanmaları modellenmez.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class SocAdimi:
    no: int
    kaynak: object
    hedef: object
    kenar_enerjisi_wh: float
    giris_soc_yuzde: float
    cikis_soc_yuzde: float
    sinirda_kayip_rejen_wh: float


@dataclass(frozen=True)
class SocSonucu:
    durum: str  # UYGUN, REZERV_ALTINA_INDI, BATARYA_YETMEDI
    tamamlandi: bool
    baslangic_soc_yuzde: float
    rezerv_soc_yuzde: float
    varis_soc_yuzde: float | None
    en_dusuk_soc_yuzde: float
    toplam_model_net_enerji_wh: float
    toplam_depolanan_rejen_kaybi_wh: float
    ihlal_kenari: tuple[object, object] | None
    adimlar: tuple[SocAdimi, ...]


def _yuzde(deger_wh: float, kapasite_wh: float) -> float:
    return 100.0 * deger_wh / kapasite_wh


def yol_soc_kontrolu(G, yol, *, kullanilabilir_kapasite_kwh: float,
                     baslangic_soc_yuzde: float, rezerv_soc_yuzde: float = 20.0) -> SocSonucu:
    """Yolun her tamamlanmış kenarından sonra SoC sınırlarını doğrular.

    Batarya 100%'deyken negatif net kenar enerjisinin depolanamayan bölümü kayıp
    sayılır; ileride enerji 'kredisi' olarak kullanılamaz. İhlalde kalan yol
    simüle edilmez; varış SoC'si None döner.
    """
    degerler = (kullanilabilir_kapasite_kwh, baslangic_soc_yuzde, rezerv_soc_yuzde)
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in degerler):
        raise ValueError('Kapasite ve SoC sonlu sayı olmalı')
    if kullanilabilir_kapasite_kwh <= 0:
        raise ValueError('Kapasite > 0 olmalı')
    if not (0 <= rezerv_soc_yuzde <= baslangic_soc_yuzde <= 100):
        raise ValueError('0 <= rezerv <= başlangıç SoC <= 100 olmalı')
    yol = tuple(yol)
    if not yol:
        raise ValueError('Yol boş olamaz')
    kapasite_wh = 1000.0 * kullanilabilir_kapasite_kwh
    kalan = kapasite_wh * baslangic_soc_yuzde / 100.0
    rezerv_wh = kapasite_wh * rezerv_soc_yuzde / 100.0
    min_soc = baslangic_soc_yuzde
    kayip_top = 0.0
    net_top = 0.0
    adimlar = []
    for i, (u, v) in enumerate(zip(yol[:-1], yol[1:]), 1):
        try:
            enerji_j = float(G[u][v]['batarya_j'])
        except (KeyError, TypeError) as exc:
            raise ValueError(f'{u}->{v}: batarya_j kenar bilgisi yok') from exc
        if not math.isfinite(enerji_j):
            raise ValueError(f'{u}->{v}: batarya_j sonlu değil')
        enerji_wh = enerji_j / 3600.0
        aday_kalan = kalan - enerji_wh
        # Geçerli SoC sınırları dışında devam etmeyelim.
        if aday_kalan < -1e-9:
            return SocSonucu('BATARYA_YETMEDI', False, baslangic_soc_yuzde,
                            rezerv_soc_yuzde, None, min_soc, net_top, kayip_top,
                            (u, v), tuple(adimlar))
        if aday_kalan < rezerv_wh - 1e-9:
            return SocSonucu('REZERV_ALTINA_INDI', False, baslangic_soc_yuzde,
                            rezerv_soc_yuzde, None, min_soc, net_top, kayip_top,
                            (u, v), tuple(adimlar))
        depolanamayan_wh = max(0.0, aday_kalan - kapasite_wh)
        yeni_kalan = min(kapasite_wh, aday_kalan)
        adimlar.append(SocAdimi(i, u, v, enerji_wh, _yuzde(kalan, kapasite_wh),
                                _yuzde(yeni_kalan, kapasite_wh), depolanamayan_wh))
        kayip_top += depolanamayan_wh
        net_top += enerji_wh
        kalan = yeni_kalan
        min_soc = min(min_soc, _yuzde(kalan, kapasite_wh))
    return SocSonucu('UYGUN', True, baslangic_soc_yuzde, rezerv_soc_yuzde,
                    _yuzde(kalan, kapasite_wh), min_soc, net_top, kayip_top,
                    None, tuple(adimlar))
