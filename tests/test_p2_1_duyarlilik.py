"""P2.1.1 tarama ve rapor tutarlılığı testleri."""
from __future__ import annotations

import math
import networkx as nx
import pytest

from scripts.p2_1_soc_duyarlilik import soc_degerlerini_dogrula, tara, ozetle


def _graf():
    # Uç-nokta geçerli potansiyelli sentetik graf, SoC düşükken yokuşlu eko
    # rota rezerv ihlali yapar; alternatif rota uygundur.
    G = nx.DiGraph()
    for ad, x, y, h in (('s', 0, 0, 0), ('a', 100, 100, 200),
                        ('b', 100, -100, 0), ('t', 200, 0, 0)):
        G.add_node(ad, x=float(x), y=float(y),
                   yukseklik_m=float(h), boylam=29+x*1e-5, enlem=41+y*1e-5)
    for u, v, j, sec in [('s','a',3_800_000,20), ('a','t',-3_350_000,20),
                         ('s','b',350_000,10), ('b','t',350_000,10)]:
        dh = G.nodes[v]['yukseklik_m'] - G.nodes[u]['yukseklik_m']
        G.add_edge(u, v, batarya_j=float(j), uzunluk_m=100., sure_s=float(sec),
                   dh_m=dh, hiz_kmh=30., oklid_m=math.hypot(
                       G.nodes[v]['x']-G.nodes[u]['x'], G.nodes[v]['y']-G.nodes[u]['y']))
    return G


def test_soc_degerleri_siralanir_ve_tekrari_atilir():
    assert soc_degerlerini_dogrula([100, 20.5, 25, 25], 20) == (20.5, 25., 100.)


@pytest.mark.parametrize('soclar,rezerv', [([],20), ([19],20), ([101],20),
                                          ([math.nan],20), ([20],math.nan)])
def test_gecersiz_soc_icin_hata(soclar, rezerv):
    with pytest.raises(ValueError):
        soc_degerlerini_dogrula(soclar, rezerv)


def test_dusuk_soc_eco_degistirir_yuksek_soc_eco_ile_esitler():
    satirlar = tara(_graf(), [('Sentetik','s','t')], [20.5, 25.], 20., 50.)
    assert len(satirlar) == 2
    dusuk,yuksek = satirlar
    assert dusuk['soc_opt_durum'] == 'UYGUN'
    assert dusuk['eko_durum'] == 'REZERV_ALTINA_INDI'
    assert dusuk['soc_opt_eko_ile_ayni'] is False
    assert yuksek['soc_opt_eko_ile_ayni'] is True
    assert yuksek['soc_opt_varis_yuzde'] > dusuk['soc_opt_varis_yuzde']
    assert ozetle(satirlar)['soc_durumlari']['20.5']['soc_opt_eko_ile_farkli'] == 1


def test_rota_yok_ve_batarya_kayip_uyumu():
    satirlar = tara(_graf(), [('Sentetik','s','t')], [20., 20.1, 100.], 20., 50.)
    assert satirlar[0]['soc_opt_durum'] == 'ROTA_YOK'
    assert satirlar[1]['soc_opt_durum'] == 'ROTA_YOK'
    assert satirlar[-1]['soc_opt_durum'] == 'UYGUN'
    rapor = ozetle(satirlar)
    assert rapor['soc_durumlari']['20']['soc_opt_rota_yok'] == 1
    assert rapor['soc_durumlari']['100']['soc_opt_uygun'] == 1


def test_artan_soc_ile_dusen_uygunluk_yakalanir():
    rows = [
        {'ornek':'X','baslangic_soc_yuzde':20.,'soc_opt_durum':'UYGUN',
         'soc_opt_varis_yuzde':20.,'hizli_durum':'UYGUN','kisa_durum':'UYGUN',
         'eko_durum':'UYGUN','soc_opt_eko_ile_ayni':True,
         'soc_opt_tum_temel_rotalardan_farkli':False,'soc_opt_depolanamayan_rejen_wh':0.,
         'soc_opt_minimum_yuzde':20.},
        {'ornek':'X','baslangic_soc_yuzde':21.,'soc_opt_durum':'ROTA_YOK',
         'soc_opt_varis_yuzde':None,'hizli_durum':'REZERV_ALTINA_INDI',
         'kisa_durum':'REZERV_ALTINA_INDI','eko_durum':'REZERV_ALTINA_INDI',
         'soc_opt_eko_ile_ayni':None,'soc_opt_tum_temel_rotalardan_farkli':None,
         'soc_opt_depolanamayan_rejen_wh':None,'soc_opt_minimum_yuzde':None},
    ]
    with pytest.raises(AssertionError, match='uygunluk'):
        ozetle(rows)
