from pathlib import Path
import ast
import sys
import networkx as nx

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.pilot_kapsam_denetimi import (ILCELER,veri_durumu,graf_ozeti,
                                           topoloji_ayni)


def min_graf():
    G=nx.DiGraph()
    G.add_node(1,yukseklik_m=10)
    G.add_node(2,yukseklik_m=20)
    G.add_edge(1,2,uzunluk_m=100,dh_m=10,batarya_j=-5,sure_s=10,hiz_kmh=36)
    G.add_edge(2,1,uzunluk_m=100,dh_m=-10,batarya_j=80,sure_s=10,hiz_kmh=36)
    return G


def test_kapsam_dort_ilce():
    assert ILCELER==('uskudar','kadikoy','besiktas','kartal')


def test_eksik_veri_uydurulmuyor(tmp_path):
    d=veri_durumu(tmp_path,'besiktas')
    assert d['dosya_hazir'] is False
    assert len(d['eksik'])==4
    assert 'besiktas_yuksek.pkl' in d['veri_hazirlama']


def test_graf_raporu():
    o=graf_ozeti(min_graf())
    assert (o['dugum'],o['kenar'],o['en_buyuk_scc_dugum'])==(2,2,2)
    assert o['negatif_enerji_kenari']==1
    assert o['eksik_veya_gecersiz_kenar']==0


def test_enerji_gecersiz_kosullari():
    G=min_graf();G[1][2]['sure_s']=-1
    assert graf_ozeti(G)['eksik_veya_gecersiz_kenar']==1


def test_topoloji_yonu_onemli():
    G=min_graf();H=min_graf()
    assert topoloji_ayni(G,H)
    H.remove_edge(2,1)
    assert not topoloji_ayni(G,H)


def test_arayuz_dort_ilce():
    code=(ROOT/'scripts'/'pilot_uygulama.py').read_text('utf-8')
    ast.parse(code)
    assert "('uskudar','kadikoy','besiktas','kartal')" in code
    assert "'besiktas':'Beşiktaş'" in code
    assert 'Gelişmiş araştırma ekranını aç' in code


def test_eksik_ilce_bilinmiyor(tmp_path):
    import pytest
    with pytest.raises(ValueError):veri_durumu(tmp_path,'istanbul')


def test_varolan_graflar_yeniden_olusturulmaz(tmp_path):
    import importlib.util
    (tmp_path/'data'/'processed').mkdir(parents=True)
    for sigma in (0,30,45):
        (tmp_path/'data'/'processed'/f'uskudar_enerji_dem{sigma}.pkl').write_bytes(b'dokunma')
    spec=importlib.util.spec_from_file_location('audit',(ROOT/'scripts'/'pilot_dort_ilce_dogrulama.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    assert mod.eksik_grafi_olustur(tmp_path,'uskudar')=='ZATEN_HAZIR'
    assert (tmp_path/'data'/'processed'/'uskudar_enerji_dem0.pkl').read_bytes()==b'dokunma'


def test_kismen_mevcut_graph_uzerine_yazilmaz(tmp_path):
    import importlib.util
    (tmp_path/'data'/'processed').mkdir(parents=True)
    (tmp_path/'data'/'processed'/'kartal_enerji_dem30.pkl').write_bytes(b'dokunma')
    spec=importlib.util.spec_from_file_location('audit2',(ROOT/'scripts'/'pilot_dort_ilce_dogrulama.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    assert mod.eksik_grafi_olustur(tmp_path,'kartal')=='KISMI_VERI_VAR_ELLE_KONTROL_GEREKLI'
