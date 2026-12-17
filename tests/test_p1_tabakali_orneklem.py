"""P1.3 tabakalı Pareto stres örneklemi testleri."""
import random
import pytest
from evroute.p1_orneklem import tabakali_cift_sec


def uret(n_kat=18,n_grup=9):
    rows=[]
    for k in range(n_kat):
        for i in range(n_grup):
            group=f'{k}-{i}'
            for yon,s,t in [('ileri',f's_{group}',f't_{group}'),
                             ('donus',f't_{group}',f's_{group}')]:
                rows.append({'sigma_m':'30','orneklem_kati':f'kat{k:02}',
                             'cift_grubu':group,'yon':yon,'kaynak':s,'hedef':t,
                             'kus_ucusu_m':str(1000+k*10+i)})
            rows.append({'sigma_m':'45','orneklem_kati':f'kat{k:02}',
                         'cift_grubu':group,'yon':'ileri','kaynak':f's_{group}',
                         'hedef':f't_{group}','kus_ucusu_m':'1200'})
    return rows


def test_18_tabaka_ve_tam_ters_yon():
    result=tabakali_cift_sec(uret(),18,tohum=42)
    assert len(result)==36
    assert len({r['orneklem_kati'] for r in result}) ==18
    assert len({r['cift_grubu'] for r in result})==18
    for i in range(0,len(result),2):
        a,b=result[i:i+2]
        assert (a['yon'],b['yon'])==('ileri','donus')
        assert a['kaynak']==b['hedef'] and a['hedef']==b['kaynak']


def test_36_cift_her_tabakadan_iki_grup():
    result=tabakali_cift_sec(uret(),36,tohum=1)
    assert len(result)==72
    assert all(sum(r['orneklem_kati']==f'kat{k:02}' and r['yon']=='ileri'
                   for r in result)==2 for k in range(18))


def test_tekrarlanabilir_ve_girdi_sirasindan_bagimsiz():
    data=uret()
    x=tabakali_cift_sec(data,18,tohum=19)
    random.Random(100).shuffle(data)
    y=tabakali_cift_sec(data,18,tohum=19)
    assert x==y
    assert tabakali_cift_sec(data,18,tohum=22)!=y


def test_eksik_tabaka_kapsami_reddedilir():
    with pytest.raises(ValueError,match='Tam tabaka kapsaması'):
        tabakali_cift_sec(uret(),17)


def test_kayip_donus_reddedilir():
    data=uret()
    del data[1]
    with pytest.raises(ValueError,match='eksik veya tekrarlı'):
        tabakali_cift_sec(data,18)


def test_yetersiz_cift_reddedilir():
    with pytest.raises(ValueError,match='yalnızca'):
        tabakali_cift_sec(uret(n_grup=1),19)


def test_kat_uyusmazligi_reddedilir():
    data=uret()
    data[1]['orneklem_kati']='yanlis'
    with pytest.raises(ValueError,match='tabaka etiketi'):
        tabakali_cift_sec(data,18)


def test_ters_dugum_uyusmazligi_reddedilir():
    data=uret()
    data[1]['kaynak']='yanlis'
    with pytest.raises(ValueError,match='düğümleri uyuşmuyor'):
        tabakali_cift_sec(data,18)
