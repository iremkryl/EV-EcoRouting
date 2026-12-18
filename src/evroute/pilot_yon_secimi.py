"""Hazır güzergâh menüsünde gidiş/dönüşün seçili kalmasını sağlar."""
from __future__ import annotations


def ters_ornek_indeksi(examples, sec):
    """Düğümler tam tersliyse karşılık gelen seçeneği bul; yoksa None."""
    if not isinstance(sec, int) or sec < 0 or sec >= len(examples):
        return None
    _,s,t=examples[sec]
    for i,(_label,a,b) in enumerate(examples):
        if i != sec and a==t and b==s:
            return i
    return None
