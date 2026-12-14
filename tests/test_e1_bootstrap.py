"""E1 ana deney: küçük dengeli ön-denemede bootstrap aralığı yanıltıcı olmamalı."""
from __future__ import annotations

from evroute.e1_ana import main_ozet


def _kayitlar(cift_sayisi, tabaka_sayisi=18):
    satirlar = []
    for sigma in (0, 30, 45):
        for cift in range(cift_sayisi):
            for yon in ('ileri', 'donus'):
                satirlar.append({
                    'sigma_m': sigma,
                    'cift_grubu': cift,
                    'orneklem_kati': f'kat_{cift % tabaka_sayisi:02d}',
                    'kaynak': cift * 2 + (yon == 'donus'),
                    'hedef': cift * 2 + (yon == 'ileri'),
                    'tasarruf_wh': 3.0 + cift * 1.15 + (yon == 'donus') * 0.7 + sigma / 80,
                    'duz_dunya_tasarruf_wh': cift * 0.5,
                    'eko_ek_sure_dk': cift / 100,
                    'hizli_eko_ayni': 0,
                    'negatif_net_enerji': 0,
                    'tasarruf_yuzde_kosullu': 0.1,
                    'eko_yol_ozet_hash': str(cift),
                })
    return satirlar


def test_36_od_18_tabaka_ci_yok():
    ozet = main_ozet(_kayitlar(18), 30, bootstrap_n=200)
    assert ozet['n_od'] == 36
    assert ozet['ana_sigma_medyan_tasarruf_bootstrap_yuzde95_wh'] is None
    assert ozet['bootstrap_durumu'] == 'hesaplanamadi_tek_gruplu_tabaka'
    assert ozet['bootstrap_etkin_tekrar'] == 0
    assert len(ozet['bootstrap_tabaka_grup_sayilari']) == 18
    assert set(ozet['bootstrap_tabaka_grup_sayilari'].values()) == {1}
    assert ozet['sigma_ozetleri']['30']['tasarruf_medyan_wh'] > 0


def test_kismi_tek_gruplu_tabaka_ci_yok():
    ozet = main_ozet(_kayitlar(20), 30, bootstrap_n=200)
    assert ozet['ana_sigma_medyan_tasarruf_bootstrap_yuzde95_wh'] is None
    assert ozet['bootstrap_durumu'] == 'hesaplanamadi_tek_gruplu_tabaka'


def test_300_od_18_tabaka_aralik_hesaplaniyor_ve_tekrarlanabilir():
    satirlar = _kayitlar(150)
    a = main_ozet(satirlar, 30, bootstrap_n=300, bootstrap_tohum=42)
    b = main_ozet(satirlar, 30, bootstrap_n=300, bootstrap_tohum=42)
    assert a == b
    ci = a['ana_sigma_medyan_tasarruf_bootstrap_yuzde95_wh']
    assert a['n_od'] == 300
    assert a['bootstrap_durumu'] == 'hesaplandi_tabakali_cift_bootstrap'
    assert a['bootstrap_etkin_tekrar'] == 300
    assert min(a['bootstrap_tabaka_grup_sayilari'].values()) == 8
    assert ci is not None and ci[0] < ci[1]


def test_bootstrap_kapatilabilir():
    ozet = main_ozet(_kayitlar(150), 30, bootstrap_n=0)
    assert ozet['bootstrap_durumu'] == 'devre_disi'
    assert ozet['ana_sigma_medyan_tasarruf_bootstrap_yuzde95_wh'] is None
    assert ozet['bootstrap_etkin_tekrar'] == 0
