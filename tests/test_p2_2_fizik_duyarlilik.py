import copy
import math

import networkx as nx
import pytest

from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.p2_2_fizik_duyarlilik import (
    VARYANTLAR, PROFILLER, varyant_araci, fizik_taramasi,
)


def graf():
    G=nx.DiGraph()
    for n,x,y,z in ((0,0,0,15),(1,140,0,19),(2,130,60,8),(3,300,0,12)):
        G.add_node(n,x=x,y=y,yukseklik_m=float(z))
    for u,v,L in ((0,1,150),(1,3,170),(0,2,145),(2,3,180),
                  (1,2,100),(3,1,170),(1,0,150),(3,2,180),
                  (2,0,145),(2,1,100)):
        G.add_edge(u,v,uzunluk_m=float(L),dh_m=G.nodes[v]['yukseklik_m']-G.nodes[u]['yukseklik_m'],
                   oklid_m=math.hypot(G.nodes[v]['x']-G.nodes[u]['x'],G.nodes[v]['y']-G.nodes[u]['y']),
                   highway='residential',maxspeed=None)
    return enerji_ozniteliklerini_ekle(G)


def test_scenarios_one_factor_at_time():
    assert len(VARYANTLAR)==11
    assert len({v.kod for v in VARYANTLAR})==11
    assert VARYANTLAR[0].alan is None
    for v in VARYANTLAR[1:]:
        new=varyant_araci(REFERANS_ARAC,v)
        assert getattr(new,v.alan)==pytest.approx(v.deger)
        assert sum(getattr(new,k)!=getattr(REFERANS_ARAC,k) for k in (
            'kutle_kg','yuvarlanma_katsayisi','cd_a_m2','tahrik_verimi','rejen_verimi',
            'yardimci_guc_w','kullanilabilir_kapasite_kwh')) == 1


def test_baseline_keeps_same_object():
    assert varyant_araci(REFERANS_ARAC,VARYANTLAR[0]) is REFERANS_ARAC


def test_rows_for_one_profile_and_two_od():
    g=graf()
    before=copy.deepcopy(dict(g[0][1]))
    rows,summary=fizik_taramasi(g,[('ileri',0,3),('geri',3,0)])
    assert len(rows)==22
    assert summary['n_satir']==22
    assert summary['n_varyant']==11
    assert g[0][1]==before
    assert len(summary['ozetler'])==11
    assert {r['kutle_profili'] for r in rows}=={'referans'}


def test_three_profile_counts_and_mass():
    rows,report=fizik_taramasi(graf(),[('ileri',0,3)],profiller=('referans','tesla','togg'))
    assert len(rows)==33
    assert report['n_profil']==3
    masses={r['kutle_profili']:r['toplam_kutle_kg'] for r in rows if r['varyant']=='l1_baz'}
    assert masses=={'referans':1800,'tesla':1906,'togg':2144}


def test_baseline_route_reopt_equal():
    rows,_=fizik_taramasi(graf(),[('ileri',0,3)])
    base=next(x for x in rows if x['varyant']=='l1_baz')
    assert base['rota_degisti'] is False
    assert base['sabit_yolda_katsayi_etkisi_wh']==pytest.approx(0)
    assert base['yeniden_optimizasyon_kazanci_wh']==pytest.approx(0)
    assert base['yeniden_optimum_wh']==pytest.approx(base['baz_enerji_wh'])


def test_reoptimization_never_worse():
    rows,_=fizik_taramasi(graf(),[('ileri',0,3),('geri',3,0)])
    for r in rows:
        assert r['yeniden_optimizasyon_kazanci_wh'] >= -1e-6
        assert math.isfinite(r['yeniden_optimum_wh'])
        assert r['sinif'] in {'AYNI_YOL','YAKIN_ESDEGER','ESIK_USTU_MODEL_FARKI'}
        if r['sinif']=='AYNI_YOL':
            assert r['rota_degisti'] is False


@pytest.mark.parametrize('od,profiles',[
    ([],('referans',)),([('x',0,0)],('referans',)),
    ([('x',0,3),('y',0,3)],('referans',)),
    ([('x',0,3)],('unknown',)),([('x',0,3)],('referans','referans')),
])
def test_invalid_arguments(od,profiles):
    with pytest.raises(ValueError):
        fizik_taramasi(graf(),od,profiller=profiles)
