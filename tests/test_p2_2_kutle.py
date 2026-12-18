import math
import networkx as nx
import pytest

from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.p2_2_kutle_senaryolari import kutle_senaryosu, soc_araci_al
from evroute.p2_2_kutle_karsilastirma import tekrar_enerji_grafi, karsilastir


def _graf():
    g=nx.DiGraph()
    for u,x,y,h in ((0,0,0,50),(1,100,10,62),(2,140,-10,42),(3,300,0,50)):
        g.add_node(u,x=float(x),y=float(y),yukseklik_m=float(h))
    for u,v,L in ((0,1,110),(1,3,220),(0,2,150),(2,3,180),(1,2,120),
                  (3,1,220),(1,0,110),(3,2,180),(2,0,150),(2,1,120)):
        g.add_edge(u,v,uzunluk_m=float(L),dh_m=g.nodes[v]['yukseklik_m']-g.nodes[u]['yukseklik_m'],
                   oklid_m=math.hypot(g.nodes[v]['x']-g.nodes[u]['x'],g.nodes[v]['y']-g.nodes[u]['y']),
                   highway='residential', maxspeed=None)
    return enerji_ozniteliklerini_ekle(g)


def test_katalog_kutleleri_ve_orta_noktasi():
    assert kutle_senaryosu('referans').kutle_kg == 1800
    assert kutle_senaryosu('togg_t10x_v2_2025').kutle_kg == 2144
    assert kutle_senaryosu('togg_t10x_v2_2025', togg_kutle_secimi='alt').kutle_kg == 2126
    assert kutle_senaryosu('togg_t10x_v2_2025', togg_kutle_secimi='ust').kutle_kg == 2162
    assert kutle_senaryosu('tesla_modely_rwd_2026').kutle_kg == 1906


def test_yuk_ayni_kutar_eklenir():
    assert kutle_senaryosu('togg_t10x_v2_2025', ek_yuk_kg=75).kutle_kg == 2219
    assert kutle_senaryosu('tesla_modely_rwd_2026', ek_yuk_kg=75).kutle_kg == 1981


def test_kutle_disindaki_fizik_l1_ayni():
    s=kutle_senaryosu('tesla_modely_rwd_2026').arac
    for k in ('yuvarlanma_katsayisi','cd_a_m2','tahrik_verimi','rejen_verimi','yardimci_guc_w'):
        assert getattr(s,k)==getattr(REFERANS_ARAC,k)


def test_gercek_arac_socte_yasak():
    for k in ('togg_t10x_v2_2025','tesla_modely_rwd_2026'):
        s=kutle_senaryosu(k)
        assert s.soc_icin_hazir is False
        with pytest.raises(ValueError, match='SoC'):
            soc_araci_al(s)
    assert soc_araci_al(kutle_senaryosu('referans')).kullanilabilir_kapasite_kwh == 50.0


@pytest.mark.parametrize('yuk',[float('nan'), -5, float('inf')])
def test_kutle_yuku_gecersiz(yuk):
    with pytest.raises(ValueError): kutle_senaryosu('referans',ek_yuk_kg=yuk)


def test_kutle_secimi_gecersiz():
    with pytest.raises(ValueError): kutle_senaryosu('referans',togg_kutle_secimi='rastgele')


def test_graf_kopyalaniyor_ve_enerji_yeniden_hesaplaniyor():
    g=_graf()
    referans=g[0][1]['batarya_j']
    yeni=tekrar_enerji_grafi(g,kutle_senaryosu('togg_t10x_v2_2025').arac)
    assert yeni is not g and yeni[0][1] is not g[0][1]
    assert g[0][1]['batarya_j']==referans
    assert yeni[0][1]['batarya_j'] > referans  # yukarı giden kenar


def test_karsilastirma_ayni_od_ve_yeni_eko():
    g=_graf()
    rap=karsilastir(g,0,3)
    assert len(rap['sonuclar'])==3
    assert rap['fizik_deneyi'].startswith('YALNIZCA_KUTLE')
    for r in rap['sonuclar']:
        assert math.isfinite(r['yeniden_optimize_eko_wh'])
        assert r['ref_eko_yolda_wh']>=r['yeniden_optimize_eko_wh']-1e-8
        assert r['yeniden_optimize_eko_km']>0
    assert g.graph['arac']==REFERANS_ARAC.ad  # orijinal bozulmadı


def test_yanlis_kaynak_hedef():
    with pytest.raises(ValueError): karsilastir(_graf(),0,0)
    with pytest.raises(ValueError): karsilastir(_graf(),0,888)


def test_katalog_notu_yer_tutucu():
    p=kutle_senaryosu('togg_t10x_v2_2025').rapor()
    assert '50 kWh' in p['notlar'] and not p['soc_icin_hazir']
    assert p['ortak_fizik_varsayimlari']['cda_m2']==REFERANS_ARAC.cd_a_m2
