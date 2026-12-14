from __future__ import annotations
import math
import networkx as nx
import pytest
from evroute.e1_ana import dengeli_od_ornekle, main_ozet, onceden_kayitli_oracle_indeksleri


def sokak_grafi(n=9):
    g=nx.DiGraph()
    for i in range(n):
        for j in range(n):
            x=i*1200
            y=j*1200
            g.add_node((i,j),x=x,y=y,yukseklik_m=i*15+j*9+(i*j)%7)
    return g


def test_orneklem_300_ciftli_deterministik():
    g=sokak_grafi()
    od,info=dengeli_od_ornekle(g,set(g),300,42,800)
    od2,info2=dengeli_od_ornekle(g,set(g),300,42,800)
    assert od==od2 and info==info2
    assert len(od)==300
    assert len({(r['kaynak'],r['hedef']) for r in od})==300
    for a,b in zip(od[::2],od[1::2]):
        assert a['cift_grubu']==b['cift_grubu']
        assert (a['kaynak'],a['hedef'])==(b['hedef'],b['kaynak'])
        assert math.isclose(a['baslangic_hedef_kot_farki_m'],-b['baslangic_hedef_kot_farki_m'])
    assert sum(info['kat_dagilimi_cift'].values())==150


def test_orneklem_sartlari():
    g=sokak_grafi(3)
    with pytest.raises(ValueError):dengeli_od_ornekle(g,set(g),5,42)
    with pytest.raises(ValueError):dengeli_od_ornekle(g,set(g),2,42,min_m=-1)
    with pytest.raises(ValueError):dengeli_od_ornekle(g,set(g),100,42,min_m=800)


def test_oracle_indexleri():
    assert onceden_kayitli_oracle_indeksleri(12,4)=={0,4,7,11}
    assert onceden_kayitli_oracle_indeksleri(4,8)==set(range(4))
    assert onceden_kayitli_oracle_indeksleri(10,0)==set()
    with pytest.raises(ValueError):onceden_kayitli_oracle_indeksleri(-1,3)


def sahte_sonuclar():
    rows=[]
    for sigma in [0,30,45]:
        for c in range(4):
            for y in ('ileri','donus'):
                rows.append({
                    'sigma_m':sigma,'cift_grubu':c,
                    'orneklem_kati':f'kat{c%2}',
                    'kaynak':c*2+(y=='donus'),
                    'hedef':c*2+(y=='ileri'),
                    'tasarruf_wh':float(c*10+sigma/10+(y=='ileri')*5),
                    'duz_dunya_tasarruf_wh':float(c*3),
                    'eko_ek_sure_dk':float(c/10),
                    'hizli_eko_ayni':int(c==0),
                    'negatif_net_enerji':int(c==3),
                    'tasarruf_yuzde_kosullu':'' if c==3 else 0.12,
                    'eko_yol_ozet_hash':str(c) if c != 2 else str(sigma)
                })
    return rows


def test_istatistik_deterministik_ve_sigma_esleme():
    r=sahte_sonuclar()
    a=main_ozet(r,30,200,77)
    b=main_ozet(r,30,200,77)
    assert a==b
    assert a['n_od']==8
    assert a['n_bagimsiz_cift']==4
    assert a['varyantlar_arasi_eko_yolu_degisen_od_sayi']==2
    assert a['sigma_ozetleri']['30']['negatif_net_enerji_od_sayi']==2
    ci=a['ana_sigma_medyan_tasarruf_bootstrap_yuzde95_wh']
    assert ci[0]<=a['sigma_ozetleri']['30']['tasarruf_medyan_wh']<=ci[1]


def test_eksik_sigma_bul():
    r=sahte_sonuclar()
    r=[x for x in r if not (x['sigma_m']==45 and x['cift_grubu']==0 and x['kaynak']==1)]
    with pytest.raises(ValueError):main_ozet(r,30)


def test_cift_kaybi_bul():
    r=sahte_sonuclar()
    r=[x for x in r if not (x['sigma_m']==30 and x['cift_grubu']==0 and x['kaynak']==1)]
    with pytest.raises(ValueError):main_ozet(r,30)
