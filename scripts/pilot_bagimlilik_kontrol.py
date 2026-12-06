"""Pilot Streamlit v0 için kurulu paketlerin yalnızca import kontrolü.

Kurulum önerisi: python -m pip install "streamlit>=1.64" "streamlit-folium>=0.28" folium
Çalıştır: python scripts/pilot_bagimlilik_kontrol.py
"""
from __future__ import annotations
import sys
from importlib import import_module, metadata

MODULLER = {"streamlit": "streamlit", "streamlit-folium": "streamlit_folium", "folium": "folium", "scipy": "scipy", "networkx": "networkx", "shapely": "shapely"}


def main():
    print("Python:", sys.version.split()[0])
    missing = []
    for package, module in MODULLER.items():
        try:
            m = import_module(module)
            v = metadata.version(package)
            print(f"OK: {package} {v}")
        except (ImportError, metadata.PackageNotFoundError, Exception) as e:
            print(f"EKSIK/HATA: {package}: {type(e).__name__}: {e}")
            missing.append(package)
    if missing:
        print("KURULUM GEREKIYOR:", ", ".join(missing))
        return 1
    print("PILOT BAGIMLILIK TESTI BASARILI. Arayüzün çalışması ayrıca test edilecek.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
