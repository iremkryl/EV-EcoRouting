"""P2.2.3: birlikte değişen fizik varsayımları ve DEM kaynaklı rota kararlılığı.

Bunlar üretici kalibrasyonu olmayan, deneysel senaryolardır. SoC'de kullanılmaz.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import product
from statistics import median
import math

from evroute.p2_2_fizik_duyarlilik import PROFILLER
from evroute.p2_2_kutle_senaryolari import kutle_senaryosu
from evroute.p2_2_kutle_karsilastirma import tekrar_enerji_grafi
from evroute.p2_2_kutle_kararlilik import yol_kimligi, yakin_esit_esigi_wh
from evroute.rota_motoru import RotaMotoru, rota_ozeti


@dataclass(frozen=True)
class OrtakSenaryo:
    kod: str
    degisiklikler: tuple[tuple[str, float], ...]
    notu: str

    def arac(self, temel):
        return replace(temel, **dict(self.degisiklikler)) if self.degisiklikler else temel


def ortak_senaryolar():
    """Merkez + 2^3 tam faktöriyel + bütün beş katsayı için iki köşe."""
    sonuc = [OrtakSenaryo('l1_baz', (), 'Referans L1')]
    alanlar = ('yuvarlanma_katsayisi', 'tahrik_verimi', 'rejen_verimi')
    seviyeler = ((0.008, 0.013), (0.85, 0.95), (0.50, 0.80))
    for a,b,c in product((0,1), repeat=3):
        sonuc.append(OrtakSenaryo(f'faktor_{a}{b}{c}', tuple(zip(alanlar, (
            seviyeler[0][a], seviyeler[1][b], seviyeler[2][c]))),
            '3 faktörlü tam faktöriyel köşe; marka verisi değil'))
    sonuc.extend((
        OrtakSenaryo('besli_dusuk_tuketim', (
            ('yuvarlanma_katsayisi',0.008), ('cd_a_m2',0.52),
            ('tahrik_verimi',0.95), ('rejen_verimi',0.80),
            ('yardimci_guc_w',300.0)), 'Keşifsel avantajlı beşli'),
        OrtakSenaryo('besli_yuksek_tuketim', (
            ('yuvarlanma_katsayisi',0.013), ('cd_a_m2',0.76),
            ('tahrik_verimi',0.85), ('rejen_verimi',0.50),
            ('yardimci_guc_w',900.0)), 'Keşifsel dezavantajlı beşli'),
    ))
    return tuple(sonuc)


def _validate_od(G, odler):
    if not odler:
        raise ValueError('En az bir OD gerekli')
    pairs = set()
    for label, s,t in odler:
        if s == t or s not in G or t not in G or (s,t) in pairs:
            raise ValueError(f'Geçersiz veya tekrarlanan OD: {label}')
        pairs.add((s,t))


def ortak_fizik_dene(G, odler, *, profiller=('referans',), ilce='', sigma=30,
                      mutlak_wh=0.5, goreli_oran=0.001):
    _validate_od(G,odler)
    if not profiller or len(set(profiller)) != len(profiller) or any(p not in PROFILLER for p in profiller):
        raise ValueError('Geçersiz veya tekrarlanan kütle profili')
    satirlar = []
    for p in profiller:
        ks = kutle_senaryosu(PROFILLER[p])
        temel = ks.arac
        baz_g = tekrar_enerji_grafi(G,temel)
        baz_m = RotaMotoru(baz_g, arac=temel)
        baz_yollar = {}
        for label,s,t in odler:
            sol = baz_m.en_ekonomik(s,t)
            if sol is None: raise ValueError(f'Baz rota bulunamadı: {label}')
            yol = tuple(sol.yol)
            baz_yollar[(s,t)] = (yol,rota_ozeti(baz_g,yol)['batarya_j']/3600)
        for sen in ortak_senaryolar():
            arac = sen.arac(temel)
            gg = baz_g if sen.kod == 'l1_baz' else tekrar_enerji_grafi(G,arac)
            motor = baz_m if sen.kod == 'l1_baz' else RotaMotoru(gg,arac=arac)
            for label,s,t in odler:
                res = motor.en_ekonomik(s,t)
                if res is None: raise ValueError(f'Rota bulunamadı: {label}/{p}/{sen.kod}')
                yeni_yol = tuple(res.yol)
                eski_yol,baz_wh = baz_yollar[(s,t)]
                fixed_wh = rota_ozeti(gg,eski_yol)['batarya_j']/3600
                oz = rota_ozeti(gg,yeni_yol)
                new_wh = oz['batarya_j']/3600
                gain = fixed_wh-new_wh
                if gain < -1e-5:
                    raise AssertionError(f'Optimum baz yoldan kötü: {label}/{p}/{sen.kod}: {gain}')
                threshold = yakin_esit_esigi_wh(fixed_wh,mutlak_wh=mutlak_wh,goreli_oran=goreli_oran)
                changed = eski_yol != yeni_yol
                satirlar.append(dict(ilce=ilce,sigma_m=sigma,od_etiketi=label,
                    kaynak=str(s),hedef=str(t),kutle_profili=p,kutle_kg=ks.kutle_kg,
                    senaryo=sen.kod,senaryo_notu=sen.notu,
                    **{k:getattr(arac,k) for k in ('yuvarlanma_katsayisi','cd_a_m2','tahrik_verimi','rejen_verimi','yardimci_guc_w')},
                    baz_yol_kimligi=yol_kimligi(eski_yol),
                    optimum_yol_kimligi=yol_kimligi(yeni_yol),
                    rota_degisti=changed,
                    sinif=('AYNI_YOL' if not changed else ('YAKIN_ESDEGER' if gain<=threshold else 'ESIK_USTU_MODEL_FARKI')),
                    baz_wh=baz_wh,sabit_yol_yeni_wh=fixed_wh,optimum_wh=new_wh,
                    parametre_etkisi_sabit_yol_wh=fixed_wh-baz_wh,
                    yeniden_opt_kazanc_wh=max(0.,gain),
                    optimum_sure_dk=oz['sure_s']/60,
                    optimum_km=oz['mesafe_m']/1000))
    return satirlar


def ortak_ozet(satirlar):
    if not satirlar: raise ValueError('Boş sonuç')
    result=[]
    combos=sorted({(r['kutle_profili'],r['sigma_m'],r['senaryo']) for r in satirlar})
    for p,sigma,scenario in combos:
        x=[r for r in satirlar if (r['kutle_profili'],r['sigma_m'],r['senaryo'])==(p,sigma,scenario)]
        result.append(dict(kutle_profili=p,sigma_m=sigma,senaryo=scenario,
           n_od=len(x),medyan_opt_wh=median(r['optimum_wh'] for r in x),
           medyan_sabit_yol_etkisi_wh=median(r['parametre_etkisi_sabit_yol_wh'] for r in x),
           degisen=sum(r['rota_degisti'] for r in x),
           yakin=sum(r['sinif']=='YAKIN_ESDEGER' for r in x),
           esik_ustu=sum(r['sinif']=='ESIK_USTU_MODEL_FARKI' for r in x),
           maks_opt_kazanc_wh=max(r['yeniden_opt_kazanc_wh'] for r in x)))
    return result


def dem_minimax_karsilastir(graflar, odler, *, profiller=('referans',), ilce=''):
    """Her DEM optimumunu aday alıp tüm DEM'lerde pişmanlığı karşılaştır.

    Sadece aynı topoloji ve aynı OD'lerde tanımlıdır. Maksimum pişmanlık Wh
    en küçük aday seçilir; bu gerçek arazide optimum olduğu anlamına GELMEZ.
    """
    if not graflar: raise ValueError('DEM grafı yok')
    sigmalar=sorted(graflar)
    G0=graflar[sigmalar[0]]
    _validate_od(G0,odler)
    edges=set(G0.edges())
    nodes=set(G0.nodes())
    if any(set(g.nodes())!=nodes or set(g.edges())!=edges for g in graflar.values()):
        raise ValueError('DEM grafları aynı topolojiye sahip olmalı')
    sonuc=[]
    for p in profiller:
        if p not in PROFILLER: raise ValueError('Bilinmeyen kütle profili')
        ks=kutle_senaryosu(PROFILLER[p])
        gw={s:tekrar_enerji_grafi(graflar[s],ks.arac) for s in sigmalar}
        motor={s:RotaMotoru(gw[s],arac=ks.arac) for s in sigmalar}
        for label,u,v in odler:
            candidates={}
            optimum={}
            for s in sigmalar:
                res=motor[s].en_ekonomik(u,v)
                if res is None: raise ValueError(f'Optimum yok: {label}, sigma {s}')
                candidates[s]=tuple(res.yol)
                optimum[s]=rota_ozeti(gw[s],candidates[s])['batarya_j']/3600
            scores=[]
            for source_s, route in candidates.items():
                regrets={s:(rota_ozeti(gw[s],route)['batarya_j']/3600-optimum[s]) for s in sigmalar}
                if min(regrets.values()) < -1e-5: raise AssertionError('Optimumdan iyi karşı örnek')
                scores.append((max(0.,max(regrets.values())),sum(max(0.,r) for r in regrets.values())/len(regrets),source_s,route,regrets))
            worst,avg,chosen,path,regrets = min(scores,key=lambda x:(x[0],x[1],x[2]))
            sonuc.append(dict(ilce=ilce,od_etiketi=label,kaynak=str(u),hedef=str(v),
                kutle_profili=p,kutle_kg=ks.kutle_kg,n_dem=len(sigmalar),
                dem_optimumleri_ayri_yol=len({yol_kimligi(q) for q in candidates.values()}),
                en_iyi_en_kotu_pismanlik_wh=worst,
                ortalama_pismanlik_wh=avg,
                aday_kaynak_sigma=chosen,
                aday_yol_kimligi=yol_kimligi(path),
                sigma_pismanlik_wh=';'.join(f'{k}:{regrets[k]:.8f}' for k in sigmalar),
                notu='DEM modeli içi minimax regret; gerçek yüzey doğruluğunu garanti etmez'))
    return sonuc


def faktoriyel_etkilesimler(satirlar):
    """2^3 tasarımında sabit temel yoldaki çiftli ve üçlü farkların hesabı.

    Rota yeniden seçilmez; bu nedenle katsayı etkisinin yol değiştirme etkisiyle
    karışması önlenir. 3 faktörün köşeleri yalnızca deneysel aralığı temsil eder.
    """
    if not satirlar: raise ValueError('Boş faktöriyel sonuç')
    gruplar={}
    for r in satirlar:
        k=(r['ilce'],r['sigma_m'],r['kutle_profili'],r['od_etiketi'],r['kaynak'],r['hedef'])
        if r['senaryo'].startswith('faktor_'):
            gruplar.setdefault(k,{})[r['senaryo'][-3:]]=float(r['sabit_yol_yeni_wh'])
    sonuc=[]
    eksenler=('Crr','tahrik','rejen')
    for (ilce,sigma,profil,etiket,kaynak,hedef),values in gruplar.items():
        if len(values)!=8: raise ValueError(f'Faktöriyel köşe eksik: {etiket}/{profil}')
        if any(x not in values for x in ('000','001','010','011','100','101','110','111')):
            raise ValueError('Faktöriyel kod eksik')
        for a,b in ((0,1),(0,2),(1,2)):
            k=[j for j in range(3) if j not in (a,b)][0]
            fark=0.0
            for other in (0,1):
                def f(x,y):
                    bits=['0','0','0'];bits[a]=str(x);bits[b]=str(y);bits[k]=str(other)
                    return values[''.join(bits)]
                fark+=(f(1,1)-f(1,0)-f(0,1)+f(0,0))/2
            sonuc.append(dict(ilce=ilce,sigma_m=sigma,kutle_profili=profil,od_etiketi=etiket,
                kaynak=kaynak,hedef=hedef,etkilesim=f'{eksenler[a]}_x_{eksenler[b]}',
                sabit_yolda_farklarin_farki_wh=fark))
        triple=(values['111']-values['110']-values['101']-values['011']+
                values['100']+values['010']+values['001']-values['000'])
        sonuc.append(dict(ilce=ilce,sigma_m=sigma,kutle_profili=profil,od_etiketi=etiket,
            kaynak=kaynak,hedef=hedef,etkilesim='Crr_x_tahrik_x_rejen',
            sabit_yolda_farklarin_farki_wh=triple))
    return sonuc
