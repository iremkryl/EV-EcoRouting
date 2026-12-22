import networkx as nx
import pytest
from shapely.geometry import box
from evroute import algoritma_karsilastirma as alg
from evroute.istanbul_sarj_indir import sorgu_hazirla, yaniti_kayitlara, indir
from evroute.yol_algoritmalari import NegatifCevrimHatasi
from evroute.pilot_servis import rota_hesapla, _utm_transformer
from evroute.rota_motoru import RotaMotoru
from test_pilot_servis import graph

def test_kuyruk_bf_sifir_cevrim_ve_negatif_kenar():
    g=nx.DiGraph()
    for u,v,w in [('s','a',2),('a','b',0),('b','a',0),('b','t',-1)]:
        g.add_edge(u,v,batarya_j=w)
    r=alg.bellman_ford_kuyruk(g,'s','t')
    assert r.maliyet==1 and r.yol==('s','a','b','t')
    assert alg.bellman_ford_kuyruk(g,'t','s') is None
    g.add_edge('b','a',batarya_j=-1)
    with pytest.raises(NegatifCevrimHatasi):
        alg.bellman_ford_kuyruk(g,'s','t')

def test_hizli_mod_bf_cagirmiyor(monkeypatch):
    g=graph()
    full=alg.enerji_algoritmalarini_karsilastir(g,1,3)
    def forbidden(*a,**kw): raise AssertionError('BF çağrıldı')
    monkeypatch.setattr(alg,'bellman_ford_kuyruk',forbidden)
    quick=alg.enerji_algoritmalarini_karsilastir(g,1,3,bellman_ford_dahil=False)
    assert full['durum']=='DOGRULANDI' and len(full['satirlar'])==4
    assert quick['durum']=='UC_ALGORITMA_ESIT' and not quick['bellman_ford_dahil']
    assert [r['enerji_wh'] for r in quick['satirlar']]==[r['enerji_wh'] for r in full['satirlar'][1:]]

def test_motor_tekrar_kullanimi():
    g=graph()
    motor=RotaMotoru(g)
    for s,t in [(1,3),(3,1)]:
        a=rota_hesapla(g,s,t)
        b=rota_hesapla(g,s,t,motor=motor)
        assert a['rotalar']==b['rotalar']
    assert _utm_transformer() is _utm_transformer()

SINIR={'osm_id':'123','osm_type':'relation'}
AREA=3600000123
POLY=box(28,40,30,42)
DATA={'elements':[{'type':'area','id':AREA},{'type':'node','id':1,'lat':41,'lon':29,
    'tags':{'amenity':'charging_station','access':'yes','socket:type2_combo':'2',
            'socket:type2_combo:output':'50 kW'}},
    {'type':'way','id':2,'center':{'lat':41.1,'lon':29.1},
     'tags':{'amenity':'charging_station'}}]}

def test_sorgu_ve_snapshot():
    area,q=sorgu_hazirla(SINIR)
    assert area==AREA and 'nwr' in q and 'out center' in q
    rows=yaniti_kayitlara(DATA,area,POLY)
    assert len(rows)==2
    assert rows[0]['dc_guc_kw']=='50' and rows[1]['erisim']=='bilinmiyor'
    assert rows[1]['osm_link']=='https://www.openstreetmap.org/way/2'

@pytest.mark.parametrize('payload',[{}, {'elements':[]},{'elements':[{'type':'area','id':AREA}]},
                                    {**DATA,'remark':'timeout'}])
def test_hata_ve_bos_veri_reddi(payload):
    with pytest.raises(ValueError): yaniti_kayitlara(payload,AREA,POLY)

def test_sunucu_hatasi_yedek_sorgu():
    calls=[]
    class Response:
        def raise_for_status(self): pass
        def json(self):
            if len(calls)==1: raise ValueError('HTML response')
            return DATA
    def post(url,**kw):
        calls.append((url,kw))
        return Response()
    rows,url=indir(SINIR,POLY,endpoints=('first','second'),post=post)
    assert len(rows)==2 and url=='second' and len(calls)==2
    assert calls[0][1]['timeout']==(8,45)

def test_sarj_tek_basina_grafi_korur(tmp_path,monkeypatch):
    import json
    import evroute.istanbul_sarj_indir as mod
    from p3_4_istanbul_veri_kabul import sarj_hazirla
    raw=tmp_path/'data'/'raw'
    raw.mkdir(parents=True)
    (raw/'istanbul_il_siniri.json').write_text(json.dumps({**SINIR,'wkt':box(27.8,40.7,30,41.6).wkt}))
    g=raw/'istanbul_yol_agi.graphml';g.write_bytes(b'GRAF')
    target=tmp_path/'data'/'charging'/'istanbul_osm_sarj.csv'
    def fail(*a): raise RuntimeError('Sunucu hatası')
    monkeypatch.setattr(mod,'indir',fail)
    with pytest.raises(RuntimeError): sarj_hazirla(tmp_path)
    assert not target.exists() and g.read_bytes()==b'GRAF'
    monkeypatch.setattr(mod,'indir',lambda *a:(yaniti_kayitlara(DATA,AREA,POLY),'test'))
    sarj_hazirla(tmp_path)
    assert 'OSM_node_1' in target.read_text(encoding='utf-8-sig') and g.read_bytes()==b'GRAF'
    monkeypatch.setattr(mod,'indir',fail)
    sarj_hazirla(tmp_path)
