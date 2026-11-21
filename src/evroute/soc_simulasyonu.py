"""Verilen bir yol üzerinde SoC simülasyonu (üst sınırda doyma ile)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from evroute.enerji_modeli import kwh_den_j


@dataclass(frozen=True)
class SocSonucu:
    soc_dizisi: tuple          # başlangıç dahil, uzunluk n+1 (oran: 0..1)
    doyma_kaybi_j: float       # %100 sınırında kaybedilen toplam enerji
    ilk_ihlal_indeksi: Optional[int]   # rezerv altına ilk düşülen kenarın indeksi

    @property
    def uygulanabilir(self) -> bool:
        return self.ilk_ihlal_indeksi is None

    @property
    def son_soc(self) -> float:
        return self.soc_dizisi[-1]


def yol_soc_simulasyonu(batarya_enerjileri_j: Sequence[float], soc_baslangic: float,
                        kapasite_kwh: float, soc_rezerv: float = 0.0) -> SocSonucu:
    if not 0.0 <= soc_baslangic <= 1.0:
        raise ValueError("soc_baslangic [0, 1] aralığında olmalı")
    if not 0.0 <= soc_rezerv < 1.0:
        raise ValueError("soc_rezerv [0, 1) aralığında olmalı")
    if kapasite_kwh <= 0:
        raise ValueError("kapasite_kwh > 0 olmalı")
    kap_j = kwh_den_j(kapasite_kwh)
    soc = soc_baslangic
    dizi = [soc]
    kayip = 0.0
    ihlal = None
    for i, e in enumerate(batarya_enerjileri_j):
        soc = soc - e / kap_j
        if soc > 1.0:
            kayip += (soc - 1.0) * kap_j
            soc = 1.0
        dizi.append(soc)
        if ihlal is None and soc < soc_rezerv - 1e-12:
            ihlal = i
    return SocSonucu(tuple(dizi), kayip, ihlal)
