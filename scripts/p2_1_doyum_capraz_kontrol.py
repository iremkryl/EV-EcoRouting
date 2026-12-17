"""P2.1.2: Aynı OD'de %25 ve %100 SoC optimumlarının çapraz simülasyonu."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from evroute.pilot_servis import graf_ac, ana_bilesen_dugumleri, ornek_odler
from evroute.p2_1_doyum_karsilastirma import soc_yollari_capraz_karsilastir


def main():
    p = argparse.ArgumentParser(description='P2.1.2 SoC doygunluğu karşı olgusal rota kontrolü')
    p.add_argument('--ad', choices=('uskudar', 'kadikoy'), required=True)
    p.add_argument('--sigma', type=int, choices=(0, 30, 45), default=30)
    p.add_argument('--ornek', default='Alçak → Yüksek')
    p.add_argument('--soc-dusuk', type=float, default=25.0)
    p.add_argument('--soc-yuksek', type=float, default=100.0)
    p.add_argument('--rezerv', type=float, default=20.0)
    p.add_argument('--etiket', default='karsi1')
    p.add_argument('--beklenen-kaynak', default=None)
    p.add_argument('--beklenen-hedef', default=None)
    a = p.parse_args()
    if not a.etiket or not a.etiket.replace('_', '').isalnum():
        p.error('Etiket yalnızca harf, rakam ve alt çizgi içerebilir')
    G = graf_ac(ROOT/'data'/'processed'/f'{a.ad}_enerji_dem{a.sigma}.pkl')
    odler = dict((label, (s, t)) for label,s,t in ornek_odler(G,ana_bilesen_dugumleri(G)))
    if a.ornek not in odler:
        p.error(f'Güzergâh bulunamadı: {a.ornek}. Mevcut: {list(odler)}')
    s,t = odler[a.ornek]
    if (a.beklenen_kaynak is not None and str(s) != a.beklenen_kaynak
        or a.beklenen_hedef is not None and str(t) != a.beklenen_hedef):
        raise ValueError(f'Önceki rapordaki kaynak/hedef ile uyuşmuyor: {s}->{t}')
    out = ROOT/'reports'/f'p2_1_doyum_{a.ad}_sigma{a.sigma}_{a.etiket}.json'
    if out.exists():
        raise FileExistsError(f'Rapor zaten mevcut: {out}; farklı --etiket kullan')
    sonuc = soc_yollari_capraz_karsilastir(
        G, s, t, dusuk_soc=a.soc_dusuk, yuksek_soc=a.soc_yuksek,
        rezerv=a.rezerv, kapasite=50.0)
    sonuc.update({'ilce':a.ad,'sigma_m':a.sigma,'ornek':a.ornek})
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('x',encoding='utf-8') as f:
        json.dump(sonuc,f,ensure_ascii=False,indent=2)
    low=sonuc['capraz']['dusuk_soc_opt']; high=sonuc['capraz']['yuksek_soc_opt']
    print(f'TAMAMLANDI: {a.ad} {a.ornek}; {s} -> {t}')
    print(f'Rota değişti: {sonuc["yol_degisti"]}; yorum: {sonuc["yorum"]}')
    for ad, r in (('Düşük SoC yolu',low),('Yüksek SoC yolu',high)):
        e=r['yüksekte']
        print(f'{ad}: model={e["model_net_enerji_wh"]:.2f} Wh, '
              f'batarya farkı={e["batarya_farki_wh"]:.2f} Wh, '
              f'depolanamayan rejen={e["depolanamayan_rejen_wh"]:.2f} Wh, '
              f'varış SoC={e["varis_soc_yuzde"]:.4f}%')
    print(f'RAPOR: {out}')


if __name__ == '__main__':
    main()
