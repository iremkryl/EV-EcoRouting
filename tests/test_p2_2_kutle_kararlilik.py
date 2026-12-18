import copy
import math
import networkx as nx
import pytest

from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.p2_2_kutle_kararlilik import (
    TANIMLAR, deneyi_hesapla, yakin_esit_esigi_wh, yol_kimligi,
)
from evroute.p2_2_kutle_karsilastirma import karsilastir


def graf():
    g=nx.DiGraph()
    for u,x,y,z in ((0,0,0,50),(1,100,10,62),(2,140,-10,42),(3,300,0,50)):
        g.add_node(u, x=float(x), y=float(y), yukseklik_m=float(z))
    for u,v,L in ((0,1,110),(1,3,220),(0,2,150),(2,3,180),(1,2,120),
                  (3,1,220),(1,0,110),(3,2,180),(2,0,150),(2,1,120)):
        g.add_edge(u,v,uzunluk_m=float(L),
                   dh_m=g.nodes[v]['yukseklik_m']-g.nodes[u]['yukseklik_m'],
                   oklid_m=math.hypot(g.nodes[v]['x']-g.nodes[u]['x'],g.nodes[v]['y']-g.nodes[u]['y']),
                   highway='residential',maxspeed=None)
    return enerji_ozniteliklerini_ekle(g)


def test_eight_pre_registered_scenarios():
    assert len(TANIMLAR) == 8
    assert len({t.etiket for t in TANIMLAR}) == 8


def test_equality_threshold():
    assert yakin_esit_esigi_wh(390.487) == pytest.approx(0.5)
    assert yakin_esit_esigi_wh(1000.0) == pytest.approx(1.0)
    assert yakin_esit_esigi_wh(-2000) == pytest.approx(2.0)


@pytest.mark.parametrize('a,b', [(-1,0.001),(0.5,-0.1),(math.nan,0.001),(0.5,math.inf)])
def test_invalid_threshold(a,b):
    with pytest.raises(ValueError): yakin_esit_esigi_wh(5,mutlak_wh=a,goreli_oran=b)


def test_hash_stable():
    assert yol_kimligi([1,2,3]) == yol_kimligi((1,2,3))
    assert yol_kimligi([3,2,1]) != yol_kimligi([1,2,3])


def test_report_row_count_and_original_unchanged():
    g=graf()
    data=copy.deepcopy(dict(g[0][1]))
    rows,report=deneyi_hesapla(g,[('bir',0,3),('iki',3,0)])
    assert len(rows) == 16 and report['n_satir'] == 16 and report['n_od'] == 2
    assert g[0][1] == data
    assert {r['senaryo'] for r in rows} == {t.etiket for t in TANIMLAR}
    assert len(report['ozetler']) == 8


def test_reference_match_prior_p22():
    g=graf()
    old=karsilastir(g,0,3)
    new,_=deneyi_hesapla(g,[('bir',0,3)])
    lookup={r['senaryo']:r for r in new}
    for name,key in [('referans','referans'),('togg_t10x_v2_2025','togg_orta'),('tesla_modely_rwd_2026','tesla')]:
        o=next(r for r in old['sonuclar'] if r['kod']==name)
        assert lookup[key]['yeniden_optimum_wh'] == pytest.approx(o['yeniden_optimize_eko_wh'])
        assert lookup[key]['sabit_yol_wh'] == pytest.approx(o['ref_eko_yolda_wh'])


def test_reference_route_unchanged():
    rows,_=deneyi_hesapla(graf(),[('bir',0,3)])
    base=next(r for r in rows if r['senaryo']=='referans')
    assert not base['rota_degisti']
    assert base['rota_degisim_sinifi']=='AYNI_YOL'
    assert base['yeniden_optimizasyon_kazanci_wh']==pytest.approx(0)


def test_reopt_never_worse_and_classification():
    rows,_=deneyi_hesapla(graf(),[('bir',0,3),('iki',3,0)])
    for r in rows:
        assert r['yeniden_optimizasyon_kazanci_wh'] >= -1e-6
        assert r['rota_degisim_sinifi'] in {'AYNI_YOL','YAKIN_ESDEGER','ANLAMLI_MODEL_FARKI'}
        if r['rota_degisim_sinifi']=='YAKIN_ESDEGER':
            assert r['rota_degisti'] and r['yeniden_optimizasyon_kazanci_wh'] <= r['yakin_esdeger_esik_wh']


def test_invalid_od():
    with pytest.raises(ValueError): deneyi_hesapla(graf(),[])
    with pytest.raises(ValueError): deneyi_hesapla(graf(),[('x',0,0)])
    with pytest.raises(ValueError): deneyi_hesapla(graf(),[('x',0,3),('y',0,3)])


def test_togg_mass_range_and_payload():
    rows,_=deneyi_hesapla(graf(),[('x',0,3)])
    masses={r['senaryo']:r['toplam_kutle_kg'] for r in rows}
    assert masses['togg_alt']==2126
    assert masses['togg_orta']==2144
    assert masses['togg_ust']==2162
    assert masses['togg_orta_yuk75']==2219
    assert masses['tesla_yuk75']==1981
    assert masses['referans_yuk75']==1875
