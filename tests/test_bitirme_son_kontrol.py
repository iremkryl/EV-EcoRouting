"""Üretilmiş raporları hash ve kayıt sayısı ile doğrula."""
import importlib.util
import hashlib
import json
from pathlib import Path
import zipfile
import pytest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('bsk',ROOT/'scripts/bitirme_son_kontrol.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)


def zip_uret(tmp,section='p29'):
    d={'p29':('p2_9_astar_karsilastirma.csv','p2_9_astar_ozet.json','p2_9_manifest.json',
               'hizli_durum\nUYGUN\n',{'kayit':1,'limit_asildi':0}),
       'p30':('p3_0_soc_pareto.csv','p3_0_ozet.json','p3_0_manifest.json',
               'durum\nLIMIT_ASILDI\n',{'toplam_kosul':1,'tamamlanan':0,'arama_limiti':1})}
    cn,jn,mn,data,summary=d[section]
    b=data.encode(); c=json.dumps(summary).encode()
    path=tmp/(section+'.zip')
    with zipfile.ZipFile(path,'w') as z:
        z.writestr(cn,b);z.writestr(jn,c)
        z.writestr(mn,json.dumps({'sha256':{cn:hashlib.sha256(b).hexdigest(),
                                           jn:hashlib.sha256(c).hexdigest()}}))
    return path


def test_ana_ve_arsiv_ayrilir(tmp_path):
    out=mod.rapor_denetle(zip_uret(tmp_path),zip_uret(tmp_path,'p30'))
    assert out['ana_soc_raporu']['kayit']==1
    assert out['ana_soc_raporu']['arama_limiti']==0
    assert out['istege_bagli_pareto']['arama_limiti']==1
    assert out['istege_bagli_pareto']['ana_yontem'] is False


def test_pareto_yoksa_sorun_yok(tmp_path):
    assert mod.rapor_denetle(zip_uret(tmp_path))['istege_bagli_pareto']['durum']=='ATLANDI'


def test_hash_kontrolu(tmp_path):
    src=zip_uret(tmp_path)
    with zipfile.ZipFile(src) as zin:parts={n:zin.read(n) for n in zin.namelist()}
    parts['p2_9_astar_karsilastirma.csv']+=b'TAMPER\n'
    with zipfile.ZipFile(src,'w') as zout:
        for name,data in parts.items():zout.writestr(name,data)
    with pytest.raises(ValueError,match='SHA256'):mod.rapor_denetle(src)


def test_cikti_yalniz_json(tmp_path):
    p=zip_uret(tmp_path)
    out=tmp_path/'sub'/ 'ozet.json'
    mod.main(['--p29',str(p),'--p30',str(tmp_path/'none.zip'),'--cikti',str(out)])
    assert out.exists()
    assert json.loads(out.read_text())['durum']=='DOGRU'
