"""P2.2.3 her iki ilçeyi tek komutta çalıştır, raporla ve ZIP oluştur."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def _dogrulanmis_eski_rapor(base,stem):
    p=base/(stem+'_ozet.json')
    if not p.exists(): return False
    try:
        info=json.loads(p.read_text(encoding='utf-8'))
        return all((base/(stem+suffix)).is_file() and
           hashlib.sha256((base/(stem+suffix)).read_bytes()).hexdigest()==info[key]
           for suffix,key in (('_ortak.csv','ortak_sha256'),('_dem.csv','dem_sha256'),('_etkilesim.csv','etkilesim_sha256')))
    except (KeyError,ValueError,OSError,TypeError):
        return False


def calistir_ve_paketle(etiket,n_od=6,profiller='tum',sigmalar=(0,30,45),root=ROOT):
    root=Path(root)
    base=root/'reports';base.mkdir(parents=True,exist_ok=True)
    output=base/f'p2_2_3_iki_ilce_{etiket}_n{n_od}.zip'
    if output.exists():raise FileExistsError(f'Önceden ZIP mevcut: {output}')
    artifacts=[]
    for city in ('uskudar','kadikoy'):
        stem=f'p2_2_3_{city}_{etiket}_n{n_od}'
        files=[base/(stem+s) for s in ('_ortak.csv','_dem.csv','_etkilesim.csv','_ozet.json')]
        if _dogrulanmis_eski_rapor(base,stem):
            print(f'ATLANDI (HASH DOĞRULANDI): {city}',flush=True)
        else:
            if any(p.exists() for p in files):
                raise FileExistsError(f'Eksik veya hash hatalı mevcut rapor: {stem}; farklı etiket kullanın')
            command=[sys.executable,str(root/'scripts'/'p2_2_3_toplu_deney.py'),
                     '--ad',city,'--n-od',str(n_od),'--etiket',etiket,
                     '--kutle-profilleri',profiller,'--sigmalar',*(str(v) for v in sigmalar)]
            print('ÇALIŞIYOR:',city,flush=True)
            subprocess.run(command,cwd=root,check=True)
        artifacts.extend(files)
    report=base/f'p2_2_3_iki_ilce_{etiket}_n{n_od}_rapor.md'
    if not report.exists():
        subprocess.run([sys.executable,str(root/'scripts'/'p2_2_3_iki_ilce_raporu.py'),
                        '--etiket',etiket,'--n-od',str(n_od)],cwd=root,check=True)
    artifacts.append(report)
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in artifacts:z.write(p,p.name)
    print('TAMAMLANDI — TEK ZIP:',output,flush=True)
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--etiket',required=True)
    p.add_argument('--n-od',type=int,choices=(1,2,3,4,5,6),default=6)
    p.add_argument('--sigmalar',type=int,nargs='+',choices=(0,30,45),default=[0,30,45])
    p.add_argument('--kutle-profilleri',choices=('referans','tum'),default='tum')
    a=p.parse_args()
    if not a.etiket.replace('_','').isalnum() or len(set(a.sigmalar)) !=len(a.sigmalar):
        p.error('Geçersiz etiket veya tekrarlanan sigma')
    calistir_ve_paketle(a.etiket,a.n_od,a.kutle_profilleri,tuple(a.sigmalar))

if __name__=='__main__':main()
