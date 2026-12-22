"""P2.6: kaynak rapor kalite kontrolü + isteğe bağlı gerçek graf SoC stres taraması.

Tek komut:
 python -u scripts/p2_6_soc_enerji_stres_denetimi.py --girdi reports/p2_5_toplu1_sonuclar.zip --gercek-graf
"""
from __future__ import annotations
import argparse
import csv
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path:sys.path.insert(0,str(ROOT/'src'))
from evroute.p2_6_sonuc_analizi import rapor_ozeti,sarj_esikleri_deneyi
from evroute.p2_6_saglamlik import rota_soc_dayaniklilik


def _csv(rows):
    if not rows:raise ValueError('Boş sonuç listesi')
    buff=io.StringIO(newline='')
    w=csv.DictWriter(buff,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return buff.getvalue()


def gercek_graf_taramasi(root=ROOT,*,adlar=('uskudar','kadikoy'),n_od=6,
                          trafikler=('serbest','orta','yogun'),soclar=(21.2,25.),
                          sigma=30,rezerv=20.):
    """72 koşul: her seçilmiş SoC-optimum rota için sabit yolda 0/10/20% stres.

    Yeni sapma altında rota yeniden optimize edilmez; gerçek hata/güven aralığı DEĞİLDİR.
    """
    from evroute.pilot_servis import graf_ac,ana_bilesen_dugumleri,ornek_odler
    from evroute.p2_4_entegrasyon import arac_olustur,trafik_senaryosu_grafi,senaryo_grafi_od
    if not 1<=n_od<=6 or not adlar or any(x not in ('uskudar','kadikoy') for x in adlar):
        raise ValueError('İlçe/güzergâh ayarı geçersiz')
    rows=[]
    for ad in adlar:
        p=Path(root)/'data'/'processed'/f'{ad}_enerji_dem{sigma}.pkl'
        G=graf_ac(p)
        odler=ornek_odler(G,ana_bilesen_dugumleri(G),n=n_od)
        arac=arac_olustur('referans',50.)
        for trafik in trafikler:
            H=trafik_senaryosu_grafi(G,arac,trafik)
            for adi,s,t in odler:
                for soc in soclar:
                    senaryo=senaryo_grafi_od(H,s,t,arac,soc,rezerv)
                    if senaryo['durum']!='TAMAMLANDI':
                        raise RuntimeError(f'Rota grafında yol yok: {ad} {adi}')
                    opt=senaryo['soc_opt']
                    satir={'ilce':ad,'guzergah':adi,'trafik':trafik,
                        'baslangic_soc':soc,'rezerv_soc':rezerv,
                        'opt_uygun':opt['durum']=='UYGUN'}
                    if opt['durum']=='UYGUN':
                        day=rota_soc_dayaniklilik(H,opt['yol'],
                            kapasite_kwh=50.,baslangic_soc=soc,rezerv_soc=rezerv)
                        satir.update({'rota_sure_dk':round(opt['sure_dk'],4),
                            'nominal_varis_soc':round(opt['varis_soc_yuzde'],6),
                            'nominal_marj_wh':round(day[0]['rezerv_marji_wh'],3),
                            'stres10_uygun':day[1]['durum']=='UYGUN',
                            'stres20_uygun':day[2]['durum']=='UYGUN',
                            'stres10_marj_wh':round(day[1]['rezerv_marji_wh'],3),
                            'stres20_marj_wh':round(day[2]['rezerv_marji_wh'],3)})
                    else:
                        satir.update({'rota_sure_dk':'','nominal_varis_soc':'',
                            'nominal_marj_wh':'','stres10_uygun':'',
                            'stres20_uygun':'','stres10_marj_wh':'','stres20_marj_wh':''})
                    rows.append(satir)
            print(f'P2.6 {ad} {trafik}: {len(odler)*len(soclar)} koşul',flush=True)
    tamam=[x for x in rows if x['opt_uygun']]
    ozet={'toplam_kosul':len(rows),'nominal_uygun':len(tamam),
         'stres10_uygun':sum(x['stres10_uygun'] is True for x in tamam),
         'stres20_uygun':sum(x['stres20_uygun'] is True for x in tamam),
         'ilceler':{ad:{'toplam':sum(x['ilce']==ad for x in rows),
                        'nominal_uygun':sum(x['ilce']==ad for x in tamam),
                        'stres10_uygun':sum(x['ilce']==ad and x['stres10_uygun'] is True for x in tamam),
                        'stres20_uygun':sum(x['ilce']==ad and x['stres20_uygun'] is True for x in tamam)} for ad in adlar},
         'uyari':'Artan pozitif enerji ve azalan rejenerasyon KEŞİFSEL varsayımdır; '
                 'SoC kenar sonunda kontrol edilir; rota yeni belirsizlikte yeniden optimize edilmez.'}
    return rows,ozet


def calistir(girdi,*,cikti=None,gercek_graf=False,root=ROOT,n_od=6):
    girdi=Path(girdi)
    if not girdi.is_file():raise FileNotFoundError(girdi)
    if cikti is None:cikti=Path(root)/'reports'/'p2_6_toplu_kalite_ve_stres.zip'
    cikti=Path(cikti)
    if cikti.exists():raise FileExistsError(f'Üzerine yazılmıyor: {cikti}')
    ozet=rapor_ozeti(girdi)
    deneme=sarj_esikleri_deneyi()
    ozet.pop('model_farklari',None)
    payload={'p2_6_p25_kalite_ozeti.json':json.dumps(ozet,ensure_ascii=False,indent=2)+'\n',
             'p2_6_sarj_esik_karsilastirmasi.csv':_csv(deneme)}
    if gercek_graf:
        satirlar,stres=gercek_graf_taramasi(root,n_od=n_od)
        payload['p2_6_gercek_graf_soc_stres.csv']=_csv(satirlar)
        payload['p2_6_gercek_graf_soc_stres_ozet.json']=json.dumps(stres,ensure_ascii=False,indent=2)+'\n'
    cikti.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(cikti,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for ad,veri in sorted(payload.items()):z.writestr(ad,veri)
    print('P2.6 —',ozet['kayit_sayisi'],'kayıt /',ozet['benzersiz_senaryo'],'benzersiz senaryo')
    print('Kararlar:',ozet['kararlar'])
    print('Sabit/kademeli süre farkı olan senaryo:',ozet['model_suresi_farkli_senaryo'])
    print('TAMAMLANDI',cikti)
    return cikti

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--girdi',default=str(ROOT/'reports'/'p2_5_toplu1_sonuclar.zip'))
    p.add_argument('--cikti')
    p.add_argument('--gercek-graf',action='store_true')
    p.add_argument('--n-od',type=int,default=6)
    a=p.parse_args()
    calistir(a.girdi,cikti=a.cikti,gercek_graf=a.gercek_graf,n_od=a.n_od)
