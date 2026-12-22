import csv
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from p2_2_3_toplu_deney import calistir
from p2_2_3_iki_ilce_raporu import rapor_yaz
from p2_2_3_iki_ilce_deney_paketleme import _dogrulanmis_eski_rapor
from test_p2_2_ortak_senaryolar import graf


def test_birlesik_calisma_iki_dem_uc_profil():
    graphs={0:graf(),30:graf(3)}
    rows,dem,interaction,report=calistir(graphs,[('A',0,3)],ad='test',profiller=('referans','togg','tesla'))
    assert len(rows)==66
    assert len(dem)==3
    assert len(interaction)==24
    assert report['n_fizik_satir']==66
    assert report['n_dem_satir']==3
    assert report['n_etkilesim_satir']==24
    assert report['n_ortak_varyant']==11


def test_hash_kontrolu_ve_iki_ilce_raporu(tmp_path):
    for city in ('uskudar','kadikoy'):
        stem=f'p2_2_3_{city}_test_n1'
        for s in ('_ortak.csv','_dem.csv','_etkilesim.csv'):
            (tmp_path/(stem+s)).write_text('a,b\n1,2\n',encoding='utf-8')
        j={'ortak_sha256':hashlib.sha256((tmp_path/(stem+'_ortak.csv')).read_bytes()).hexdigest(),
           'dem_sha256':hashlib.sha256((tmp_path/(stem+'_dem.csv')).read_bytes()).hexdigest(),
           'etkilesim_sha256':hashlib.sha256((tmp_path/(stem+'_etkilesim.csv')).read_bytes()).hexdigest(),
           'n_od':1,'n_profiller':3,'n_sigma':2,'n_fizik_satir':66,'n_etkilesim_satir':24,'degisen_rota':1,
           'yakin_esdeger':1,'esik_ustu':0,'dem_rota_degisen':0}
        (tmp_path/(stem+'_ozet.json')).write_text(json.dumps(j),encoding='utf-8')
        assert _dogrulanmis_eski_rapor(tmp_path,stem)
    out=tmp_path/'sonuc.md'
    rapor_yaz(tmp_path,'test',1,out)
    assert '| Ortak fizik kaydı | 66 | 66 |' in out.read_text(encoding='utf8')
    f=tmp_path/'p2_2_3_kadikoy_test_n1_ortak.csv'
    f.write_text('bozuldu')
    assert not _dogrulanmis_eski_rapor(tmp_path,'p2_2_3_kadikoy_test_n1')
    with pytest.raises(ValueError,match='Hash'):
        rapor_yaz(tmp_path,'test',1,out)
