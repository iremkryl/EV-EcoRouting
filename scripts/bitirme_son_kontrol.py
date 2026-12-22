"""P2.9 (ana SoC) ve P3.0 (isteğe bağlı araştırma) deney raporu bütünlüğü.

Kullanım: python -u scripts/bitirme_son_kontrol.py
Gerçek yol ağı tekrar hesaplanmaz; mevcut raporlar doğrulanır.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def _rapor_oku(path, csv_name, json_name, manifest_name):
    path=Path(path)
    if not path.is_file():raise FileNotFoundError(f'Rapor bulunamadı: {path}')
    with zipfile.ZipFile(path) as f:
        all_names=set(f.namelist())
        if not {csv_name,json_name,manifest_name}.issubset(all_names):
            raise ValueError(f'Rapor dosyaları eksik: {path.name}')
        manifest=json.loads(f.read(manifest_name))
        for name,code in manifest.get('sha256',{}).items():
            if name not in all_names or hashlib.sha256(f.read(name)).hexdigest()!=code:
                raise ValueError(f'SHA256 uyuşmuyor: {name}')
        if not manifest.get('sha256'):
            raise ValueError('Manifest hash listesi boş')
        rows=list(csv.DictReader(io.StringIO(f.read(csv_name).decode('utf-8-sig'))))
        result=json.loads(f.read(json_name))
    return rows,result,hashlib.sha256(path.read_bytes()).hexdigest()


def rapor_denetle(p29,p30=None):
    rows,a,sha=_rapor_oku(p29,'p2_9_astar_karsilastirma.csv',
                         'p2_9_astar_ozet.json','p2_9_manifest.json')
    if int(a['kayit'])!=len(rows):
        raise ValueError('P2.9 özet ve CSV kayıt sayıları uyuşmuyor')
    limit=sum(r.get('hizli_durum')=='LIMIT_ASILDI' for r in rows)
    if limit!=int(a['limit_asildi']):
        raise ValueError('P2.9 arama limiti sayısı uyuşmuyor')
    p29={'kayit':len(rows),'arama_limiti':limit,
         'uygun':sum(r.get('hizli_durum')=='UYGUN' for r in rows),
         'sha256':sha,'ana_yontem':True}
    p30info={'durum':'ATLANDI','not':'P3.0 isteğe bağlı araştırma; bitirme SoC sistemi için gerekli değil.'}
    if p30 is not None:
        r,b,sha2=_rapor_oku(p30,'p3_0_soc_pareto.csv',
                           'p3_0_ozet.json','p3_0_manifest.json')
        if int(b['toplam_kosul'])!=len(r):
            raise ValueError('P3.0 özet ve CSV kayıt sayıları uyuşmuyor')
        limit30=sum(row.get('durum')=='LIMIT_ASILDI' for row in r)
        if limit30!=int(b['arama_limiti']):
            raise ValueError('P3.0 arama limiti sayısı uyuşmuyor')
        p30info={'durum':'ARSIV','kayit':len(r),'tamamlanan':int(b['tamamlanan']),
                 'arama_limiti':limit30,'sha256':sha2,'ana_yontem':False}
    return {'durum':'DOGRU', 'ana_soc_raporu':p29,'istege_bagli_pareto':p30info,
            'sonuc':'Bitirme uygulamasının ana SoC kararı P2.9 A* + SoC-enerji + şarj adayıdır. '
                    'P3.0 tam Pareto henüz araştırma aşamasındadır.',
            'sinir':'Trafik ve batarya/araç katsayıları varsayımsaldır; OSM istasyonları canlı doğrulanmaz.'}


def main(args=None):
    parser=argparse.ArgumentParser(description='Bitirme SoC raporu son bütünlük kontrolü')
    parser.add_argument('--p29',type=Path,default=ROOT/'reports/p2_9_toplu_astar1_n6.zip')
    parser.add_argument('--p30',type=Path,default=ROOT/'reports/p3_0_soc_pareto_pareto1_n3.zip')
    parser.add_argument('--cikti',type=Path,default=ROOT/'reports/bitirme_soc_son_kontrol.json')
    p=parser.parse_args(args)
    sonuc=rapor_denetle(p.p29,p.p30 if p.p30.is_file() else None)
    p.cikti.parent.mkdir(parents=True,exist_ok=True)
    p.cikti.write_text(json.dumps(sonuc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('ANA SoC: ',sonuc['ana_soc_raporu']['kayit'],'kayıt; ',
          sonuc['ana_soc_raporu']['arama_limiti'],'limit')
    print('P3.0 araştırma: ',sonuc['istege_bagli_pareto'])
    print('RAPOR:',p.cikti)
    return sonuc

if __name__=='__main__':main()
