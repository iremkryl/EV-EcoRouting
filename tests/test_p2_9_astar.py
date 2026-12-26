from __future__ import annotations
import math
import random
import sys
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evroute.p2_9_zaman_astar import soc_en_hizli_astar,zaman_hazirligi
from evroute.p2_9_karsilastirma import uc_hedef_stres_karsilastir
from evroute.p2_8_zaman_soc import soc_en_hizli_rota
from evroute.soc_simulasyon import yol_soc_kontrolu


def g():
    G=nx.DiGraph()
    for n in range(4):G.add_node(n,yukseklik_m=0,x=n,y=n)
    for u,v,e,t in ((0,1,650,10),(1,3,100,10),(0,2,200,25),(2,3,200,25)):
        G.add_edge(u,v,batarya_j=e*3600.,sure_s=t,uzunluk_m=100.)
    return G


def solve(G=None,soc=25,**kw):
    return soc_en_hizli_astar(G if G is not None else g(),0,3,
        kapasite_kwh=50.,baslangic_soc_yuzde=soc,rezerv_soc_yuzde=20.,**kw)


def test_kisitsiz_en_hizli_uygunsa_optimum_direkt():
    r=solve(soc=25)
    assert r['durum']=='UYGUN' and r['optimal_kanitli']
    assert r['yol']==(0,1,3) and r['kanit']=='KISITSIZ_EN_HIZLI_S0C_UYGUN'
    assert r['sure_dk']==pytest.approx(20/60)


def test_kisitsiz_en_hizli_uygun_degilken_astar():
    r=solve(soc=21.2)
    assert r['durum']=='UYGUN' and r['yol']==(0,2,3)
    assert r['sure_dk']==pytest.approx(50/60.)
    assert r['kanit'] in ('A_STAR_HEDEF_ILK','A_STAR_ALT_SINIR')


def test_uygun_referans_ile_budama():
    r=solve(soc=21.2,uygun_referans_yol=(0,2,3))
    assert r['durum']=='UYGUN' and r['yol']==(0,2,3)
    assert r['kanit'] in ('REFERANS_ALT_SINIRA_ESIT','A_STAR_ALT_SINIR','BUTUN_ALT_SINIRLAR_TUKENDI')


def test_referans_uygun_olmali():
    with pytest.raises(ValueError,match='uygun değil'):
        solve(soc=21.2,uygun_referans_yol=(0,1,3))


def test_referans_uclari():
    with pytest.raises(ValueError,match='uçları'):
        solve(soc=21.2,uygun_referans_yol=(1,3))


def test_limit_durumu_aday_optimalligi_sahiplenmez():
    # Bilinen uygun rota 50 s; başka uygun rota 40 s ve arama sürmek zorunda.
    G=g();G.add_node(4,yukseklik_m=0)
    G.add_edge(0,4,batarya_j=100*3600.,sure_s=10)
    G.add_edge(4,3,batarya_j=100*3600.,sure_s=30)
    r=solve(G,soc=21.2,uygun_referans_yol=(0,2,3),max_labels=2)
    assert r['durum']=='LIMIT_ASILDI' and not r['optimal_kanitli']
    assert r['aday_yol']==(0,2,3) and r['aday_sure_dk']==pytest.approx(50/60)
    r=solve(G,soc=21.2,max_labels=2)
    assert r['durum']=='LIMIT_ASILDI' and r['aday_yol'] is None


def test_rezerv_nedeniyle_rota_yok():
    r=solve(soc=20)
    assert r['durum']=='ROTA_YOK' and r['optimal_kanitli'] and r['yol'] is None


def test_yonlu_erisim_yok():
    G=g();G.remove_edge(1,3);G.remove_edge(2,3)
    r=solve(G)
    assert r['durum']=='ROTA_YOK' and r['kanit']=='YONLU_ERISILEMEZ'


def test_negatif_batarya_doyumu():
    G=nx.DiGraph();G.add_nodes_from([0,1,2])
    G.add_edge(0,1,batarya_j=-900*3600.,sure_s=2)
    G.add_edge(1,2,batarya_j=650*3600.,sure_s=2)
    G.add_edge(0,2,batarya_j=200*3600.,sure_s=6)
    r=soc_en_hizli_astar(G,0,2,kapasite_kwh=50,baslangic_soc_yuzde=100,rezerv_soc_yuzde=99)
    assert r['durum']=='UYGUN' and r['yol']==(0,2)


def test_tek_dugum():
    r=soc_en_hizli_astar(g(),0,0,kapasite_kwh=50,baslangic_soc_yuzde=21,rezerv_soc_yuzde=20)
    assert r['durum']=='UYGUN' and r['yol']==(0,) and r['sure_dk']==0


def test_graf_degismiyor():
    G=g();before=repr(list(G.edges(data=True)))
    solve(G,soc=21.2)
    assert before==repr(list(G.edges(data=True)))


def test_alt_sinir_dogru():
    H=zaman_hazirligi(g(),3)
    assert H[0]==pytest.approx(20)
    assert H[2]==pytest.approx(25)


def test_p2_8_ile_esdeger_40_tohum():
    for seed in range(40):
        rng=random.Random(seed)
        G=nx.DiGraph()
        for n in range(7):G.add_node(n)
        for a in range(6):
            for b in range(a+1,7):
                if b==a+1 or rng.random()<.45:
                    G.add_edge(a,b,batarya_j=rng.randint(-180,750)*3600.,sure_s=rng.randint(1,55))
        old=soc_en_hizli_rota(G,0,6,kapasite_kwh=5,
            baslangic_soc_yuzde=50,rezerv_soc_yuzde=20)
        new=soc_en_hizli_astar(G,0,6,kapasite_kwh=5,
            baslangic_soc_yuzde=50,rezerv_soc_yuzde=20)
        assert old['durum']==new['durum'],seed
        if new['durum']=='UYGUN':
            assert new['sure_dk']==pytest.approx(old['sure_dk']),seed
            ctrl=yol_soc_kontrolu(G,new['yol'],kullanilabilir_kapasite_kwh=5,
                baslangic_soc_yuzde=50,rezerv_soc_yuzde=20)
            assert ctrl.durum=='UYGUN'


def test_uc_stres_ve_ek_enerji_karsilastirma():
    r=uc_hedef_stres_karsilastir(g(),0,3,kapasite_kwh=50,
       baslangic_soc=25,rezerv_soc=20,kutle_kg=1800)
    assert len(r['sonuclar'])==3
    assert r['sonuclar'][0]['hizli_durum']=='UYGUN'
    assert r['sonuclar'][0]['kazanilan_dakika']>0
    assert r['sonuclar'][0]['ek_batarya_kaybi_wh']>=0
    assert r['sonuclar'][0]['dakika_basina_ek_wh']>=0
    assert r['hizli_yollar'][0]==(0,1,3)


def test_ilgili_arayuz_metinleri():
    import ast
    tree = ast.parse((ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf8'))
    call = next(n for n in ast.walk(tree) if isinstance(n, ast.Call)
                and ast.unparse(n.func) == 'uc_hedef_stres_karsilastir')
    assert {'kapasite_kwh', 'baslangic_soc', 'rezerv_soc', 'enerji_nominal', 'sapmalar'} <= {k.arg for k in call.keywords}
    tables = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'st.dataframe']
    for field in ('hizli_kanit', 'ek_batarya_kaybi_wh', 'hizli_optimal_kanitli'):
        assert any(isinstance(n, ast.Call) and ast.unparse(n.func) == 'r28.get'
                   and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == field
                   for table in tables for n in ast.walk(table)), field
