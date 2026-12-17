"""Mevcut model A grafı üzerinde önceden bulunan rotaların SoC uygunluğunu kontrol eder.

Örnek:
 python scripts/p2_0_soc_on_kontrol.py --ad uskudar --sigma 30 --soc 21 --rezerv 20

Togg/Tesla katalog kaydı ayrı tutulur: bu script hâlâ referans araç grafını kullanır.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from evroute.arac_profilleri import KATALOG, profil_getir, soc_icin_kapasite
from evroute.pilot_servis import graf_ac, ana_bilesen_dugumleri, ornek_odler, rota_hesapla
from evroute.soc_simulasyon import yol_soc_kontrolu


def main():
    ap = argparse.ArgumentParser(description='P2.0 — mevcut referans rota için SoC kontrolü')
    ap.add_argument('--ad', choices=('uskudar', 'kadikoy'), default='uskudar')
    ap.add_argument('--sigma', choices=(0, 30, 45), type=int, default=30)
    ap.add_argument('--soc', type=float, default=25.0)
    ap.add_argument('--rezerv', type=float, default=20.0)
    ap.add_argument('--ornek', default='Doğu → Batı', help='Grafın hazır senaryo adı')
    ap.add_argument('--araclari-goster', action='store_true', help='Katalog profillerini yazdır ve çık')
    args = ap.parse_args()
    if args.araclari_goster:
        for p in KATALOG.values():
            print(json.dumps(asdict(p), ensure_ascii=False, indent=2))
        return

    g_path = ROOT / 'data' / 'processed' / f'{args.ad}_enerji_dem{args.sigma}.pkl'
    G = graf_ac(g_path)
    ornekler = ornek_odler(G, ana_bilesen_dugumleri(G))
    bulunan = next(((s, t) for ad, s, t in ornekler if ad == args.ornek), None)
    if bulunan is None:
        raise ValueError(f'Örnek bulunamadı: {args.ornek}. Seçenekler: {[x[0] for x in ornekler]}')
    s, t = bulunan
    hesap = rota_hesapla(G, s, t)
    kap = soc_icin_kapasite(profil_getir('referans'))
    print(f'P2.0 — {args.ad}, sigma={args.sigma}, rota={args.ornek}, SoC={args.soc}%, rezerv={args.rezerv}%')
    print('UYARI: Togg/Tesla fizik verisi DEĞİL, eski L1 referans enerji grafı. SoC ön-kontrolüdür.')
    for tur, rota in hesap['rotalar'].items():
        sonuc = yol_soc_kontrolu(G, rota['yol'], kullanilabilir_kapasite_kwh=kap,
                                baslangic_soc_yuzde=args.soc, rezerv_soc_yuzde=args.rezerv)
        varis = f'{sonuc.varis_soc_yuzde:.3f}%' if sonuc.varis_soc_yuzde is not None else '—'
        print(f'{tur:6s} | {sonuc.durum:22s} | model net={rota["enerji_wh"]:.2f} Wh '
              f'| varış SoC={varis} | depolanamayan rejen={sonuc.toplam_depolanan_rejen_kaybi_wh:.2f} Wh')
    print('NOT: Bu kontrol rota SEÇMEZ. P2.1 için SoC-durumlu arama ayrı geliştirilecek.')


if __name__ == '__main__':
    main()
