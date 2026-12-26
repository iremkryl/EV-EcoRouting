from __future__ import annotations
import csv
import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def cli():
    spec=importlib.util.spec_from_file_location('p30',ROOT/'scripts/p3_0_soc_pareto_dengeli_rota_deneyi.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def graph():
    H=nx.DiGraph()
    for n in range(4):
        H.add_node(n,yukseklik_m=0.,x=float(n),y=float(n))
    for u,v,e,t in ((0,1,650,10),(1,3,100,10),(0,2,200,25),(2,3,200,25)):
        H.add_edge(u,v,batarya_j=e*3600.,sure_s=t,uzunluk_m=100.)
    return H


def mock(monkeypatch):
    import evroute.pilot_servis as ps
    import evroute.p2_4_entegrasyon as en
    from evroute.enerji_modeli import REFERANS_ARAC
    monkeypatch.setattr(ps,'graf_ac',lambda _:graph())
    monkeypatch.setattr(ps,'ana_bilesen_dugumleri',lambda G:set(G))
    monkeypatch.setattr(ps,'ornek_odler',lambda G,ids,n:[('Duman',0,3)][:n])
    monkeypatch.setattr(en,'arac_olustur',lambda kod,cap:REFERANS_ARAC)
    monkeypatch.setattr(en,'trafik_senaryosu_grafi',lambda G,arac,trafik:G)


def test_tek_kosul_degerleri_ve_stres():
    c=cli()
    r=c.tek_kosul(graph(),0,3,ilce='uskudar',guzergah='Duman',
         trafik='serbest',soc=25,rezerv=20,kapasite=50)
    assert r['durum']=='TAMAMLANDI' and r['pareto_adet']==2
    assert r['hizli_dk']==pytest.approx(20/60)
    assert r['dengeli_dk'] in (pytest.approx(20/60),pytest.approx(50/60))
    assert r['ekonomik_varis_soc']>=r['hizli_varis_soc']
    assert r['dengeli_stres20_uygun']


def test_referans_enerji_ve_hizli_esitligi():
    c=cli()
    base={'hizli_durum':'UYGUN','hizli_dk':20/60,
          'enerji_durum':'UYGUN','enerji_varis_soc':24.2}
    r=c.tek_kosul(graph(),0,3,ilce='uskudar',guzergah='Duman',trafik='serbest',
        soc=25,rezerv=20,kapasite=50,ref=base)
    assert r['p29_hizli_eslesti'] and r['p29_enerji_soc_eslesti']
    with pytest.raises(AssertionError,match='enerji ucu'):
        c.tek_kosul(graph(),0,3,ilce='uskudar',guzergah='Duman',trafik='serbest',
        soc=25,rezerv=20,kapasite=50,ref={**base,'enerji_varis_soc':24.0})
    with pytest.raises(AssertionError,match='süre ucu'):
        c.tek_kosul(graph(),0,3,ilce='uskudar',guzergah='Duman',trafik='serbest',
        soc=25,rezerv=20,kapasite=50,ref={**base,'hizli_dk':21/60})


def test_tam_zip_rapor_uretimi_ve_yeniden_yazma_engeli(tmp_path,monkeypatch):
    mock(monkeypatch)
    c=cli();out=c.calistir(root=tmp_path,n_od=1,girdi=None,etiket='test')
    assert out.parent==tmp_path/'reports'
    with zipfile.ZipFile(out) as z:
        assert set(z.namelist())=={'p3_0_soc_pareto.csv','p3_0_ozet.json','p3_0_manifest.json'}
        rows=list(csv.DictReader(io.StringIO(z.read('p3_0_soc_pareto.csv').decode('utf8'))))
        assert len(rows)==8
        summary=json.loads(z.read('p3_0_ozet.json'))
        assert summary['toplam_kosul']==8 and summary['tamamlanan']==8
        assert summary['uygun_pareto']==8 and summary['arama_limiti']==0
        for name,digest in json.loads(z.read('p3_0_manifest.json'))['sha256'].items():
            assert hashlib.sha256(z.read(name)).hexdigest()==digest
    with pytest.raises(FileExistsError):c.calistir(root=tmp_path,n_od=1,girdi=None,etiket='test')


def test_arama_limitinde_yaniltici_pareto_yok(tmp_path,monkeypatch):
    mock(monkeypatch)
    c=cli()
    path=c.calistir(root=tmp_path,n_od=1,girdi=None,etiket='limit',max_labels=2)
    with zipfile.ZipFile(path) as z:
        rows=list(csv.DictReader(io.StringIO(z.read('p3_0_soc_pareto.csv').decode())))
    assert len(rows)==8 and all(r['durum']=='LIMIT_ASILDI' for r in rows)
    assert all(not r['pareto_adet'] and not r['dengeli_dk'] for r in rows)


def test_eski_gercek_rapor_sha(tmp_path):
    c=cli()
    src=ROOT/'reports'/'p2_9_toplu_astar1_n6.zip'
    if not src.is_file():pytest.skip('P2.9 gerçek raporu test ortamına bağlı değil')
    old,digest=c.p29_referansi(src)
    assert len(old)==72 and len(digest)==64
    tampered=tmp_path/'bad.zip'
    with zipfile.ZipFile(src) as zin,zipfile.ZipFile(tampered,'w') as zout:
        for name in zin.namelist():
            payload=zin.read(name)
            if name=='p2_9_astar_karsilastirma.csv':payload+=b'wrong'
            zout.writestr(name,payload)
    with pytest.raises(ValueError,match='SHA256'):
        c.p29_referansi(tampered)


def test_pilot_arayuz_baglantisi():
    import ast
    tree = ast.parse((ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf8'))
    branch = next(n for n in ast.walk(tree) if isinstance(n, ast.If)
                  and isinstance(n.test, ast.Call) and ast.unparse(n.test.func) == 'st.button'
                  and any(k.arg == 'key' and isinstance(k.value, ast.Constant)
                          and k.value.value == 'p30_hesapla' for k in n.test.keywords))
    assert any(isinstance(n, ast.Call) and ast.unparse(n.func) == 'soc_pareto_rotalari'
               for n in ast.walk(branch))
    assert any(isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store)
               and ast.unparse(n.value) == 'st.session_state'
               and isinstance(n.slice, ast.Constant) and n.slice.value == 'p30_rapor'
               for n in ast.walk(branch))
    choice = next(n for n in ast.walk(tree) if isinstance(n, ast.Call)
                  and ast.unparse(n.func) == 'dengeli_soc_sec')
    assert any(k.arg == 'zaman_onceligi' and 'p30_zaman' in ast.unparse(k.value)
               for k in choice.keywords)
    assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and n.func.attr == 'metric' and len(n.args) >= 2
               and ast.unparse(n.args[1]) == "p30_data['pareto_adet']" for n in ast.walk(tree))
    assert any(isinstance(n, ast.Assign) and ast.unparse(n.value) == "chosen['yol']"
               and any(ast.unparse(t) == 'p30_yol' for t in n.targets) for n in ast.walk(tree))
