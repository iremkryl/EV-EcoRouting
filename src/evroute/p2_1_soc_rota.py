"""P2.1: mevcut L1 enerji grafında rezerv/doyum kısıtlı varış SoC optimizasyonu.

Önceki soc_kisitli_yol.py çekirdeğini ve P2.0 kenar-bazlı SoC kontrolünü
birleştirir. Başka bir enerji modeli ya da şarj istasyonu modeli değildir.
"""
from __future__ import annotations

import math

import networkx as nx

from evroute.enerji_modeli import YERCEKIMI, REFERANS_ARAC
from evroute.soc_kisitli_yol import soc_kisitli_en_iyi_yol
from evroute.soc_simulasyon import yol_soc_kontrolu


def _parametre_kontrolu(G, kaynak, hedef, *, kutle_kg, kapasite_kwh, baslangic_soc_yuzde,
                        rezerv_soc_yuzde):
    if not isinstance(G, nx.DiGraph) or G.is_multigraph():
        raise ValueError('Yönlü, çoklu olmayan NetworkX DiGraph gerekli')
    if kaynak not in G or hedef not in G:
        raise ValueError('Kaynak veya hedef graf üzerinde yok')
    for ad, x in (('kutle_kg', kutle_kg), ('kapasite_kwh', kapasite_kwh),
                  ('baslangic_soc_yuzde', baslangic_soc_yuzde),
                  ('rezerv_soc_yuzde', rezerv_soc_yuzde)):
        if not isinstance(x, (int, float)) or not math.isfinite(x):
            raise ValueError(f'{ad} sonlu sayı olmalı')
    if kutle_kg <= 0 or kapasite_kwh <= 0:
        raise ValueError('Kütle ve kapasite pozitif olmalı')
    if not 0 <= rezerv_soc_yuzde <= baslangic_soc_yuzde <= 100:
        raise ValueError('0 <= rezerv <= başlangıç SoC <= 100 olmalı')


def _potansiyel_kontrolu(G, kutle_kg):
    """Ön koşul ihlalinde algoritmanın doğru olduğu iddiasıyla sonuç verme."""
    pi = {}
    for n, d in G.nodes(data=True):
        try:
            h = float(d['yukseklik_m'])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f'{n}: yükseklik bilgisi bulunamadı') from exc
        if not math.isfinite(h):
            raise ValueError(f'{n}: yükseklik sonlu değil')
        pi[n] = kutle_kg * YERCEKIMI * h
    for u, v, d in G.edges(data=True):
        try:
            e = float(d['batarya_j'])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f'{u}->{v}: batarya_j eksik') from exc
        if not math.isfinite(e):
            raise ValueError(f'{u}->{v}: batarya_j sonlu değil')
        if e + pi[u] - pi[v] < -1e-6:
            raise ValueError(f'{u}->{v}: negatif indirgenmiş enerji; SoC-Dijkstra ön koşulu sağlanmıyor')


def soc_en_iyi_rota(G, kaynak, hedef, *, baslangic_soc_yuzde: float,
                     rezerv_soc_yuzde: float = 20.0, kapasite_kwh: float = 50.0,
                     kutle_kg: float = REFERANS_ARAC.kutle_kg) -> dict:
    """Rezervi her düğümde koruyarak varış SoC'sini maksimize eder.

    Pozitif/negatif net kenar enerji değerleri Joule cinsindedir.
    Uygulanabilir rota yoksa durum=ROTA_YOK döner; asla TOPLAMSAL optimumu
    otomatik olarak SoC-uygun kabul etmez. Şarj ve kenar içi SoC yoktur.
    """
    _parametre_kontrolu(G, kaynak, hedef, kutle_kg=kutle_kg, kapasite_kwh=kapasite_kwh,
                        baslangic_soc_yuzde=baslangic_soc_yuzde,
                        rezerv_soc_yuzde=rezerv_soc_yuzde)
    _potansiyel_kontrolu(G, kutle_kg)
    sonuc = soc_kisitli_en_iyi_yol(
        G, kaynak, hedef, kutle_kg=kutle_kg, kapasite_kwh=kapasite_kwh,
        soc_baslangic=baslangic_soc_yuzde / 100.0,
        soc_rezerv=rezerv_soc_yuzde / 100.0)
    if sonuc is None:
        return {'durum': 'ROTA_YOK', 'yol': None, 'varis_soc_yuzde': None,
                'ziyaret_edilen': None, 'uyari': 'Rezervi koruyan şarjsız yol bulunamadı.'}
    kontrol = yol_soc_kontrolu(G, sonuc.yol, kullanilabilir_kapasite_kwh=kapasite_kwh,
                              baslangic_soc_yuzde=baslangic_soc_yuzde,
                              rezerv_soc_yuzde=rezerv_soc_yuzde)
    if not kontrol.tamamlandi or kontrol.varis_soc_yuzde is None:
        raise AssertionError('SoC araması ile kenar-bazlı kontrol uyuşmuyor')
    if not math.isclose(kontrol.varis_soc_yuzde, sonuc.varis_soc * 100,
                        rel_tol=1e-9, abs_tol=1e-7):
        raise AssertionError('Varış SoC değerleri uyuşmuyor')
    return {
        'durum': 'UYGUN', 'yol': sonuc.yol,
        'varis_soc_yuzde': kontrol.varis_soc_yuzde,
        'en_dusuk_soc_yuzde': kontrol.en_dusuk_soc_yuzde,
        'depolanamayan_rejen_wh': kontrol.toplam_depolanan_rejen_kaybi_wh,
        'model_net_enerji_wh': kontrol.toplam_model_net_enerji_wh,
        'ziyaret_edilen': sonuc.ziyaret_edilen,
        'uyari': 'Sadece düğüm sonunda rezerv kontrolü; şarj/kenar içi SoC modellenmez.',
    }
