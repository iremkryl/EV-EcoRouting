import csv
import hashlib
import json
import math
from pathlib import Path

import networkx as nx
import pytest

from evroute.enerji_grafi import enerji_ozniteliklerini_ekle
from evroute.enerji_modeli import REFERANS_ARAC
from evroute.p2_2_ortak_senaryolar import (
    ortak_senaryolar,ortak_fizik_dene,ortak_ozet,dem_minimax_karsilastir)
from evroute.pilot_yon_secimi import ters_ornek_indeksi


def graf(mod=0):
    G=nx.DiGraph()
    for n,x,y,z in ((0,0,0,15),(1,140,0,19),(2,130,60,8),(3,300,0,12)):
        G.add_node(n,x=x,y=y,yukseklik_m=float(z)+(mod if n==2 else 0))
    for u,v,L in ((0,1,150),(1,3,170),(0,2,145),(2,3,180),
                  (1,2,100),(3,1,170),(1,0,150),(3,2,180),
                  (2,0,145),(2,1,100)):
        G.add_edge(u,v,uzunluk_m=float(L),dh_m=G.nodes[v]['yukseklik_m']-G.nodes[u]['yukseklik_m'],
                   oklid_m=math.hypot(G.nodes[v]['x']-G.nodes[u]['x'],G.nodes[v]['y']-G.nodes[u]['y']),
                   highway='residential',maxspeed=None)
    return enerji_ozniteliklerini_ekle(G)


def test_senaryo_tasarimi_11_ve_tekillik():
    ss=ortak_senaryolar()
    assert len(ss)==11
    assert len({s.kod for s in ss})==11
    assert len([s for s in ss if s.kod.startswith('faktor_')])==8
    assert ss[0].arac(REFERANS_ARAC) is REFERANS_ARAC
    assert all(s.arac(REFERANS_ARAC).kullanilabilir_kapasite_kwh==50 for s in ss)
    assert sum(len(s.degisiklikler)==5 for s in ss)==2


def test_otonom_ortak_tarama_ayni_od_kontrol():
    G=graf()
    before=dict(G[0][1])
    rows=ortak_fizik_dene(G,[('ileri',0,3),('geri',3,0)],profiller=('referans','tesla'),ilce='test',sigma=30)
    assert len(rows)==44
    assert G[0][1]==before
    assert all(r['ilce']=='test' and r['sigma_m']==30 for r in rows)
    assert all(r['yeniden_opt_kazanc_wh']>=-1e-8 for r in rows)
    for p in ('referans','tesla'):
        base=[r for r in rows if r['kutle_profili']==p and r['senaryo']=='l1_baz']
        assert len(base)==2
        assert all(r['rota_degisti'] is False and abs(r['yeniden_opt_kazanc_wh'])<1e-9 for r in base)
    oz=ortak_ozet(rows)
    assert len(oz)==22
    assert all(r['n_od']==2 for r in oz)


def test_tam_uc_profil_33_kayit():
    rows=ortak_fizik_dene(graf(),[('x',0,3)],profiller=('referans','togg','tesla'))
    assert len(rows)==33
    m={r['kutle_profili']:r['kutle_kg'] for r in rows if r['senaryo']=='l1_baz'}
    assert m=={'referans':1800,'togg':2144,'tesla':1906}


def test_dem_minimax_sifir_pismanlik_aynı_iki_dem():
    g=graf()
    robust=dem_minimax_karsilastir({0:g,30:g.copy()},[('x',0,3)],profiller=('referans',))
    assert len(robust)==1
    x=robust[0]
    assert x['en_iyi_en_kotu_pismanlik_wh']==pytest.approx(0,abs=1e-8)
    assert x['dem_optimumleri_ayri_yol']==1


def test_dem_farkli_ve_iki_kutle():
    rs=dem_minimax_karsilastir({0:graf(),30:graf(5)},[('x',0,3),('y',3,0)],profiller=('referans','tesla'))
    assert len(rs)==4
    assert all(r['n_dem']==2 for r in rs)
    assert all(r['en_iyi_en_kotu_pismanlik_wh'] >= -1e-7 for r in rs)


def test_topoloji_degisse_hata():
    a,b=graf(),graf(3)
    b.remove_edge(0,1)
    with pytest.raises(ValueError,match='topoloji'):
        dem_minimax_karsilastir({0:a,30:b},[('x',0,3)])


@pytest.mark.parametrize('od,profiles',[
    ([],('referans',)),([('x',0,0)],('referans',)),
    ([('x',0,3),('y',0,3)],('referans',)),
    ([('x',0,3)],('bilinmiyor',)),
    ([('x',0,3)],('referans','referans')),
])
def test_gecersiz_islem(od,profiles):
    with pytest.raises(ValueError):
        ortak_fizik_dene(graf(),od,profiller=profiles)


def test_hazir_yon_secimi():
    examples=[('Batı → Doğu',1,2),('Doğu → Batı',2,1),('Güney → Kuzey',3,4),('Kuzey → Güney',4,3)]
    assert ters_ornek_indeksi(examples,0)==1
    assert ters_ornek_indeksi(examples,1)==0
    assert ters_ornek_indeksi(examples,2)==3
    assert ters_ornek_indeksi(examples,3)==2
    assert ters_ornek_indeksi(examples,-1) is None
    assert ters_ornek_indeksi([examples[0]],0) is None


def test_streamlit_callback_menu_senkronize():
    text=(Path(__file__).resolve().parents[1]/'scripts'/'pilot_uygulama.py').read_text(encoding='utf8')
    assert "st.session_state['pilot_ornek_senaryo'] = ters_indeks" in text
    assert "st.session_state['pilot_ters_yon'] = False" in text
    assert "on_click=yon_degistir" in text


def test_faktoriyel_etkilesim_dogru_polinom():
    from evroute.p2_2_ortak_senaryolar import faktoriyel_etkilesimler
    rows=[]
    # y = 10 + 2a + 3b + 7c + 5ab + 4abc
    for a in (0,1):
        for b in (0,1):
            for c in (0,1):
                rows.append(dict(ilce='x',sigma_m=30,kutle_profili='referans',
                                 od_etiketi='test',kaynak='0',hedef='1',
                                 senaryo=f'faktor_{a}{b}{c}',
                                 sabit_yol_yeni_wh=10+2*a+3*b+7*c+5*a*b+4*a*b*c))
    metrics={r['etkilesim']:r['sabit_yolda_farklarin_farki_wh'] for r in faktoriyel_etkilesimler(rows)}
    assert metrics['Crr_x_tahrik']==pytest.approx(7) # 5 + 4*0.5
    assert metrics['Crr_x_rejen']==pytest.approx(2)
    assert metrics['tahrik_x_rejen']==pytest.approx(2)
    assert metrics['Crr_x_tahrik_x_rejen']==pytest.approx(4)
