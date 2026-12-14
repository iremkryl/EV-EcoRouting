"""E1 ana deney: dengeli fakat POPULASYON TEMSILCISI OLMAYAN OD tasarimi.

Bir bazik duzgun rastgele kent O-D orneklemi degildir; bilimsel olarak secilmis
mesafe x |kot farki| x baskin yon kesitleri, her ciftin ileri/geri gezilmesi.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import math
import random
import statistics


def _sirala(u, v):
    return (u, v) if str(u) < str(v) else (v, u)


def _percentil(degerler, p):
    a = sorted(float(x) for x in degerler)
    if not a:
        raise ValueError("Bos deger dizisi")
    k = (len(a) - 1) * p / 100
    i = int(k)
    return a[-1] if i == len(a)-1 else a[i]*(1-(k-i)) + a[i+1]*(k-i)


def _seviye(v, q1, q2):
    return 0 if v < q1 else 1 if v < q2 else 2


def dengeli_od_ornekle(g, izinli, n_od, tohum, min_m=800, havuz_hedef=None):
    """OD ciftlerini ters yonu ile sec; 3 mesafe x 3 |dh| x 2 eksen.

    Notlar:
    - Mesafe/kot kesme noktalarini bagimsiz aday havuzundan belirler.
    - Baslangic/hedef tersligi gercek iki ayri yol sorgusudur.
    - Yonlu grafin SCC duzumlerinde farkli rota/hiz/enerji olabilir.
    - Kota onerileridir; bos kume varsa tasarim raporuna kaydedilir.
    """
    if n_od <= 0 or n_od % 2 or not isinstance(tohum, int) or min_m < 0:
        raise ValueError("n_od pozitif cift sayi, tohum tamsayi, min_m negatif olmayan olmali")
    nodes = sorted(izinli, key=str)
    if len(nodes) < 3:
        raise ValueError("En az 3 dugum gerekir")
    xyz = {}
    for n in nodes:
        d = g.nodes[n]
        x, y, z = float(d['x']), float(d['y']), float(d['yukseklik_m'])
        if not all(map(math.isfinite, (x, y, z))):
            raise ValueError(f"Dugum koordinat/kot verisi gecersiz: {n}")
        xyz[n] = (x, y, z)
    n_cift = n_od // 2
    max_cift = len(nodes) * (len(nodes) - 1)//2
    hedef = min(max_cift, havuz_hedef or max(3000, n_cift*80))
    rng = random.Random(tohum)
    gorulen = set()
    adaylar = []
    deneme = 0
    while len(adaylar) < hedef and deneme < max(hedef*35, 20000):
        deneme += 1
        u,v = _sirala(*rng.sample(nodes, 2))
        if (u,v) in gorulen: continue
        gorulen.add((u,v))
        x1,y1,z1 = xyz[u];x2,y2,z2 = xyz[v]
        d = math.hypot(x2-x1,y2-y1)
        if d < min_m: continue
        dh = abs(z2-z1)
        eksen = 'dogu_bati' if abs(x2-x1) >= abs(y2-y1) else 'kuzey_guney'
        adaylar.append((u,v,d,dh,eksen))
    if len(adaylar) < n_cift:
        raise ValueError(f"Uygun aday sayisi yetersiz: {len(adaylar)} < {n_cift}")
    dq1, dq2 = (_percentil((x[2] for x in adaylar), q) for q in (33.333, 66.667))
    hq1, hq2 = (_percentil((x[3] for x in adaylar), q) for q in (33.333, 66.667))
    gruplar = defaultdict(list)
    for u,v,d,dh,eksen in adaylar:
        anahtar = f"mesafe{_seviye(d,dq1,dq2)}_kot{_seviye(dh,hq1,hq2)}_{eksen}"
        gruplar[anahtar].append((u,v,d,dh))
    for a in gruplar.values(): rng.shuffle(a)
    anahtarlar = sorted(gruplar)
    secilen = []
    while len(secilen) < n_cift:
        ilerledi = False
        for anahtar in anahtarlar:
            if len(secilen) >= n_cift: break
            if gruplar[anahtar]:
                u,v,d,dh = gruplar[anahtar].pop()
                secilen.append((anahtar,u,v,d,dh))
                ilerledi = True
        if not ilerledi: raise RuntimeError("OD secimi bitirilemedi")
    rows = []
    for id,(kat,u,v,d,dh) in enumerate(secilen):
        for yon,s,t in (("ileri",u,v),("donus",v,u)):
            rows.append({
                'cift_grubu': id, 'orneklem_kati':kat, 'yon':yon,
                'kaynak':s,'hedef':t,'kus_ucusu_m':d,
                'baslangic_hedef_kot_farki_m':xyz[t][2]-xyz[s][2]
            })
    tasarim = {
        'secim_turu':'Yapay olarak dengelenmis tabakali, gidiş/dönüş eşli O-D örneklemi; kent popülasyonu temsil etmez',
        'n_od':len(rows), 'n_bagimsiz_cift_grubu':len(secilen),
        'baslangic_hedef_aday_havuz':len(adaylar), 'min_kus_ucusu_m':min_m,
        'mesafe_tertil_esikleri_m':[dq1,dq2], 'mutlak_kot_farki_tertil_esikleri_m':[hq1,hq2],
        'kat_dagilimi_cift':dict(sorted(Counter(x[0] for x in secilen).items())),
        'hedeflenen_kat_sayisi':18,
        'ulasilda_kat_sayisi':len(set(x[0] for x in secilen)),
        'yonler_her_cift_icin':'ileri_ve_donus'
    }
    return rows, tasarim


def onceden_kayitli_oracle_indeksleri(n, adet):
    if n < 0 or adet < 0: raise ValueError("negatif sayi")
    if n == 0 or adet == 0: return set()
    if adet >= n:return set(range(n))
    if adet == 1:return {0}
    return {round(i*(n-1)/(adet-1)) for i in range(adet)}


def main_ozet(satirlar, ana_sigma=30, bootstrap_n=800, bootstrap_tohum=20261215):
    """Tabakali, gidiş-dönüş ciftine bagimli bootstrap (yeterli tekrar varsa).

    Bir tabakada tek bagimsiz cift varsa CI hesaplanmaz; sahte kesinlik
    yaratacak dar araliklar yerine None raporlanir. Aralik kent nufusu
    icin temsilî degildir.
    """
    if not satirlar:raise ValueError('Bos tablo')
    if bootstrap_n < 0: raise ValueError('bootstrap_n negatif olamaz')
    sigma_degerleri = sorted({int(r['sigma_m']) for r in satirlar})
    if ana_sigma not in sigma_degerleri: raise ValueError('Ana sigma CSV icinde yok')
    ana = [r for r in satirlar if r['sigma_m'] == ana_sigma]
    gruplar=defaultdict(list)
    for r in ana:gruplar[r['cift_grubu']].append(r)
    if any(len(v)!=2 for v in gruplar.values()):raise ValueError('Her OD grubu iki yon icermeli')
    ana_grup_degerleri={g:[float(x['tasarruf_wh']) for x in rows] for g,rows in gruplar.items()}
    tabaka_gruplar=defaultdict(list)
    for g,rows in gruplar.items():
        if len(set(r['orneklem_kati'] for r in rows))!=1:raise ValueError('Ayni ciftin tabakasi farkli')
        tabaka_gruplar[rows[0]['orneklem_kati']].append(g)
    # Her tabaka yalnızca tek bağımsız gidiş-dönüş çiftinden oluşuyorsa,
    # tabaka içi yeniden örnekleme o çifti zorunlu olarak tekrar seçer.
    # Böyle bir bootstrap *yanlış biçimde sıfır genişlikli güven aralığı* verir.
    tabaka_grup_sayilari = {kat: len(ids) for kat, ids in sorted(tabaka_gruplar.items())}
    bootstrap_uygun = all(n >= 2 for n in tabaka_grup_sayilari.values())
    if not bootstrap_n:
        bootstrap_durumu = 'devre_disi'
    elif not bootstrap_uygun:
        bootstrap_durumu = 'hesaplanamadi_tek_gruplu_tabaka'
    else:
        bootstrap_durumu = 'hesaplandi_tabakali_cift_bootstrap'

    med_samples=[]
    if bootstrap_durumu == 'hesaplandi_tabakali_cift_bootstrap':
        rng=random.Random(bootstrap_tohum)
        for _ in range(bootstrap_n):
            vals=[]
            for kat,ids in sorted(tabaka_gruplar.items()):
                for _ in range(len(ids)):
                    vals.extend(ana_grup_degerleri[rng.choice(ids)])
            med_samples.append(statistics.median(vals))
    per_sigma={}
    for s in sigma_degerleri:
        rows=[r for r in satirlar if r['sigma_m']==s]
        if len(rows)!=len(ana):raise ValueError('Sigma varyantlarinda OD sayisi esit degil')
        vals=[float(r['tasarruf_wh']) for r in rows]
        flat=[float(r['duz_dunya_tasarruf_wh']) for r in rows]
        times=[float(r['eko_ek_sure_dk']) for r in rows]
        per_sigma[str(s)]={
            'n_od':len(rows),'tasarruf_medyan_wh':statistics.median(vals),
            'tasarruf_ortalama_wh':statistics.mean(vals),
            'tasarruf_p90_wh':_percentil(vals,90),
            'duz_dunya_tasarruf_medyan_wh':statistics.median(flat),
            'ek_sure_medyan_dk':statistics.median(times),
            'ek_sure_p90_dk':_percentil(times,90),
            'hizli_eko_ayni_sayi':sum(int(r['hizli_eko_ayni']) for r in rows),
            'negatif_net_enerji_od_sayi':sum(int(r['negatif_net_enerji']) for r in rows),
            'kosullu_yuzde_gecerli_od_sayi':sum(r['tasarruf_yuzde_kosullu'] not in (None,'') for r in rows)
        }
    sigma_yollar=defaultdict(dict)
    for r in satirlar:
        key=(r['kaynak'],r['hedef'])
        if r['sigma_m'] in sigma_yollar[key]:raise ValueError('Tekrarlanan OD-sigma')
        sigma_yollar[key][r['sigma_m']]=r['eko_yol_ozet_hash']
    if any(set(v)!=set(sigma_degerleri) for v in sigma_yollar.values()):
        raise ValueError('Bazi sigma varyantlarinda OD eksik')
    return {
        'ana_sigma_m':ana_sigma,
        'n_bagimsiz_cift':len(gruplar),
        'n_od':len(ana),
        'n_sigma':len(sigma_degerleri),
        'ana_sigma_medyan_tasarruf_bootstrap_yuzde95_wh':
            [_percentil(med_samples,2.5),_percentil(med_samples,97.5)] if med_samples else None,
        'bootstrap_taban_birimi':'gidiş-dönüş çift grubu',
        'bootstrap_tekrar':bootstrap_n,
        'bootstrap_etkin_tekrar':len(med_samples),
        'bootstrap_durumu':bootstrap_durumu,
        'bootstrap_tabaka_grup_sayilari':tabaka_grup_sayilari,
        'bootstrap_notu':(
            'Tabakaların en az birinde yalnızca tek bağımsız çift var; tabakalı bootstrap güven aralığı hesaplanmadı.'
            if bootstrap_durumu == 'hesaplanamadi_tek_gruplu_tabaka' else
            'Tabakalı ve çift-kümeli bootstrap; şehir yolculuklarını temsil eden güven aralığı değildir.'
            if bootstrap_durumu == 'hesaplandi_tabakali_cift_bootstrap' else
            'Bootstrap istenmedi.'
        ),
        'varyantlar_arasi_eko_yolu_degisen_od_sayi':sum(len(set(v.values()))>1 for v in sigma_yollar.values()),
        'sigma_ozetleri':per_sigma,
        'uyari':('Keşifsel, kasıtlı dengelenmiş O-D örneklemi. Bootstrap aralığı İstanbul nüfusunu temsil etmez. '
                 'SoC/doyum/şarj ve trafik modellenmez; tasarruflar gerçek ölçüm değildir. '
                 'Düz-dünya medyanlarının farkı eğimin nedensel katkısı değildir.')
    }
