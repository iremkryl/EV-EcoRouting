"""P1.3: E1 ana deneyinden eşli, tabaka-kapsayıcı Pareto stres örneklemi.

Bu örnekleme İstanbul yolculuklarını temsil etmeyi amaçlamaz. Mevcut E1
18 mesafe/kot/yön tabakasının her birini eşit biçimde sınamak içindir.
"""
from __future__ import annotations

from collections import defaultdict
import math
import random
from typing import Iterable, Mapping


def tabakali_cift_sec(e1_satirlari: Iterable[Mapping], n_cift: int, *, tohum: int = 42):
    """σ30'daki eşli OD gruplarından her tabakayı kapsayan tekrar edilebilir seçim.

    Tabaka başına örnek seçimi sıra-bağımsızdır, çünkü adayları seçmeden önce
    deterministik sıralarız. Her ikili grupta ileri/dönüş mutlaka birlikte kalır.
    n_cift, mevcut tabaka sayısından küçükse sessiz kısmi kapsama sunulmaz.
    """
    if isinstance(n_cift, bool) or not isinstance(n_cift, int) or n_cift < 1:
        raise ValueError('n_cift pozitif tamsayı olmalı')
    if isinstance(tohum, bool) or not isinstance(tohum, int):
        raise ValueError('tohum tamsayı olmalı')
    gruplar: dict[str, list] = defaultdict(list)
    for r in e1_satirlari:
        if float(r['sigma_m']) == 30.0:
            grup = str(r['cift_grubu'])
            if not grup:
                raise ValueError('Boş çift grubu bulunamaz')
            gruplar[grup].append(r)
    if not gruplar:
        raise ValueError('σ30 için E1 çifti bulunamadı')
    katlar: dict[str, list] = defaultdict(list)
    for grup, satirlar in gruplar.items():
        if len(satirlar) != 2 or {r['yon'] for r in satirlar} != {'ileri','donus'}:
            raise ValueError(f'E1 çift grubu eksik veya tekrarlı: {grup}')
        ileri, donus = sorted(satirlar, key=lambda r: 0 if r['yon'] == 'ileri' else 1)
        if (str(ileri['kaynak']) != str(donus['hedef']) or
                str(ileri['hedef']) != str(donus['kaynak']) or
                str(ileri['kaynak']) == str(ileri['hedef'])):
            raise ValueError(f'E1 ters yön düğümleri uyuşmuyor: {grup}')
        kat = str(ileri.get('orneklem_kati', ''))
        if not kat or kat != str(donus.get('orneklem_kati', '')):
            raise ValueError(f'E1 tabaka etiketi eksik/tutarsız: {grup}')
        uzaklik = float(ileri['kus_ucusu_m'])
        if not math.isfinite(uzaklik) or uzaklik < 0 or not math.isclose(
                uzaklik, float(donus['kus_ucusu_m']), rel_tol=1e-9, abs_tol=1e-6):
            raise ValueError(f'E1 çift mesafesi hatalı: {grup}')
        katlar[kat].append((uzaklik, grup, ileri, donus))
    if n_cift < len(katlar):
        raise ValueError(f'Tam tabaka kapsaması için n_cift >= {len(katlar)} olmalı')
    if n_cift > len(gruplar):
        raise ValueError(f'İstenen {n_cift} çift için yalnızca {len(gruplar)} mevcut')

    rng = random.Random(tohum)
    for kat in sorted(katlar):
        katlar[kat].sort(key=lambda e:(e[0], e[1]))
        rng.shuffle(katlar[kat])
    indeksler = {kat: 0 for kat in katlar}
    secilen = []
    # Her tabakadan birer çift al; ardından ikinci, üçüncü ... tura geç.
    while len(secilen) < n_cift:
        eklendi = False
        for kat in sorted(katlar):
            i = indeksler[kat]
            if i < len(katlar[kat]) and len(secilen) < n_cift:
                secilen.append(katlar[kat][i])
                indeksler[kat] += 1
                eklendi = True
        if not eklendi:
            raise AssertionError('Tabakalı örnekleme ilerleyemedi')
    return [dict(r) for _, _, ileri, donus in secilen for r in (ileri, donus)]
