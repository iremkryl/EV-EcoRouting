"""Yol sınıfına göre VARSAYIMSAL serbest akış hızı tablosu ve OSM maxspeed ayrıştırma.

DİKKAT: Tablodaki değerler ÖLÇÜM DEĞİL, belgelenmiş MODEL VARSAYIMLARIDIR (trafik, sinyal ve
yoğunluk yok). Sonuçlar hız senaryosuna duyarlıdır; E aşamasında duyarlılık analizi yapılacaktır.
"""
from __future__ import annotations

import ast
import re

VARSAYILAN_HIZ_KMH = {
    "motorway": 80.0, "motorway_link": 50.0,
    "trunk": 70.0, "trunk_link": 45.0,
    "primary": 50.0, "primary_link": 35.0,
    "secondary": 40.0, "secondary_link": 30.0,
    "tertiary": 35.0, "tertiary_link": 25.0,
    "unclassified": 30.0, "residential": 30.0,
    "living_street": 10.0, "service": 20.0, "road": 30.0,
}
GENEL_VARSAYILAN_KMH = 30.0
_FALSY = {"no", "false", "0", ""}
_MAXSPEED = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(mph|km/h|kmh|kph)?\s*$", re.IGNORECASE)


def _liste_ac(v):
    """list/tuple, liste görünümlü metin ("['a', 'b']") ya da tekil değer -> liste."""
    if v is None:
        return []
    if isinstance(v, (list, tuple, set)):
        return list(v)
    if isinstance(v, str):
        s = v.strip()
        if s.startswith("[") and s.endswith("]"):
            try:
                x = ast.literal_eval(s)
                if isinstance(x, (list, tuple)):
                    return list(x)
            except (ValueError, SyntaxError):
                pass
        return [s]
    return [v]


def etiket_var_mi(v) -> bool:
    """tunnel/bridge gibi etiketler: 'yes', 'viaduct' ... True; None/'no'/'' False."""
    vals = [str(x).strip().lower() for x in _liste_ac(v) if x is not None]
    return bool(vals) and not all(x in _FALSY for x in vals)


def ilk_highway(d):
    for x in _liste_ac(d.get("highway")):
        return str(x).strip()
    return None


def _tek_maxspeed(v):
    m = _MAXSPEED.match(str(v))
    if not m:
        return None
    deger = float(m.group(1))
    if m.group(2) and m.group(2).lower() == "mph":
        deger *= 1.609344
    return deger if 5.0 <= deger <= 130.0 else None


def maxspeed_ayristir(v):
    """OSM maxspeed -> km/h (liste ise en küçük geçerli değer); geçersizse None."""
    adaylar = [a for a in (_tek_maxspeed(x) for x in _liste_ac(v)) if a is not None]
    return min(adaylar) if adaylar else None


def hiz_belirle(d):
    """Kenar özniteliklerinden (hiz_kmh, kaynak). kaynak: 'osm' | 'tablo' | 'varsayilan'."""
    ms = maxspeed_ayristir(d.get("maxspeed"))
    if ms is not None:
        return ms, "osm"
    for hw in _liste_ac(d.get("highway")):
        hiz = VARSAYILAN_HIZ_KMH.get(str(hw).strip())
        if hiz is not None:
            return hiz, "tablo"
    return GENEL_VARSAYILAN_KMH, "varsayilan"
