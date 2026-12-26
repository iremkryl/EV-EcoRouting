"""Tek SoC formu: hız, kavşak ve batarya modeli aynı graf üzerinde.

Gerçek trafik/üretici enerjisi/şarj müsaitliği garantisi verilmez.
"""
from __future__ import annotations

from pathlib import Path
from collections import Counter
from evroute.arac_profilleri import profil_getir
from evroute.p2_4_entegrasyon import (KAPASITELER, PROFIL_KODLARI, TRAFIK, arac_olustur,
    trafik_senaryosu_grafi, senaryo_grafi_od, istasyon_eslestir)
from evroute.p2_5_sarj_karar import sentetik_demo_istasyonu, sarj_ve_direkt_karsilastir
from evroute.p2_9_karsilastirma import uc_hedef_stres_karsilastir
from evroute.bitirme_soc_karar import karar_ozeti
from evroute.soc_simulasyon import yol_soc_kontrolu
from evroute.kavsak_modeli import dur_kalk_senaryosu_grafi, rota_kavsak_ozeti


ARAC_ADLARI = {
    'referans': 'Örnek elektrikli araç',
    'tesla': 'Tesla Model Y RWD',
    'togg': 'Togg T10X V2 (2025 AB)',
}
TRAFIK_ADLARI = {
    'serbest': 'Yol boş (temel hız)',
    'orta': 'Orta yoğunluk (varsayım)',
    'yogun': 'Yoğun trafik (varsayım)',
}


def arac_etiketi(kod):
    kutle=arac_olustur(kod,KAPASITELER[kod][0]).kutle_kg
    return f'{ARAC_ADLARI[kod]} · {kutle:.0f} kg'


def osm_aday_ozeti(adaylar, plan):
    """Filtrelenmiş veri ile gerçekten bulunamayan rota ayrımını göster."""
    say=Counter(a.durum for a in adaylar)
    uygun=say.pop('OSM_ADAYI_DOGRULANMAMIS',0)
    etiket={'ERISIM_DOGRULANMADI':'erişim doğrulanmadı',
            'CCS2_DOGRULANMADI':'CCS2 bilgisi yetersiz',
            'GUCU_BILINMIYOR':'güç bilinmiyor',
            'YOLDAN_UZAK':'yol ağından uzak',
            'GECERSIZ_KONUM':'geçersiz konum'}
    sonuc=f'OSM: {len(adaylar)} kayıt, {uygun} filtreyi geçen aday.'
    if say:
        sonuc+=' Elenme: '+', '.join(f'{etiket.get(k,k)} ({v})' for k,v in sorted(say.items()))+'.'
    if uygun and not plan.get('secim'):
        if not plan['istasyon_sayisi']:
            sonuc+=' Bu güzergâhta ara durak adayı yok.'
        elif not plan['denenen_hedef_sayisi']:
            sonuc+=' İncelenen adaylarda rezervli erişim veya şarj hedefi bulunamadı.'
        else:
            sonuc+=' İncelenen şarj hedeflerinde iki bacaklı uygun rota bulunamadı.'
    elif not uygun:
        sonuc+=' Bu, ilçede şarj istasyonu bulunmadığı anlamına gelmez.'
    return sonuc


def trafik_anlatimi(trafik: str) -> str:
    if trafik not in TRAFIK:
        raise ValueError('Geçersiz trafik düzeyi')
    oran = TRAFIK[trafik]
    if trafik == 'serbest':
        return 'Yolun temel tahmini hızı kullanılır.'
    return (f'Ana yollarda hızın %{100*oran["ana"]:.0f}’i, diğer yollarda '
            f'%{100*oran["yerel"]:.0f}’i kullanılır.')


def rota_secim_satirlari(ana: dict, hizli: dict, sarj: dict | None = None) -> list[dict]:
    """Boş, limitli veya eksik sonuçları başarılı yol gibi sunmaz."""
    opt = ana['soc_opt']
    fast = next((x for x in hizli['sonuclar'] if x['sapma_yuzde'] == 0), None)
    if fast is None:
        raise ValueError('En hızlı SoC raporu nominal sonucu içermiyor')
    rows = []
    for name,ok,time,arrival in (
        ('En ekonomik', opt['durum'], opt.get('sure_dk'), opt.get('varis_soc_yuzde')),
        ('En hızlı',fast['hizli_durum'],fast.get('hizli_dk'),fast.get('hizli_varis_soc')),
    ):
        label = ('Uygun' if ok == 'UYGUN' else
                 'Hesaplama sınırı' if ok == 'LIMIT_ASILDI' else 'Uygun rota bulunamadı')
        rows.append({'Seçenek':name, 'Sonuç':label,
                     'Süre (dk)':round(float(time),2) if ok == 'UYGUN' else None,
                     'Varış pili (%)':round(float(arrival),2) if ok == 'UYGUN' else None})
    if sarj is not None:
        sec = sarj.get('secim')
        rows.append({'Seçenek':'Şarj duraklı aday',
                     'Sonuç':'Doğrulanmamış aday' if sec else 'Aday yok',
                     'Süre (dk)':round(float(sec['toplam_dakika']),2) if sec else None,
                     'Varış pili (%)':round(float(sec['hedefe_varis_soc']),2) if sec else None})
    return rows


def rota_hizlari_dogrula(G, H, trafik: str, arac=None) -> dict:
    """Kenar hız/süre/enerji tutarlılığının veri girişinden bağımsız özeti."""
    import math
    from evroute.enerji_modeli import kenar_enerjisi
    from evroute.p2_4_entegrasyon import _ana_yol
    if not G.number_of_edges() or G.number_of_edges() != H.number_of_edges():
        raise ValueError('Karşılaştırılabilir yol kenarları yok')
    carp = TRAFIK[trafik]
    checked=0
    for u,v,d in G.edges(data=True):
        a=H[u][v]
        klass='ana' if _ana_yol(d.get('highway')) else 'yerel'
        expected=float(d.get('p24_baslangic_hizi_kmh',d['hiz_kmh']))*carp[klass]
        if not math.isclose(float(a['hiz_kmh']),expected,rel_tol=1e-9,abs_tol=1e-9):
            raise AssertionError(f'{u}->{v} trafik hız katsayısı yanlış')
        # Fizik motoru kenar süresinde yatay uzunluk yerine eğimli yol
        # uzunluğunu kullanır: hypot(L, dh) / v. Yatay L/v testi eğimli
        # gerçek yol ağında yanlış alarm veriyordu (sentetik dh=0'da gizliydi).
        L=float(d['uzunluk_m']); dh=float(d['dh_m'])
        exptime=math.hypot(L,dh)/(expected/3.6)
        actual_time=float(a['sure_s'])
        if not math.isclose(actual_time,exptime,rel_tol=1e-9,abs_tol=1e-8):
            raise AssertionError(
                f'{u}->{v} trafik süre hesabı yanlış: '
                f'gerçek={actual_time:.10g} sn, beklenen={exptime:.10g} sn, '
                f'L={L:.5g} m, dh={dh:.5g} m, hız={expected:.5g} km/sa')
        if arac is not None:
            expected_j=kenar_enerjisi(float(d['uzunluk_m']),float(d['dh_m']),
                                      expected/3.6,arac).batarya_j
            if not math.isclose(float(a['batarya_j']),expected_j,
                                rel_tol=1e-9,abs_tol=1e-7):
                raise AssertionError(f'{u}->{v} trafik enerji hesabı yanlış')
        checked+=1
    return {'dogrulanan_kenar':checked,'trafik':trafik,'anlatim':trafik_anlatimi(trafik)}


def kolay_soc_panel(*, ad, sigma, kaynak, hedef, root, graf_yukle,
                     baslangic_adi, varis_adi,
                     geometri_al, st_folium):
    """Bir form, bir sonuç tablosu, bir harita; teknik arşiv burada gösterilmez."""
    import streamlit as st
    import pandas as pd
    import folium
    import hashlib
    from evroute.pilot_servis import geometri_yolu

    st.subheader('🔋 Bataryam yolculuğa yeter mi?')
    st.caption(f'{baslangic_adi} → {varis_adi} · Araç, trafik ve batarya seçimine göre hesaplanır.')

    csv_path=Path(root)/'data'/'charging'/f'{ad}_osm_sarj.csv'
    if not csv_path.is_file():
        st.caption('OSM şarj listesi yok; şarjsız hesaplama kullanılabilir.')
    # Araç değiştiğinde kapasite seçenekleri anında güncellensin; hesap
    # yalnızca formun gönderilmesiyle başlar.
    c1,c2,c3=st.columns(3)
    with c1:
        arac_kodu=st.selectbox('Araç / kütle',tuple(ARAC_ADLARI),
            format_func=arac_etiketi,key='kolay_arac')
    with c2:
        kapasite=st.selectbox('Kullanılabilir batarya (kWh)',KAPASITELER[arac_kodu],
            format_func=lambda k:f'{k:g} kWh',key=f'kolay_kapasite_{arac_kodu}',
            help='Deneysel kullanılabilir kapasite; katalogdaki brüt kapasite değildir.')
    with c3:
        trafik=st.selectbox('Trafik senaryosu',tuple(TRAFIK_ADLARI),
            format_func=lambda x:TRAFIK_ADLARI[x],key='kolay_trafik')
    profil=profil_getir(PROFIL_KODLARI[arac_kodu])
    if arac_kodu=='referans':
        st.caption('Referans kütle ve batarya: proje varsayımı.')
    else:
        st.caption(f'Kütle: [üretici kataloğu]({profil.kaynak}) · Batarya ve diğer fizik katsayıları: deneysel.')
    with st.form('kolay_soc_form',clear_on_submit=False):
        c3,c4=st.columns(2)
        with c3:
            soc=st.slider('Şu anki batarya (%)',0.,100.,25.,.1,key='kolay_soc')
        with c4:
            rezerv=st.slider('Minimum batarya (%)',0.,30.,20.,1.,key='kolay_rezerv',
                             help='Yol boyunca korunacak batarya seviyesi.')
        etkin=st.checkbox('Kavşak beklemesi ve dur-kalkı hesaba kat',value=True,
                          key='kolay_kavsak',help='Tahmini kavşak kaybı; ölçülmüş ışık süresi değil.')
        istasyon_tur=st.selectbox('Şarj seçeneği',(
            'Gerekirse OSM şarj adayı','Yalnız şarjsız rota','Örnek şarj noktası (varsayım)'),
            key='kolay_istasyon_modu',
            help='OSM: erişim, CCS2, güç ve yola yakınlık filtresi. Örnek: ekonomik yolun orta düğümünde varsayımsal 75 kW durak.')
        st.caption('Deneysel tüketim ve trafik modelidir. Simülasyon olduğu unutulmamalıdır.')
        submit=st.form_submit_button('⚡ Rotamı hesapla',type='primary',use_container_width=True)

    imza=('final_v1',ad,sigma,kaynak,hedef,arac_kodu,kapasite,trafik,soc,rezerv,
          etkin,istasyon_tur)
    if submit:
        st.session_state.pop('kolay_sonuc',None)
        if soc<rezerv:
            st.error('Başlangıç bataryası minimum seviyeden düşük.')
        else:
            try:
                with st.spinner('Uygun yollar aranıyor…'):
                    arac=arac_olustur(arac_kodu,kapasite)
                    senaryo_key=(ad,sigma,arac_kodu,kapasite,trafik,etkin)
                    once=st.session_state.get('kolay_graf_motor')
                    if once is not None and once[0]==senaryo_key:
                        _,H,motor=once
                    else:
                        # Tek senaryo tutulur; büyük İstanbul kopyalarını biriktirme.
                        st.session_state.pop('kolay_graf_motor',None)
                        del once
                        H=dur_kalk_senaryosu_grafi(graf_yukle(ad,sigma),arac,trafik,etkin=etkin)
                        from evroute.hizli_rota_motoru import HizliRotaMotoru
                        motor=HizliRotaMotoru(H,arac) if ad=='istanbul' else None
                        st.session_state['kolay_graf_motor']=(senaryo_key,H,motor)
                    ana=senaryo_grafi_od(H,kaynak,hedef,arac,soc,rezerv,motor=motor)
                    if ana['durum']!='TAMAMLANDI':
                        raise ValueError('Başlangıç ve hedef arasında yönlü yol bulunamadı.')
                    fast=uc_hedef_stres_karsilastir(H,kaynak,hedef,
                        kapasite_kwh=kapasite,baslangic_soc=soc,rezerv_soc=rezerv,
                        kutle_kg=arac.kutle_kg,sapmalar=(0.,),enerji_nominal=ana['soc_opt'])
                    plan=None
                    sarj_notu=''
                    demo=istasyon_tur.startswith('Örnek')
                    oto=istasyon_tur.startswith('Gerekirse') and ana['soc_opt']['durum']!='UYGUN'
                    if demo or oto:
                        if demo:
                            fake=sentetik_demo_istasyonu(H,ana['eko']['yol'])
                            istasyonlar=(fake,) if fake else ()
                        elif csv_path.is_file():
                            istasyonlar=istasyon_eslestir(H,csv_path.read_text(encoding='utf-8-sig'))
                        else:
                            istasyonlar=()
                            sarj_notu='Bu bölgede kayıtlı OSM şarj listesi yok.'
                        if not sarj_notu:
                            # En hızlı SoC yolu da karşılaştırma adaylarına dahil edilir.
                            nom=fast['sonuclar'][0]
                            direkt=(
                                {'tur':'hizli','uygun':ana['hizli']['uygun'],
                                 'yol':ana['hizli']['yol'],'varis_soc_yuzde':ana['hizli']['varis_soc']},
                                {'tur':'eko','uygun':ana['eko']['uygun'],
                                 'yol':ana['eko']['yol'],'varis_soc_yuzde':ana['eko']['varis_soc']},
                                {'tur':'soc_hizli','uygun':nom['hizli_durum']=='UYGUN',
                                 'yol':fast['hizli_yollar'].get(0.,()),
                                 'varis_soc_yuzde':nom.get('hizli_varis_soc')})
                            plan=sarj_ve_direkt_karsilastir(H,kaynak,hedef,
                                kapasite_kwh=kapasite,soc=soc,rezerv=rezerv,
                                kutle_kg=arac.kutle_kg,istasyonlar=istasyonlar,
                                baz_yol=ana['eko']['yol'],model='kademeli',
                                on_hesaplanmis_soc=ana['soc_opt'],direkt_alternatifler=direkt)
                            if oto and not demo:
                                sarj_notu=osm_aday_ozeti(istasyonlar,plan)
                            elif demo and not fake:
                                sarj_notu='Örnek durak için yol üzerinde ara düğüm yok.'
                    ozet=karar_ozeti(ana,fast,plan)
                    opt=ana['soc_opt']
                    yollar={}
                    if opt['durum']=='UYGUN':
                        yollar['En ekonomik']=opt['yol']
                    if fast['sonuclar'][0]['hizli_durum']=='UYGUN':
                        yollar['En hızlı']=fast['hizli_yollar'][0.]
                    if plan and plan.get('secim'):
                        sec=plan['secim']
                        yollar['Şarj öncesi']=sec['rota1']
                        yollar['Şarj sonrası']=sec['rota2']
                    detay={name:rota_kavsak_ozeti(H,yol) for name,yol in yollar.items()}
                    st.session_state['kolay_sonuc']=(imza,ana,fast,plan,ozet,detay,sarj_notu)
            except Exception as exc:
                st.error('Rota hesabı tamamlanamadı: '+str(exc))

    kayit=st.session_state.get('kolay_sonuc')
    if not kayit:
        st.caption('Rotamı hesapla düğmesine bas.')
        return
    if kayit[0]!=imza:
        st.info('Ayarlar değişti. Tekrar hesapla.')
        return
    _,ana,fast,plan,ozet,detay,sarj_notu=kayit
    opt=ana['soc_opt']
    first=fast['sonuclar'][0]
    if opt['durum']=='UYGUN':
        st.success('Modelde şarjsız rota uygun.')
    elif plan and plan.get('secim'):
        st.warning('Şarjsız uygun rota bulunamadı. Doğrulanmamış şarj adayı var.')
    elif opt['durum']=='LIMIT_ASILDI' or first['hizli_durum']=='LIMIT_ASILDI':
        st.warning('Arama sınırı aşıldı. Uygunluk kesinleşmedi.')
    else:
        st.warning('Bu koşullarda rezervi koruyan uygun rota bulunamadı.')
    if opt['durum']!='UYGUN':
        st.caption(f'Rezerv üstü başlangıç enerjisi: {(soc-rezerv)*kapasite*10:.0f} Wh.')
    if first['hizli_durum']=='LIMIT_ASILDI' and opt['durum']=='UYGUN':
        st.warning('En hızlı rota araması tamamlanamadı.')
    if sarj_notu.startswith('OSM:'):
        st.info('OSM adayları incelendi.' if plan and plan.get('secim') else
                'İncelenen OSM adaylarıyla uygun şarj rotası bulunamadı.')
    elif sarj_notu:
        st.info(sarj_notu)
    rows=rota_secim_satirlari(ana,fast,plan)
    for i,row in enumerate(rows[:2]):
        if row['Sonuç']=='Uygun':
            varis=opt['varis_soc_yuzde'] if i==0 else first['hizli_varis_soc']
            row['Net pil kullanımı (Wh)']=round((soc-varis)*kapasite*10,1)
            minimum=opt.get('en_dusuk_soc_yuzde') if i==0 else first.get('hizli_min_soc')
            row['En düşük pil (%)']=round(minimum,2) if minimum is not None else None
    # Gosterim katmani: hesaplanan sayilar ve eksik degerlerin anlamlari degismez.
    tablo = pd.DataFrame(rows)
    for kolon in tablo.columns[2:]:
        tablo[kolon] = tablo[kolon].map(lambda x: f'{x:g}' if pd.notna(x) else '—')
    st.dataframe(tablo,hide_index=True,use_container_width=True)
    if any(x is not None and x<50 for x in
           (opt.get('rezerv_marji_wh'),first.get('hizli_marj_wh'))):
        st.warning('Rezerv sınırına yakın; küçük tüketim farkları sonucu değiştirebilir.')
    if plan and plan.get('secim'):
        sec=plan['secim']
        st.caption(f"Şarj: {sec['sarj_dakika']:.1f} dk · İstasyona varış: "
                   f"%{sec['istasyona_varis_soc']:.1f} · Şarj sonrası: %{sec['sarj_hedef_soc']:.1f}")
        if istasyon_tur.startswith('Örnek'):
            st.warning('Örnek durak: orta düğüm, 75 kW varsayımı. Gerçek istasyon değil.')
        else:
            st.warning('OSM adayı: erişim, soket ve müsaitlik doğrulanmamış.')
    # Uygun yolları çiz; aynı rotayı iki kez gösterme.
    paths=[]
    if opt['durum']=='UYGUN':
        paths.append((opt['yol'],'green','En ekonomik'))
    if first['hizli_durum']=='UYGUN':
        pp=fast['hizli_yollar'].get(0.)
        if pp and (not paths or tuple(pp)!=tuple(paths[0][0])):
            paths.append((pp,'red','En hızlı'))
        elif pp and paths:
            paths[0]=(paths[0][0],'green','En ekonomik ve en hızlı')
    if plan and plan.get('secim'):
        sec=plan['secim']
        paths.extend([(sec['rota1'],'orange','Şarj öncesi'),
                      (sec['rota2'],'blue','Şarj sonrası')])
    if paths:
        try:
            G=graf_yukle(ad,sigma)
            coords=[float(G.nodes[kaynak]['enlem']),float(G.nodes[kaynak]['boylam'])]
            geo=geometri_al(ad)
            if geo is None:
                st.caption('Hızlı çizim; rota maliyeti değişmez.')
            m=folium.Map(location=coords,zoom_start=12,tiles='OpenStreetMap')
            bounds=[]
            for p,color,ad_p in paths:
                if p:
                    pts=geometri_yolu(G,p,geo)
                    folium.PolyLine(pts,color=color,weight=5,tooltip=ad_p).add_to(m)
                    bounds.extend(pts)
            folium.Marker(coords,tooltip='Başlangıç',icon=folium.Icon(color='green')).add_to(m)
            end=[float(G.nodes[hedef]['enlem']),float(G.nodes[hedef]['boylam'])]
            folium.Marker(end,tooltip='Varış',icon=folium.Icon(color='red')).add_to(m)
            if plan and plan.get('secim'):
                n=plan['secim']['istasyon_dugumu']
                pt=[float(G.nodes[n]['enlem']),float(G.nodes[n]['boylam'])]
                folium.Marker(pt,tooltip='Şarj adayı',icon=folium.Icon(color='orange',icon='flash')).add_to(m)
            if bounds:
                m.fit_bounds(bounds)
            st_folium(m,height=390,returned_objects=[],key='kolay_soc_map_'+
                      hashlib.sha256(repr(imza).encode()).hexdigest()[:12])
            st.caption(' · '.join(name for _,_,name in paths))
        except Exception as exc:
            st.warning('Harita çizilemedi; rota sonuçları hesaplandı: '+str(exc))
    with st.expander('Hesaplama ayrıntıları'):
        if sarj_notu.startswith('OSM:'):
            st.caption(sarj_notu)
        st.caption(trafik_anlatimi(trafik))
        if etkin and detay:
            st.dataframe(pd.DataFrame([
                {'Rota':name,'Olası kavşak':d['olasi_kavsak'],
                 'Tahmini bekleme (dk)':round(d['bekleme_dk'],2),
                 'Ek enerji (Wh)':round(d['ek_enerji_wh'],1)}
                for name,d in detay.items()]),hide_index=True,use_container_width=True)
        st.caption('Kavşak ve bekleme tahminidir. SoC yol düğümlerinde kontrol edilir.')
