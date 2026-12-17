"""P2.1.2: doygunluk etkisini karşı olgusal sınamak için regresyon testleri."""
import networkx as nx
import pytest

from evroute.p2_1_doyum_karsilastirma import soc_yollari_capraz_karsilastir


def _graf(doyumlu=True):
    G=nx.DiGraph()
    # 125 m inişte 600 Wh kazanım, L1 potansiyeli ~613 Wh.
    for v,h in [('s',0.0),('a',-125.0),('b',0.0),('t',0.0)]:
        G.add_node(v,yukseklik_m=h)
    wh=lambda v:v*3600.0
    G.add_edge('s','a',batarya_j=wh(-600 if doyumlu else 150))
    G.add_edge('a','t',batarya_j=wh(700 if doyumlu else 50))
    G.add_edge('s','b',batarya_j=wh(200))
    G.add_edge('b','t',batarya_j=wh(100))
    # For non-saturation version a is -125 m; a->t must have >=613 Wh to
    # satisfy reduced-cost precondition. Hence only the saturated case is
    # used with this topology for optimality.
    return G


def test_low_enerjili_yol_dolu_bataryada_doyuma_takilir():
    result=soc_yollari_capraz_karsilastir(_graf(), 's','t', dusuk_soc=25, yuksek_soc=100)
    assert result['durum']=='TAMAMLANDI'
    assert result['yol_degisti']
    assert result['yorum']=='DOYUM_ETKISIYLE_ACIKLANABILIR'
    low=result['capraz']['dusuk_soc_opt']
    high=result['capraz']['yuksek_soc_opt']
    assert low['düşükte']['model_net_enerji_wh']==pytest.approx(100)
    assert low['yüksekte']['depolanamayan_rejen_wh']==pytest.approx(600)
    assert low['yüksekte']['batarya_farki_wh']==pytest.approx(700)
    assert high['yüksekte']['batarya_farki_wh']==pytest.approx(300)
    assert high['yüksekte']['depolanamayan_rejen_wh']==pytest.approx(0)


def test_ayni_yol_kaldiysa_hatalı_doyum_etiketi_verilmez():
    G=nx.DiGraph()
    for n in ('s','t'):G.add_node(n,yukseklik_m=0)
    G.add_edge('s','t',batarya_j=300*3600)
    r=soc_yollari_capraz_karsilastir(G,'s','t')
    assert not r['yol_degisti']
    assert r['yorum']=='YOL_AYNI'
    assert r['capraz']['dusuk_soc_opt']['yüksekte']['depolanamayan_rejen_wh']==0


@pytest.mark.parametrize('dusuk,yuksek,rezerv,kap', [
    (100,25,20,50),(25,25,20,50),(10,100,20,50),
    (25,101,20,50),(float('nan'),100,20,50),(25,100,20,0),
])
def test_gecersiz_kosullar_reddedilir(dusuk,yuksek,rezerv,kap):
    G=nx.DiGraph();G.add_node('s',yukseklik_m=0);G.add_node('t',yukseklik_m=0)
    with pytest.raises(ValueError):
        soc_yollari_capraz_karsilastir(G,'s','t',dusuk_soc=dusuk,yuksek_soc=yuksek,rezerv=rezerv,kapasite=kap)


def test_iki_soc_de_uygun_yol_gerekiyor():
    G=nx.DiGraph()
    for n in ('s','t'):G.add_node(n,yukseklik_m=0)
    G.add_edge('s','t',batarya_j=10000*3600)
    with pytest.raises(ValueError,match='iki SoC'):
        soc_yollari_capraz_karsilastir(G,'s','t',dusuk_soc=25,yuksek_soc=100,rezerv=20)
