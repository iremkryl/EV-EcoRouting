"""P1.3 sonrası v0.4: yalnızca doğrulanmış dengeli rota görünür."""
import ast
from pathlib import Path

import folium
import networkx as nx
import pytest

from evroute.pilot_dengeli import dengeli_rota_hesapla
from evroute.pilot_gorseller import (rota_sirasi, karsilastirma_satirlari,
                                    profil_satirlari, harita_ciz,
                                    odak_rota_kodu, secili_rota_ozeti)
from evroute.pilot_servis import rota_hesapla, ADLAR
from test_p1_gercek import ornek_graf

ROOT = Path(__file__).resolve().parents[1]


def deneme_grafi():
    G = ornek_graf()
    for n, d in G.nodes(data=True):
        d.update(enlem=41.0 + d['y']*.001, boylam=29.0+d['x']*.001,
                 yukseklik_m=0.0)
    for _, _, d in G.edges(data=True):
        d.update(dh_m=0., hiz_kmh=30.,)
    return G


def test_dengeli_gercek_pareto_rotasindan_uretildi():
    G=deneme_grafi()
    d=dengeli_rota_hesapla(G,'s','t',en_fazla_etiket=1000,zaman_siniri_s=5)
    assert d['durum']=='DOGRULANDI'
    assert d['pareto_adet']==3
    assert d['rota']['sure_s']==pytest.approx(7)
    assert d['rota']['enerji_wh']==pytest.approx(5/3600)
    assert len(d['noktalar'])==3
    assert sum(x['Tür']=='Dengeli rota' for x in d['noktalar'])==1
    assert len(d['rota']['yol'])==3
    assert len(d['rota']['mesafe_km'])==3


def test_sinirda_kismi_pareto_eklenmez():
    d=dengeli_rota_hesapla(deneme_grafi(),'s','t',en_fazla_etiket=1,zaman_siniri_s=5)
    assert d['durum']=='ETIKET_SINIRI'
    assert d['pareto_adet'] is None
    assert 'rota' not in d


def test_eskiden_uc_yeni_dort_ve_tablo_harita():
    G=deneme_grafi()
    eski=rota_hesapla(G,'s','t')
    assert rota_sirasi(eski)==('hizli','kisa','eko')
    assert len(karsilastirma_satirlari(eski))==3
    d=dengeli_rota_hesapla(G,'s','t')
    yeni={**eski, 'rotalar':{**eski['rotalar'], 'denge':d['rota']}}
    assert rota_sirasi(yeni)==('hizli','kisa','eko','denge')
    assert len(karsilastirma_satirlari(yeni))==4
    assert len(profil_satirlari(yeni,'enerji'))==sum(len(x['mesafe_km']) for x in yeni['rotalar'].values())
    assert odak_rota_kodu('Tüm rotalar')=='eko'
    assert odak_rota_kodu('Dengeli')=='denge'
    assert secili_rota_ozeti(yeni,'denge')['enerji_wh']==pytest.approx(5/3600)
    m=harita_ciz(G,yeni,'s','t',ADLAR['denge'])
    grup=[x for x in m._children.values() if isinstance(x,folium.FeatureGroup)]
    assert len(grup)==4
    assert grup[-1].layer_name==ADLAR['denge']
    assert 'Dengeli' in m.get_root().render()


def test_arayuz_dort_rotayi_istege_bagli_ve_guvenli_gosterir():
    metin=(ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf-8')
    ast.parse(metin)
    for soz in ('Dengeli rotayı hesapla (deneysel)',
                "pareto_bilgi['durum'] == 'DOGRULANDI'",
                'Eksik Pareto sonucu gösterilmiyor',
                '⚖️ Zaman–enerji dengesi',
                'Bataryanın doluluk sınırı'):
        assert soz in metin


def test_zaman_sinirinda_donus_rotasiz(monkeypatch):
    from evroute import pilot_dengeli
    monkeypatch.setattr(pilot_dengeli, 'analize_et', lambda *a, **kw: (
        {'durum':'ZAMAN_SINIRI','hata':'zaman asimi', 'pareto_saniye':30.0}, []))
    d=pilot_dengeli.dengeli_rota_hesapla(deneme_grafi(), 's', 't')
    assert d['durum']=='ZAMAN_SINIRI'
    assert 'rota' not in d


def test_tek_pareto_yolunda_ayri_yol_uydurulmaz():
    G=nx.DiGraph()
    for i in ('s','t'):
        G.add_node(i,x=0.,y=0.,enlem=41.,boylam=29.,yukseklik_m=0.)
    G.add_edge('s','t',sure_s=10.,batarya_j=3600.,uzunluk_m=100.,
               dh_m=0.,hiz_kmh=36.,oklid_m=100.)
    d=dengeli_rota_hesapla(G,'s','t')
    assert d['durum']=='DOGRULANDI'
    assert d['pareto_adet']==1 and d['tek_secenek']
    assert d['rota']['yol']==('s','t')
