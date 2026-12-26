from __future__ import annotations
import csv
import hashlib
import importlib.util
import io
import json
import math
import random
import sys
import zipfile
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.p2_8_zaman_soc import soc_en_hizli_rota
from evroute.p2_8_karsilastirma import iki_hedef_stres_karsilastir,sarj_alternatiflerini_streste_sec
from evroute.soc_simulasyon import yol_soc_kontrolu


def graph():
    g=nx.DiGraph()
    for n in range(4):g.add_node(n,yukseklik_m=0.,x=n*5.,y=n*5.)
    for u,v,e,t in ((0,1,650,10),(1,3,100,10),
                     (0,2,200,25),(2,3,200,25)):
        g.add_edge(u,v,batarya_j=e*3600.,sure_s=t,uzunluk_m=100.)
    return g


def call(G=None,soc=25,**kw):
    return soc_en_hizli_rota(G if G is not None else graph(),0,3,
        kapasite_kwh=50.,baslangic_soc_yuzde=soc,rezerv_soc_yuzde=20.,**kw)


def test_rezerv_degisince_en_hizli_yol_degismeli():
    fast=call(soc=25)
    assert fast['durum']=='UYGUN' and fast['yol']==(0,1,3)
    assert fast['sure_dk']==pytest.approx(20/60)
    tight=call(soc=21.2)
    assert tight['durum']=='UYGUN' and tight['yol']==(0,2,3)
    assert tight['varis_soc_yuzde']>=20


def test_rezerv_altinda_yol_yok():
    out=call(soc=20)
    assert out['durum']=='ROTA_YOK' and out['yol'] is None


def test_negatif_kenar_batarya_doyumu():
    g=nx.DiGraph()
    g.add_nodes_from([0,1,2])
    g.add_edge(0,1,batarya_j=-900*3600.,sure_s=2)
    g.add_edge(1,2,batarya_j=650*3600.,sure_s=2)
    x=soc_en_hizli_rota(g,0,2,kapasite_kwh=50.,baslangic_soc_yuzde=100.,rezerv_soc_yuzde=99.)
    assert x['durum']=='ROTA_YOK' # İlk kenar şarj kredisi oluşturamaz.
    g.add_edge(0,2,batarya_j=200*3600.,sure_s=6)
    x=soc_en_hizli_rota(g,0,2,kapasite_kwh=50.,baslangic_soc_yuzde=100.,rezerv_soc_yuzde=99.)
    assert x['durum']=='UYGUN' and x['yol']==(0,2)


def test_daha_yavas_ama_fazla_enerji_tasinan_etiket_gerekli():
    g=nx.DiGraph();g.add_nodes_from(range(5))
    # 0->1 hızlı ama yüksek tüketimli; 0->2->1 daha yavaş ve enerji taşır.
    for u,v,w,t in ((0,1,510,5),(0,2,100,5),(2,1,100,5),(1,4,300,5)):
        g.add_edge(u,v,batarya_j=w*3600,sure_s=t)
    r=soc_en_hizli_rota(g,0,4,kapasite_kwh=50,
        baslangic_soc_yuzde=21.2,rezerv_soc_yuzde=20)
    assert r['durum']=='UYGUN' and r['yol']==(0,2,1,4)


def test_durum_butceleri_sessiz_yanlis_yok_sonucu_vermez():
    g=graph()
    r=call(g,max_labels=2)
    assert r['durum']=='LIMIT_ASILDI'
    r=call(g,max_expansions=1)
    assert r['durum']=='LIMIT_ASILDI'


def test_graf_degismiyor():
    g=graph();before=[(u,v,dict(d)) for u,v,d in g.edges(data=True)]
    call(g)
    assert before==[(u,v,dict(d)) for u,v,d in g.edges(data=True)]


@pytest.mark.parametrize('bad',[-1,0,float('nan'),float('inf')])
def test_gecersiz_kapasite(bad):
    with pytest.raises(ValueError):
        soc_en_hizli_rota(graph(),0,3,kapasite_kwh=bad)


def test_sifir_sure_reddedilir():
    g=graph();g[0][1]['sure_s']=0
    with pytest.raises(ValueError,match='pozitif'):
        call(g)


def test_hedef_kaynak_ayni():
    r=soc_en_hizli_rota(graph(),0,0,kapasite_kwh=50,baslangic_soc_yuzde=25,rezerv_soc_yuzde=20)
    assert r['durum']=='UYGUN' and r['yol']==(0,) and r['sure_dk']==0.


def test_bruteforce_dag_karsilastirma_30_tohum():
    for seed in range(30):
        rng=random.Random(seed)
        g=nx.DiGraph()
        g.add_nodes_from(range(6))
        for u in range(5):
            for v in range(u+1,6):
                if v==u+1 or rng.random()<.45:
                    g.add_edge(u,v,batarya_j=rng.randint(-120,850)*3600.,
                               sure_s=rng.randint(1,80))
        r=soc_en_hizli_rota(g,0,5,kapasite_kwh=5,
            baslangic_soc_yuzde=50,rezerv_soc_yuzde=20)
        candidates=[]
        for path in nx.all_simple_paths(g,0,5):
            check=yol_soc_kontrolu(g,path,kullanilabilir_kapasite_kwh=5,
                baslangic_soc_yuzde=50,rezerv_soc_yuzde=20)
            if check.durum=='UYGUN':
                candidates.append(sum(g[u][v]['sure_s'] for u,v in zip(path[:-1],path[1:]))/60)
        if not candidates:
            assert r['durum']=='ROTA_YOK',seed
        else:
            assert r['durum']=='UYGUN',seed
            assert r['sure_dk']==pytest.approx(min(candidates)),seed


def test_enerji_optimum_ile_zaman_optimum_karsilastirma():
    g=graph()
    r=iki_hedef_stres_karsilastir(g,0,3,kapasite_kwh=50.,baslangic_soc=25.,rezerv_soc=20.,
                                 kutle_kg=1800.)
    assert len(r['sonuclar'])==3
    assert r['sonuclar'][0]['hizli_durum']=='UYGUN'
    assert r['sonuclar'][0]['hizli_dk']<r['sonuclar'][0]['enerji_dk']
    assert r['sonuclar'][0]['kazanilan_dakika']>0
    assert r['hizli_yollar'][0.]==(0,1,3)


def test_limiti_ozet_uygun_diymiyor():
    r=iki_hedef_stres_karsilastir(graph(),0,3,kapasite_kwh=50.,baslangic_soc=25.,rezerv_soc=20.,
                                 kutle_kg=1800,max_labels=2)
    assert r['sonuclar'][0]['hizli_durum']=='LIMIT_ASILDI'
    assert r['sonuclar'][0]['kazanilan_dakika'] is None


def test_sarj_alternatifleri_streste_tekrar_siralanir():
    g=nx.DiGraph();g.add_nodes_from(range(4))
    for u,v,e,t in ((0,1,450,20),(1,3,220,20),(0,2,250,30),(2,3,280,30)):
        g.add_edge(u,v,batarya_j=e*3600,sure_s=t)
    alternatives=({'istasyon':'A','rota1':(0,1),'rota2':(1,3),
                   'sarj_hedef_soc':24.,'sarj_gucu_kw':60.},
                  {'istasyon':'B','rota1':(0,2),'rota2':(2,3),
                   'sarj_hedef_soc':24.,'sarj_gucu_kw':60.})
    r=sarj_alternatiflerini_streste_sec(g,alternatives,kapasite_kwh=50.,
        baslangic_soc=22.,rezerv_soc=20.)
    assert len(r)==3 and r[0]['uygun_aday_sayisi']==2
    assert r[0]['secim_istasyon'] in ('A','B')
    assert r[2]['uygun_aday_sayisi']<=2


def test_sarj_listesi_bossa_guvenli():
    r=sarj_alternatiflerini_streste_sec(graph(),(),kapasite_kwh=50.,
        baslangic_soc=25.,rezerv_soc=20.)
    assert all(x['secim_istasyon'] is None and x['uygun_aday_sayisi']==0 for x in r)


def test_arayuz_entegrasyon_metinleri():
    import ast
    tree = ast.parse((ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf8'))
    button = next(n for n in ast.walk(tree) if isinstance(n, ast.Call)
                  and ast.unparse(n.func) == 'st.button'
                  and any(k.arg == 'key' and isinstance(k.value, ast.Constant)
                          and k.value.value == 'p28_hesapla' for k in n.keywords))
    assert button.args
    branch = next(n for n in ast.walk(tree) if isinstance(n, ast.If)
                  and ast.unparse(n.test) == 'tek_hesap or p28_ayrinti')
    calls = {ast.unparse(n.func) for n in ast.walk(branch) if isinstance(n, ast.Call)}
    assert {'uc_hedef_stres_karsilastir', 'sarj_alternatiflerini_streste_sec'} <= calls
    assert any(isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store)
               and ast.unparse(n.value) == 'st.session_state'
               and isinstance(n.slice, ast.Constant) and n.slice.value == 'p28_rapor'
               for n in ast.walk(branch))
