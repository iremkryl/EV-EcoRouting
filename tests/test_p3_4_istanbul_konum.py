from pathlib import Path
import sys
import networkx as nx
import pytest
from shapely.geometry import box
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from evroute.istanbul_kapsam import (CAPALAR,il_siniri_dogrula,sigma_secenekleri,
    veri_hazir,konum_cifti,konum_esle,sehir_ornekleri)
from evroute.pilot_servis import DugumIndeksi
from p3_4_istanbul_veri_kabul import atomik_yaz


def _idx():
    G=nx.DiGraph()
    tr=Transformer.from_crs(4326,32635,always_xy=True)
    for ad,(lat,lon) in CAPALAR.items():
        x,y=tr.transform(lon,lat)
        G.add_node(ad,x=x,y=y,enlem=lat,boylam=lon)
    # Batı sınırında 28 derecenin altında bir örnek yol noktası.
    x,y=tr.transform(27.99,41.1)
    G.add_node('b',x=x,y=y,enlem=41.1,boylam=27.99)
    return DugumIndeksi.olustur(G)


def test_il_siniri_dar_bolge_reddi():
    assert il_siniri_dogrula(box(27.8,40.7,30,41.6)).is_valid
    with pytest.raises(ValueError,match='dışarıda'):
        il_siniri_dogrula(box(28.9,40.9,29.2,41.2))


def test_serbest_konum_ayni_ve_uzak_nokta():
    idx=_idx()
    a,b,ds,dt=konum_cifti(idx,CAPALAR['Beşiktaş'],CAPALAR['Üsküdar'])
    assert (a,b)==('Beşiktaş','Üsküdar') and max(ds,dt)<1e-7
    with pytest.raises(ValueError,match='aynı'):
        konum_cifti(idx,CAPALAR['Üsküdar'],CAPALAR['Üsküdar'])
    with pytest.raises(ValueError,match='uzakta'):
        konum_esle(idx,41.5,30.4)
    assert konum_esle(idx,41.1,27.99)[0]=='b'


def test_sehir_senaryolari_ters_yon():
    sen=sehir_ornekleri(_idx())
    assert len(sen)==6 and sen[0][1:]==sen[1][1:][::-1]


def test_sehir_tek_sigma_ve_pilot_korumasi(tmp_path):
    assert sigma_secenekleri('istanbul')==(30,)
    assert sigma_secenekleri('kartal')==(0,30,45)
    p=tmp_path/'data'/'raw';p.mkdir(parents=True)
    q=tmp_path/'data'/'processed';q.mkdir()
    (p/'istanbul_yol_agi.graphml').touch()
    assert not veri_hazir(tmp_path,'istanbul')
    (q/'istanbul_enerji_dem30.pkl').touch()
    assert veri_hazir(tmp_path,'istanbul')
    assert not veri_hazir(tmp_path,'kartal')


def test_atomik_kayit_ve_eski_dosya_koruma(tmp_path):
    f=tmp_path/'graf.pkl'
    def hatali(p):
        p.write_bytes(b'yarim')
        raise RuntimeError('kesildi')
    with pytest.raises(RuntimeError):atomik_yaz(f,hatali)
    assert not f.exists() and not list(tmp_path.iterdir())
    atomik_yaz(f,lambda p:p.write_bytes(b'tam'))
    with pytest.raises(FileExistsError):atomik_yaz(f,lambda p:p.write_bytes(b'degisti'))
    assert f.read_bytes()==b'tam'
