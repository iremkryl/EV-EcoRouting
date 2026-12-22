"""EV-EcoRouting Streamlit v0.9.0 — sadeleştirilmiş bitirme SoC pilotu.

P3.0 araştırma sürümü (pilot v0.6.0) yalnız --teknik-arsiv ile ayrı çalışma modunda korunur.
Eski test etiketleri: 🔋 Araç–SoC–trafik; SoC kısıtlı en hızlı rota.

Başlat: python -m streamlit run scripts/pilot_uygulama.py
Mevcut graf/pickle/enerji motoru değiştirilmez; Model A ve L1 varsayımsaldır.
"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))

import altair as alt
import pandas as pd
import folium
import streamlit as st
from streamlit_folium import st_folium

from evroute.kenar_profili import ham_geometri_indeksi
from evroute.istanbul_kapsam import veri_hazir, sigma_secenekleri, konum_cifti, sehir_ornekleri, konum_esle
from evroute.hizli_rota_motoru import HizliRotaMotoru
from evroute.hizli_dengeli import hizli_dengeli_rota
from evroute.rota_motoru import RotaMotoru
from evroute.pilot_yon_secimi import ters_ornek_indeksi
from evroute.pilot_servis import (ADLAR, SIGMALAR, DugumIndeksi,
    ana_bilesen_dugumleri, graf_ac, ornek_odler, rota_hesapla, oracle_dogrula)
from evroute.pilot_gorseller import (
    ROTA_RENKLERI, rota_sirasi, dem_aralik_ozeti, dem_satirlari,
    karsilastirma_ozeti, karsilastirma_satirlari, profil_satirlari,
    harita_ciz, od_etiketleri, odak_rota_kodu, secili_rota_ozeti, rota_dugum_satirlari,
    sade_nokta_adi)

st.set_page_config(page_title='EV-EcoRouting | İstanbul v0.12.2', page_icon='⚡', layout='wide')

@st.cache_resource(show_spinner='Enerji grafları yükleniyor…')
def yukle(ad: str, sigma: int):
    return graf_ac(ROOT / 'data' / 'processed' / f'{ad}_enerji_dem{sigma}.pkl')

@st.cache_resource(show_spinner='OSM yol geometrileri yükleniyor…')
def geometri_indeksi(ad: str):
    return ham_geometri_indeksi(ROOT / 'data' / 'raw' / f'{ad}_yol_agi.graphml')

@st.cache_resource(show_spinner=False)
def scc_ve_indeks(ad: str):
    G = yukle(ad, 30 if ad=='istanbul' else 0)
    scc = ana_bilesen_dugumleri(G)
    return scc, DugumIndeksi.olustur(G, None if ad=='istanbul' else scc)

@st.cache_resource(show_spinner=False)
def hazir_senaryolar(ad):
    G=yukle(ad,30 if ad=='istanbul' else 0)
    scc,_=scc_ve_indeks(ad)
    if ad=='istanbul':
        examples=sehir_ornekleri(DugumIndeksi.olustur(G,scc))
        return examples or ornek_odler(G,scc)
    return ornek_odler(G,scc)

@st.cache_resource(show_spinner=False)
def hazir_rota_motoru(ad,sigma):
    return (HizliRotaMotoru if ad=='istanbul' else RotaMotoru)(yukle(ad,sigma))

@st.cache_data(show_spinner=False, max_entries=100)
def hesapla(ad: str, sigma: int, s, t, geometri: bool):
    """Harita görünürlüğü ve grafik seçimlerinde A* hesaplarını tekrarlama."""
    G = yukle(ad, sigma)
    idx = geometri_indeksi(ad) if geometri else None
    return rota_hesapla(G, s, t, idx,motor=hazir_rota_motoru(ad,sigma))

@st.cache_data(show_spinner=False,max_entries=30)
def oracle_hesapla(ad: str, sigma: int, s, t, yol: tuple, tam=True):
    from evroute.algoritma_karsilastirma import enerji_algoritmalarini_karsilastir
    return enerji_algoritmalarini_karsilastir(yukle(ad, sigma), s, t, ekrandaki_yol=yol,bellman_ford_dahil=tam)


@st.cache_data(show_spinner=False, max_entries=40)
def dengeli_hesapla(ad: str, sigma: int, s, t, geometri=True):
    idx=geometri_indeksi(ad) if geometri else None
    if ad=='istanbul':
        return hizli_dengeli_rota(yukle(ad,sigma),s,t,hazir_rota_motoru(ad,sigma),idx,
                                 temel=hesapla(ad,sigma,s,t,geometri)['rotalar'])
    from evroute.pilot_dengeli import dengeli_rota_hesapla
    return dengeli_rota_hesapla(
        yukle(ad, sigma), s, t, idx,
        en_fazla_etiket=25_000, zaman_siniri_s=30.0)


def profil_grafigi(sonuc, tur: str):
    veri = pd.DataFrame(profil_satirlari(sonuc, tur))
    alan = 'Yükseklik (m)' if tur == 'yukseklik' else 'Kümülatif net enerji (Wh)'
    kodlar = rota_sirasi(sonuc)
    secenek = [ADLAR[k] for k in kodlar]
    renkler = [ROTA_RENKLERI[k] for k in kodlar]
    cizgiler = [[7,4] if k=='kisa' else ([4,3] if k=='denge' else [1,0]) for k in kodlar]
    return (alt.Chart(veri).mark_line(strokeWidth=2.6, interpolate='linear').encode(
        x=alt.X('Mesafe (km):Q', title='Güzergâh boyunca mesafe (km)'),
        y=alt.Y('Değer:Q', title=alan, scale=alt.Scale(zero=False)),
        color=alt.Color('Rota:N', scale=alt.Scale(domain=secenek, range=renkler),
                        legend=alt.Legend(orient='top', title=None)),
        strokeDash=alt.StrokeDash('Rota:N',
            scale=alt.Scale(domain=secenek, range=cizgiler),legend=None),
        tooltip=[alt.Tooltip('Rota:N'), alt.Tooltip('Mesafe (km):Q',format='.2f'),
                 alt.Tooltip('Değer:Q',title=alan,format='.1f')]
    ).properties(height=265))

st.title('⚡ EV-EcoRouting | Elektrikli araç rota karşılaştırması')
# Yalnızca yerel grafı ve OSM yol geometrisi bulunan ilçeler listelenir.
pilot_ilceler=('uskudar','kadikoy','besiktas','kartal')
uygun_ilceler=[x for x in ('istanbul',*pilot_ilceler) if veri_hazir(ROOT,x)]
if 'istanbul' not in uygun_ilceler:
    st.info('İstanbul ağı henüz hazır değil. Dört pilot ilçe kullanılabilir. Şehir hazırlığı: scripts/p3_4_istanbul_veri_kabul.py --hazirla')
if not uygun_ilceler:
    st.error('Pilot yol ağı verileri bulunamadı. Önce veri dosyalarını hazırlayın.')
    st.stop()
def ilce_degisti():
    for k in ('pilot_son_secim','pilot_son_etiketler','pilot_son_oracle','p24_rapor','kolay_sonuc','kolay_graf_motor'):
        st.session_state.pop(k,None)
    st.session_state['pilot_ters_yon']=False
    st.session_state.pop('pilot_ornek_senaryo',None)
ad = st.sidebar.selectbox('Çalışma bölgesi', uygun_ilceler,
        help='Pilot ilçe veya tüm İstanbul yol ağı seçilebilir.',
        format_func=lambda x:{'istanbul':'Tüm İstanbul','uskudar':'Üsküdar','kadikoy':'Kadıköy',
                        'besiktas':'Beşiktaş','kartal':'Kartal'}[x],
        key='pilot_ilce',on_change=ilce_degisti)
st.caption(f'{ad.title()} · OpenStreetMap yol ağı · Copernicus GLO-30 · '
           'Ana rota paneli L1 referans araç; araç/SoC senaryoları ayrı sekmede')

try:
    scc, idx = scc_ve_indeks(ad)
    G0 = yukle(ad, 30 if ad=='istanbul' else 0)
    examples = hazir_senaryolar(ad)
except Exception as exc:
    st.error(f'Gerekli pilot graf dosyaları yüklenemedi: {exc}')
    st.code('python scripts\\gercek_enerji_grafi_olustur.py --ad uskudar')
    st.stop()

konum_alani=st.container()
with st.sidebar:
    st.header('Güzergâh')
    def yon_sifirla():
        st.session_state['pilot_ters_yon'] = False
        st.session_state.pop('pilot_son_oracle', None)

    def yon_degistir():
        # Callback, sayfa yeniden çizilmeden önce çalışır. Eski rotayı
        # geçersiz kılıp ters yönde yeni hesaplamayı başlatır.
        # Hazır senaryonun ters eşi varsa menüyü de onunla senkronize et.
        # Serbest koordinat seçiminde veya ters eş yoksa eski tersleme çalışır.
        secili = st.session_state.get('pilot_ornek_senaryo')
        ters_indeks = None
        if 'examples' in globals() and not st.session_state.get('pilot_serbest_secim'):
            ters_indeks = ters_ornek_indeksi(examples, secili)
        if ters_indeks is not None:
            st.session_state['pilot_ornek_senaryo'] = ters_indeks
            st.session_state['pilot_ters_yon'] = False
        else:
            st.session_state['pilot_ters_yon'] = not st.session_state.get('pilot_ters_yon', False)
        st.session_state['pilot_yon_hesapla'] = True
        for anahtar in ('pilot_son_secim', 'pilot_son_etiketler', 'pilot_son_oracle'):
            st.session_state.pop(anahtar, None)

    mod=st.radio('Konum seçimi',('Hazır güzergâh','Haritadan seç','Koordinat gir'),
                 key='pilot_konum_modu',on_change=yon_sifirla)
    serbest=mod!='Hazır güzergâh'
    st.session_state['pilot_serbest_secim']=serbest
    sec=None
    if not serbest and examples:
        sec=st.selectbox('Hazır güzergâh',range(len(examples)),format_func=lambda i:examples[i][0],
                         key='pilot_ornek_senaryo',on_change=yon_sifirla)
    if serbest:
        if mod=='Haritadan seç':
            rol=st.radio('Haritada işaretle',('Başlangıç','Hedef'),key=f'konum_rol_{ad}')
            nokta_key=f'konum_noktalar_{ad}'
            surum_key=f'konum_surum_{ad}'
            if st.button('Noktaları temizle',key=f'konum_temizle_{ad}'):
                st.session_state.pop(nokta_key,None)
                st.session_state[surum_key]=st.session_state.get(surum_key,0)+1
                yon_sifirla()
            noktalar=dict(st.session_state.get(nokta_key,{}))
            with konum_alani:
                st.subheader('Başlangıç ve hedef konumunu seç')
                st.caption('Sol panelden Başlangıç veya Hedef seç, ardından haritada istediğin noktaya tıkla.')
                merkez=[41.035,29.0] if ad=='istanbul' else [
                    sum(float(G0.nodes[n]['enlem']) for n in scc)/len(scc),
                    sum(float(G0.nodes[n]['boylam']) for n in scc)/len(scc)]
                m=folium.Map(location=merkez,zoom_start=10 if ad=='istanbul' else 13)
                for r,coord in noktalar.items():
                    folium.Marker(coord,tooltip=r,icon=folium.Icon(color='green' if r=='Başlangıç' else 'red')).add_to(m)
                if len(noktalar)==2:
                    m.fit_bounds(list(noktalar.values()),max_zoom=15)
                elif noktalar:
                    m.location=list(noktalar.values())[0]
                clicked=st_folium(m,height=420,width=None,returned_objects=['last_clicked'],
                    key=f'konum_harita_{ad}_{rol}_{st.session_state.get(surum_key,0)}')
                if clicked and clicked.get('last_clicked'):
                    c=clicked['last_clicked']
                    coord=(float(c['lat']),float(c['lng']))
                    if noktalar.get(rol)!=coord:
                        try:
                            konum_esle(idx,*coord)
                        except ValueError as exc:
                            st.warning(str(exc))
                            # Geçersiz yeni tıklamadan sonra eski noktayla hesaplama yapılmaz.
                            noktalar.pop(rol,None)
                            st.session_state[nokta_key]=noktalar
                        else:
                            noktalar[rol]=coord
                            st.session_state[nokta_key]=noktalar
                            yon_sifirla()
                            st.rerun()
                st.caption(' · '.join(f'{r}: {c[0]:.5f}, {c[1]:.5f}' for r,c in noktalar.items()) or 'Henüz konum seçilmedi.')
            if not {'Başlangıç','Hedef'}.issubset(noktalar):
                st.info('Haritadan iki konumu da seç.')
                st.stop()
            lat1,lon1=noktalar['Başlangıç'];lat2,lon2=noktalar['Hedef']
        else:
            st.caption('Girilen koordinatlar en yakın yol düğümüne eşleştirilir; adres sorgusu yapılmaz.')
            _,a0,b0=examples[0]
            lat1=st.number_input('Başlangıç enlemi',value=float(G0.nodes[a0]['enlem']),format='%.6f',key=f'lat1_{ad}',on_change=yon_sifirla)
            lon1=st.number_input('Başlangıç boylamı',value=float(G0.nodes[a0]['boylam']),format='%.6f',key=f'lon1_{ad}',on_change=yon_sifirla)
            lat2=st.number_input('Hedef enlemi',value=float(G0.nodes[b0]['enlem']),format='%.6f',key=f'lat2_{ad}',on_change=yon_sifirla)
            lon2=st.number_input('Hedef boylamı',value=float(G0.nodes[b0]['boylam']),format='%.6f',key=f'lon2_{ad}',on_change=yon_sifirla)
        try:
            s,t,ds,dt=konum_cifti(idx,(lat1,lon1),(lat2,lon2))
            st.caption(f'Yol düğümüne uzaklık: {ds:.0f} m / {dt:.0f} m')
        except ValueError as exc:
            st.error(str(exc));st.stop()
    elif sec is not None:
        _,s,t=examples[sec]
    else:
        st.warning('Örnek rota bulunamadı.');st.stop()
    if serbest:
        bas_etiket, hedef_etiket = od_etiketleri(
            'Serbest seçim',
            baslangic_koordinat=(lat1, lon1), hedef_koordinat=(lat2, lon2))
    else:
        bas_etiket, hedef_etiket = od_etiketleri(examples[sec][0])

    ters = st.session_state.get('pilot_ters_yon', False)
    st.button('↔ Gidiş / dönüş yönünü değiştir',
              key='pilot_ters_btn', use_container_width=True,
              on_click=yon_degistir)
    if ters:
        s, t = t, s
        bas_etiket, hedef_etiket = hedef_etiket, bas_etiket
    bas_etiket, hedef_etiket = sade_nokta_adi(bas_etiket), sade_nokta_adi(hedef_etiket)
    # Geçerli rota doğrulanana dek eski bir etiket göstermemek için yer tutucu.
    yon_etiketi_alani = st.empty()

    sigma = st.selectbox('Yükseklik verisi', sigma_secenekleri(ad), index=0 if ad=='istanbul' else 1, key=f'dem_{ad}',
        format_func=lambda x: 'Ham yükseklik verisi' if x == 0 else f'{x} m yumuşatma')
    st.caption('Yumuşatma mesafesi bir veri işleme ayarıdır; doğruluk ölçüsü değildir.')
    yon_degisim_istegi = st.session_state.pop('pilot_yon_hesapla', False)
    hesapla_basildi = st.button('Rotaları hesapla', type='primary', use_container_width=True)
    goster = hesapla_basildi or yon_degisim_istegi
    detay_geometri = st.checkbox('Ayrıntılı yol çizimi (daha yavaş)', value=False,
                                help='Kapalıyken rota düğümleri çizilir; hesaplanan yol ve maliyet değişmez.') if ad=='istanbul' else True
    iste_pareto = st.checkbox('Dengeli rotayı hesapla (deneysel)', value=False,
                             help='İstanbul: hızlı ağırlıklı adaylar; pilot ilçeler: tam Pareto araması.')
    st.caption('Batarya ve şarj seçenekleri için 🔋 Batarya ve SoC sekmesini açın.')

if goster:
    st.session_state['pilot_son_secim'] = (ad, s, t, sigma)
    st.session_state['pilot_son_etiketler'] = (bas_etiket, hedef_etiket)
if 'pilot_son_secim' not in st.session_state:
    st.info('Güzergâhı seçip **Rotaları hesapla** düğmesine bas.')
    st.stop()
if st.session_state['pilot_son_secim'] != (ad, s, t, sigma):
    st.info('Seçim değişti. Yeni güzergâh için **Rotaları hesapla** düğmesine bas.')
    st.stop()
if st.session_state.get('pilot_son_etiketler') != (bas_etiket, hedef_etiket):
    st.info('Başlangıç veya varış etiketi değişti. Güncel güzergâhı yeniden hesapla.')
    st.stop()

# Düğüm çiftinin yanında metin etiketleri de aynı hesaplamaya ait olmalı.
gorunen_baslangic, gorunen_hedef = st.session_state.get(
    'pilot_son_etiketler', (bas_etiket, hedef_etiket))

try:
    G = yukle(ad, sigma)
    with st.spinner('Rotalar hesaplanıyor…'):
        sonuc = hesapla(ad, sigma, s, t, detay_geometri)
    if (sonuc.get('baslangic'), sonuc.get('hedef')) != (s, t):
        st.error('Hesaplanan güzergâhın başlangıç ve varış düğümleri seçiminizle uyuşmuyor.')
        st.stop()
except Exception as exc:
    st.error(f'Rota hesabı tamamlanamadı: {exc}. Farklı yol noktaları seçmeyi deneyin; bağlantısız bileşenler arasında araç rotası bulunmayabilir.')
    st.stop()

pareto_bilgi = None
# Sol panel ve sağ panel aynı doğrulanmış hesaplamanın etiketlerini kullanır.
# Eski/uyuşmayan seçim varsa yukarıdaki st.stop() nedeniyle bu alan boş kalır.
yon_etiketi_alani.caption(
    f'**Başlangıç:** {gorunen_baslangic}  |  **Varış:** {gorunen_hedef}')

if iste_pareto:
    try:
        with st.spinner('Dengeli rota ve Pareto kümesi doğrulanıyor…'):
            pareto_bilgi = dengeli_hesapla(ad, sigma, s, t, detay_geometri)
        if pareto_bilgi['durum'] == 'DOGRULANDI' or pareto_bilgi['durum']=='HIZLI_ADAY':
            sonuc = {**sonuc, 'rotalar': {**sonuc['rotalar'],
                                        'denge': pareto_bilgi['rota']}}
        else:
            st.warning('Dengeli rota bu sorguda tamamlanamadı '
                       f"({pareto_bilgi['durum']}). Eksik Pareto sonucu gösterilmiyor.")
    except Exception as exc:
        st.error(f'Dengeli rota hesaplanamadı: {exc}')

routes = sonuc['rotalar']
with st.sidebar:
    st.divider()
    beraber = 'Tüm rotalar' if 'denge' in routes else 'Üç rota'
    secenekler = [beraber, ADLAR['hizli'], ADLAR['kisa'], ADLAR['eko']]
    if 'denge' in routes:
        secenekler.append(ADLAR['denge'])
    oncelik = st.radio('Haritada vurgula', secenekler,
                      format_func=lambda secim: f'{secim} birlikte' if secim==beraber else secim)
    st.caption('Seçili rota haritada vurgulanır; katman menüsünden rotalar gizlenebilir.')

ozet = karsilastirma_ozeti(sonuc)

c1, c2, c3, c4 = st.columns(4)
c1.metric('Tahmini enerji farkı', f"{ozet['tasarruf_wh']:.1f} Wh")
c2.metric('En hızlı rota', f"{routes['hizli']['sure_s']/60.:.2f} dk")
c3.metric('En ekonomik rota', f"{routes['eko']['enerji_wh']:.1f} Wh")
c4.metric('Eko rota ek süresi', f"{ozet['ek_sure_dk']:+.2f} dk")
if ozet['ayni_yol']:
    st.info('En ekonomik ve en hızlı rota aynı yol; bu başlangıç/hedefte rota farkı yok.')
if ozet['tasarruf_yuzde'] is not None:
    st.caption(f"Hızlı rotaya göre hesaplanan enerji farkı: %{100*ozet['tasarruf_yuzde']:.2f}. Bu oran gerçek araç ölçümüne dayanmıyor.")
else:
    st.caption('Enerji karşılaştırmasının yüzde hesabı için gerekli koşul sağlanmadı.')

sol, sag = st.columns([1.9, 1], gap='large')
with sol:
    st.subheader('Güzergâh haritası')
    mapa = harita_ciz(G, sonuc, s, t, oncelik)
    st_folium(mapa, height=480, width=None, returned_objects=[],
              key=f'pilot_v04_{s}_{t}_{sigma}_{oncelik}')
    st.caption('Kırmızı: en hızlı · Gri kesikli: en kısa · Yeşil: en ekonomik'
               + (' · Mor: dengeli.' if 'denge' in routes else '.')
               + (' Çizimler OpenStreetMap geometrilerini izler.' if detay_geometri else ' Hızlı çizim: yol düğümleri arası doğrular.'))
with sag:
    st.subheader('Seçilen rota')
    odak = odak_rota_kodu(oncelik)
    secili = secili_rota_ozeti(sonuc, odak)
    st.markdown(f"**Rota:** {ADLAR[odak]}")
    if oncelik in ('Üç rota', 'Tüm rotalar'):
        st.caption('Rotalar birlikte görüntülenirken burada en ekonomik rotanın bilgileri gösterilir.')
    st.markdown(f"**Başlangıç:** {gorunen_baslangic}")
    st.markdown(f"**Varış:** {gorunen_hedef}")
    st.metric('Tahmini net enerji', f"{secili['enerji_wh']:.1f} Wh")
    k1, k2 = st.columns(2)
    k1.metric('Mesafe', f"{secili['mesafe_km']:.2f} km")
    k2.metric('Süre', f"{secili['sure_dk']:.2f} dk")
    k3, k4 = st.columns(2)
    k3.metric('Enerji (Wh/km)', f"{secili['wh_km']:.1f}")
    k4.metric('En yüksek eğim', f"%{secili['max_egim_yuzde']:.1f}")
    ziyaret_etiketi = 'Erişilen düğüm (CSR Dijkstra)' if ad=='istanbul' else ('Pareto aramasında genişleyen etiket' if odak=='denge' else 'A* tarafından incelenen düğüm')
    st.caption(f"Geri kazanım hesaplanan kenar: {secili['negatif_kenar']}" + ('' if ad=='istanbul' and odak=='denge' else f" · {ziyaret_etiketi}: {secili['ziyaret_edilen']:,}"))
    st.caption(f"Yükseklik verisi: {'Ham DEM' if sigma==0 else f'{sigma} m yumuşatma'} · Model: uç-nokta")
    with st.expander('Teknik düğüm kimlikleri'):
        st.code(f'Başlangıç: {s}\nHedef: {t}')
    st.info('Enerji değerleri hesaplamadır; araçla yapılmış bir yol testinin sonucu değildir.', icon='ℹ️')

st.subheader('Temel rota karşılaştırması')
st.caption('Referans araç · Serbest akış · Batarya rezervi ve kavşak beklemesi hariç.')
if ad=='istanbul':
    st.caption('Temel rotalar: yönlü CSR Dijkstra (enerji potansiyelle düzeltilir). A* ve Bellman-Ford algoritma kontrolünde korunur.')
    if 'denge' in routes:
        st.caption('Dengeli: ağırlıklı adaylardan seçilen zaman–enerji uzlaşması; tam Pareto garantisi yok.')
if tuple(routes['kisa']['yol']) == tuple(routes['eko']['yol']):
    st.caption('En kısa ve en ekonomik rota bu sorguda aynı güzergâhı kullanıyor.')
tablo = pd.DataFrame(karsilastirma_satirlari(sonuc))
st.dataframe(tablo, hide_index=True, use_container_width=True)
st.download_button('Karşılaştırma tablosunu indir (CSV)', tablo.to_csv(index=False).encode('utf-8-sig'),
                   file_name=f'evroute_pilot_{ad}_dem{sigma}.csv', mime='text/csv')
secili_noktalar = pd.DataFrame(rota_dugum_satirlari(G, routes[odak]))
st.download_button(f'{ADLAR[odak]} rota noktalarını indir (CSV)',
                   secili_noktalar.to_csv(index=False).encode('utf-8-sig'),
                   file_name=f'evroute_{ad}_{odak}_dem{sigma}_dugumler.csv',
                   mime='text/csv')

sek_graf, sek_pareto, sek_dem, sek_oracle, sek_uyari, sek_p24 = st.tabs([
    '📈 Grafikler', '⚖️ Zaman–enerji dengesi', '🌄 Yükseklik verisi',
    '✓ Algoritma kontrolü', 'ℹ️ Yöntem ve sınırlamalar', '🔋 Batarya ve SoC'])

with sek_graf:
    st.markdown('**Yol boyunca yükseklik**')
    st.altair_chart(profil_grafigi(sonuc, 'yukseklik'), width='stretch')
    st.caption('Yükseklikler kavşak/düğüm noktalarından hesaplanmıştır; doğrudan yol yüzeyinde ölçüm yapılmamıştır.')
    st.markdown('**Yol boyunca biriken net enerji**')
    st.altair_chart(profil_grafigi(sonuc, 'enerji'), width='stretch')
    st.caption('Eğrinin aşağı indiği bölümlerde model net enerji geri kazanımı hesaplar. Bataryanın doluluk sınırı bu hesapta yoktur.')

with sek_pareto:
    if pareto_bilgi and (pareto_bilgi['durum'] == 'DOGRULANDI' or pareto_bilgi['durum']=='HIZLI_ADAY'):
        st.metric('Bulunan baskın olmayan adaylar' if ad=='istanbul' else 'Doğrulanan Pareto seçenekleri', pareto_bilgi['pareto_adet'])
        p1, p2 = st.columns(2)
        p1.metric('Dengeli rotanın enerji farkı', f"{pareto_bilgi['dengeli_tasarruf_wh']:.1f} Wh")
        p2.metric('En hızlıya göre ek süre', f"{pareto_bilgi['dengeli_ek_sure_dk']*60:.1f} sn")
        if pareto_bilgi['tek_secenek']:
            st.info(('Hızlı aday havuzunda tek seçenek var. ' if ad=='istanbul' else 'Bu başlangıç ve hedef için Pareto kümesinde tek seçenek var. ') +
                    'Dengeli, en hızlı ve en ekonomik rota aynı olabilir.')
        elif tuple(routes['denge']['yol']) in (tuple(routes['hizli']['yol']), tuple(routes['eko']['yol'])):
            st.info('Dengeli seçilen rota, uç seçeneklerden biriyle çakışıyor.')
        points = pd.DataFrame(pareto_bilgi['noktalar'])
        grafik = (alt.Chart(points).mark_circle(size=95).encode(
            x=alt.X('Süre (dk):Q', scale=alt.Scale(zero=False)),
            y=alt.Y('Enerji (Wh):Q', scale=alt.Scale(zero=False)),
            color=alt.Color('Tür:N', scale=alt.Scale(domain=['Dengeli rota', 'Diğer ağırlıklı aday' if ad=='istanbul' else 'Diğer Pareto rotası'],
                range=[ROTA_RENKLERI['denge'], '#94A3B8']), title=None),
            tooltip=['Tür:N', alt.Tooltip('Süre (dk):Q', format='.3f'),
                     alt.Tooltip('Enerji (Wh):Q', format='.2f')]
        ).properties(height=330))
        st.altair_chart(grafik, width='stretch')
        st.caption('İstanbul: en fazla beş ağırlıklı arama ve iki uç optimum; tam Pareto kümesi değil. Normalize edilmiş en büyük zaman/enerji kaybı en küçük aday seçilir.' if ad=='istanbul' else 'Dengeli seçenek, normalize zaman ve enerji pişmanlığını eşit önemseyen '
                   'geçici uzlaşma kuralıyla seçilir; nihai ağırlık tercihi değildir.')
    else:
        st.info('Pareto seçeneklerini görmek için sol taraftan “Dengeli rotayı hesapla” seçimini aç.')

with sek_dem:
    if ad=='istanbul':
        st.info('İstanbul genelinde pilot deneylerden seçilen 30 m yumuşatma kullanılıyor. Üç DEM duyarlılık varyantı dört pilot ilçede korunuyor.')
    elif st.checkbox('Üç DEM varyantını karşılaştır',key='dem_karsilastir'):
        st.markdown('**Aynı güzergâh üç farklı yükseklik verisiyle hesaplandı.**')
        try:
            tum = {sm: hesapla(ad, sm, s, t, False) for sm in SIGMALAR}
            dem_tablo = pd.DataFrame(dem_satirlari(tum, sigma))
            st.dataframe(dem_tablo, hide_index=True, use_container_width=True)
            band = dem_aralik_ozeti(tum)
            st.metric('Hesaplanan enerji farkı aralığı',
                      f"{band['min_wh']:.1f} – {band['max_wh']:.1f} Wh")
            if band['tumunde_pozitif']:
                st.success('Üç yükseklik verisi seçeneğinde de ekonomik rota daha az enerji tüketiyor olarak hesaplandı.')
            elif band['tumunde_ayni']:
                st.info('Üç yükseklik verisi seçeneğinde de hesaplanan enerji farkı sıfır.')
            else:
                st.warning('Yükseklik verisi değiştiğinde hesaplanan enerji farkının yönü veya büyüklüğü değişiyor.')
            st.caption('Bu aralık bir güven aralığı değildir. Her yükseklik seçeneğinde rotalar yeniden hesaplanmıştır.')
        except Exception as exc:
            st.error(f'DEM varyantları hesaplanamadı: {exc}')

with sek_oracle:
    @getattr(st,'fragment',lambda f:f)
    def oracle_panel():
        st.caption('Ham enerji Bellman-Ford; diğer algoritmalar potansiyelle yeniden ağırlıklandırılmış aynı şehir grafını kullanır.')
        col1,col2=st.columns(2)
        with col1:
            hizli=st.button('Hızlı kontrol (3 algoritma)',key='oracle_hizli')
        with col2:
            tam=st.button('Bellman-Ford ile kontrol et (4 algoritma)',key='oracle_v03')
        st.caption('Tam kontrol tüm erişilebilir ağı tarar; kısa güzergâhlarda bile uzun sürebilir. Hızlı kontrolde Bellman-Ford çalıştırılmaz.')
        if hizli or tam:
            st.session_state.pop('pilot_son_oracle',None)
            with st.spinner('Algoritmalar ayrı ayrı çalışıyor…'):
                try:
                    oracle=oracle_hesapla(ad,sigma,s,t,tuple(routes['eko']['yol']),tam)
                    st.session_state['pilot_son_oracle']=(ad,s,t,sigma,oracle)
                except Exception as exc:
                    st.error(f'Algoritma doğrulaması başarısız: {exc}')
        if 'pilot_son_oracle' in st.session_state:
            ada,sa,ta,sm,oracle=st.session_state['pilot_son_oracle']
            if (ada,sa,ta,sm)==(ad,s,t,sigma) and 'satirlar' in oracle:
                if oracle['durum']=='DOGRULANDI':
                    st.success('Dört algoritmanın minimum enerji maliyeti ve ekrandaki ekonomik rota uyuşuyor.')
                elif oracle['durum']=='UC_ALGORITMA_ESIT':
                    st.success('Üç algoritma ve ekrandaki ekonomik rota uyuşuyor. Bellman-Ford çalıştırılmadı.')
                elif oracle['durum']=='ROTA_YOK':
                    st.info('Çalıştırılan algoritmalar yönlü yol bulamadı.')
                else:
                    st.error('Algoritma veya ekran maliyeti uyuşmuyor; rota doğrulanmadı.')
                tablo_alg=pd.DataFrame([{
                    'Algoritma':r['algoritma'],'Enerji (Wh)':round(r['enerji_wh'],5) if r['enerji_wh'] is not None else None,
                    'Arama (ms)':round(r['sure_ms'],3),'Düğüm':r['dugum'],'Düğüm ölçüsü':r['dugum_turu']
                    } for r in oracle['satirlar']])
                st.dataframe(tablo_alg,hide_index=True,use_container_width=True)
                st.caption(f"Ortak ön hazırlık: {oracle['hazirlik_ms']:.2f} ms. Arama sürelerine dahil değil. Bellman-Ford erişilen düğümleri, diğerleri genişletilen düğümleri sayar; çift yönlü aramada iki yön toplamı alınır. Tek çalıştırma süresi donanıma bağlıdır.")
    oracle_panel()

with sek_uyari:
    st.markdown('**Hesaplama yöntemi ve sınırlar**')
    st.markdown('''
- **Enerji hesabı:** Yol bölümlerinin tahmini batarya enerjileri toplanır. Kullanılan araç parametreleri referans değerlerdir.
- **Yükseklik:** Copernicus GLO-30 kentsel yüzey verisidir. Yol kotunu, özellikle köprü ve tünellerde, kesin olarak göstermeyebilir.
- **Hız:** Ana rota görünümünde serbest akış tahmini hızları kullanılır. SoC sekmesinde hız, kavşak beklemesi ve dur-kalk kaybı senaryo olarak hesaplanabilir; canlı trafik değildir.
- **Batarya:** Ana rota panelindeki üç temel yol SoC kullanmaz. 🔋 Batarya ve SoC sekmesinde SoC-farkında rota seçimi ve tek şarj adayı karşılaştırması vardır.
- **Model seçimi:** Şimdilik uç-nokta enerji modeli kullanılır. Profil modelleriyle karşılaştırma deneyleri tamamlanmış, ana modelin nihai seçimi yapılmamıştır.
- **Farklı yükseklik seçenekleri:** Görülen min–maks değerler veri duyarlılığıdır; istatistiksel güven aralığı değildir.
- **Algoritma kontrolü:** Bellman-Ford eşleşmesi hesaplanan minimumu doğrular; bir elektrikli araçta ölçülen tüketimi değil.
- **Dengeli rota (deneysel):** İstanbul’da ağırlıklı maliyet adaylarından seçilir (tam Pareto garantisi yok). Pilot ilçelerde tam Pareto araması 25.000 etiket veya 30 saniye ile sınırlıdır. Seçim kuralı danışman onayı bekler.
- **Geliştirilmekte olanlar:** Gerçek istasyon uygunluğu ve güç eğrileri, doğrulanmış araç tüketimi, ölçülmüş kavşak süreleri ve saha doğrulaması.
''')

st.caption('EV-EcoRouting v0.12.2 · Hesaplama yerel; harita altlığı ve isteğe bağlı OSM istasyon sorgusu internet ister.')


# pilot v0.5.3 -> v0.5.4: bağımsız senaryo sekmesi; ana referans rotalara dokunmaz.
with sek_p24:
    if '--teknik-arsiv' not in sys.argv:
        from evroute.soc_kolay_ui import kolay_soc_panel
        @getattr(st,'fragment',lambda f:f)
        def soc_panel():
            kolay_soc_panel(ad=ad, sigma=sigma, kaynak=s, hedef=t, root=ROOT,
                            graf_yukle=yukle, geometri_al=geometri_indeksi if detay_geometri else lambda _: None,
                            baslangic_adi=gorunen_baslangic, varis_adi=gorunen_hedef,
                            st_folium=st_folium)
        soc_panel()
    else:
        st.caption("Teknik arşiv · Önceki hız senaryoları, kavşak ek modeli olmadan.")
        if st.checkbox('Gelişmiş araştırma ekranını aç (yalnızca teknik arşiv)',
                       value=False, key='soc_eskisi',
                       help='Önceki tüm P2/P3 teknik kontrollerini burada sakladık; günlük kullanım için gerekli değil.'):
            import hashlib
            from evroute.p2_4_entegrasyon import (KAPASITELER, TRAFIK, arac_olustur,
                 trafik_senaryosu_grafi, senaryo_grafi_od, istasyon_eslestir, osm_indir)
            from evroute.p2_5_sarj_karar import (sarj_ve_direkt_karsilastir,
                 sentetik_demo_istasyonu, soc_profil_noktalari,sarj_modeli_degistir, sarj_suresi_dk)
            from evroute.p2_6_saglamlik import rota_soc_dayaniklilik
            from evroute.p2_7_robust_plan import (stres_altinda_yeniden_rota,
                 sarjli_aday_stres_kontrol, istasyon_csv_kalite, enerji_stres_grafi)
            from evroute.soc_simulasyon import yol_soc_kontrolu
            from evroute.p2_8_zaman_soc import soc_en_hizli_rota
            from evroute.p2_8_karsilastirma import (iki_hedef_stres_karsilastir,
                 sarj_alternatiflerini_streste_sec)
            from evroute.p2_9_karsilastirma import uc_hedef_stres_karsilastir
            from evroute.p3_0_soc_pareto import soc_pareto_rotalari, dengeli_soc_sec
            from evroute.bitirme_soc_karar import karar_ozeti
            st.subheader('🔋 Batarya doluluğuna göre rota seçimi')
            st.caption('Önce aracın kütle ve varsayımsal batarya kapasitesini seç; tek düğmeyle SoC-uygun en hızlı, en ekonomik ve gerekirse şarjlı alternatifleri hesapla.')
            st.warning('Bu sekme araştırma prototipidir: canlı trafik, gerçek Togg/Tesla verimleri '
                       'veya istasyon müsaitliği sağlamaz. Kullanılabilir kapasite ve şarj eğrisi varsayımsaldır.')

            @st.cache_resource(show_spinner='Senaryo enerji grafı oluşturuluyor…',max_entries=24)
            def p25_graf(ad_,sigma_,arac_kodu_,kapasite_,trafik_):
                return trafik_senaryosu_grafi(yukle(ad_,sigma_),
                      arac_olustur(arac_kodu_,kapasite_),trafik_)

            a1,a2,a3=st.columns(3)
            with a1:
                p25_arac=st.selectbox('Araç kütlesi senaryosu',list(KAPASITELER),
                           format_func=lambda c:{'referans':'Referans (1.800 kg)',
                             'tesla':'Tesla kütlesi (1.906 kg)',
                             'togg':'Togg kütlesi (2.144 kg)'}[c],key='p25_arac')
            with a2:
                p25_kap=st.selectbox('Kullanılabilir batarya (kWh; varsayım)',
                        KAPASITELER[p25_arac],key='p25_kapasite')
            with a3:
                p25_trafik=st.selectbox('Trafik (varsayımsal)',list(TRAFIK),key='p25_trafik')
            b1,b2=st.columns(2)
            with b1:p25_soc=st.slider('Başlangıç SoC (%)',0.,100.,25.,0.1,key='p25_soc')
            with b2:p25_rez=st.slider('Minimum rezerv (%)',0.,30.,20.,1.,key='p25_rezerv')
            st.caption('Trafik: serbest 1×; orta ana yollar 0,85× / yerel 0,70×; '
                       'yoğun ana yollar 0,65× / yerel 0,45×. Dur-kalk yok.')

            with st.expander('Şarj istasyonu ve şarj modeli (isteğe bağlı)', expanded=False):
                st.markdown('**Şarj istasyonu ve şarj modeli**')
                c1,c2,c3=st.columns(3)
                with c1:p25_model=st.selectbox('Şarj eğrisi (deneysel)',('kademeli','sabit'),key='p25_egri')
                with c2:p25_baglanti=st.number_input('İstasyon bağlantı süresi (dk)',
                                               min_value=0.,max_value=60.,value=4.,step=1.,key='p25_baglanti')
                with c3:p25_demo=st.checkbox('Sentetik istasyon demosu',value=False,
                                           help='Gerçek istasyon değildir; ekonomik yolun orta düğümü kullanılır.',
                                           key='p25_demo')
                st.caption('Kademeli güç senaryosu: SoC %0–50 tam güç, %50–80 %65 güç, '
                           '%80–100 %25 güç. Gerçek üretici şarj eğrisi değildir.')
                p25_path=ROOT/'data'/'charging'/f'{ad}_osm_sarj.csv'
                if not p25_path.exists():
                    if st.button('Bu ilçe için OSM şarj adaylarını indir (internet gerekir)',key='p25_indir'):
                        try:
                            with st.spinner('OpenStreetMap adayları indiriliyor…'):
                                n=osm_indir(ad,p25_path)
                            st.success(f'{n} OSM şarj adayı kaydedildi; soket/erişim doğrulanacak.')
                            st.rerun()
                        except Exception as exc:
                            st.error(f'OSM sorgusu başarısız: {exc}. İstersen CSV yükleyebilir '
                                     'veya sentetik demo kullanabilirsin.')
                else:
                    st.caption(f'Yerel OSM aday snapshot: {p25_path.name}. '
                               'Verilerin güncelliği, erişimi ve müsaitliği doğrulanmamıştır.')
                p25_upload=st.file_uploader('OSM aday CSV (isteğe bağlı)',type=['csv'],key='p25_csv')
                if p25_upload is not None:
                    p25_csv=p25_upload.getvalue().decode('utf-8-sig')
                elif p25_path.exists():
                    p25_csv=p25_path.read_text(encoding='utf-8-sig')
                else:p25_csv=None
                if p25_csv:
                    try:
                        audit=istasyon_csv_kalite(p25_csv)
                        st.caption(f"İstasyon CSV metadata: {audit['kayit']} kayıt · "
                                   f"{audit['tum_taglar_mevcut']} kayıtta konum/erişim/CCS2/güç etiketleri tam · "
                                   f"{audit['eski_snapshot']} kayıt 180 günden eski. "
                                   'Etiket varlığı gerçek istasyon erişimini/müsaitliğini kanıtlamaz.')
                    except ValueError as exc:
                        st.warning(f'İstasyon CSV kalite bilgisi okunamadı: {exc}')
            p25_imza=hashlib.sha256(p25_csv.encode('utf-8')).hexdigest() if p25_csv else ''
            p25_anahtar=(ad,sigma,s,t,p25_arac,p25_kap,p25_trafik,p25_soc,
                         p25_rez,p25_model,p25_baglanti,p25_demo,p25_imza)

            tek_hesap = st.button('⚡ SoC-uygun rotaları ve şarj seçeneğini hesapla',
                         type='primary',key='p25_hesapla',use_container_width=True)
            if tek_hesap:
                if p25_soc < p25_rez:
                    st.error('Başlangıç doluluğu rezervin altında olamaz.')
                else:
                    try:
                        with st.spinner('SoC rotası, şarj adayları ve model karşılaştırılıyor…'):
                            arac=p25_arac_obj=arac_olustur(p25_arac,p25_kap)
                            H=p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik)
                            r=senaryo_grafi_od(H,s,t,arac,p25_soc,p25_rez)
                            if r['durum']!='TAMAMLANDI':raise ValueError('Yönlü rota bulunamadı')
                            # Gerçek OSM adayları, CSV yoksa açıkça sentetik deney istasyonu.
                            if p25_demo:
                                fake=sentetik_demo_istasyonu(H,r['eko']['yol'])
                                stations=(fake,) if fake else ()
                            else:
                                stations=istasyon_eslestir(H,p25_csv) if p25_csv else ()
                            p=sarj_ve_direkt_karsilastir(H,s,t,kapasite_kwh=p25_kap,
                                 soc=p25_soc,rezerv=p25_rez,kutle_kg=arac.kutle_kg,
                                 istasyonlar=stations,baz_yol=r['eko']['yol'],model='sabit',
                                 baglanti_dk=p25_baglanti,azami_istasyon=5,
                                 on_hesaplanmis_soc=r['soc_opt'],
                                 direkt_alternatifler=({'tur':'en_hizli','uygun':r['hizli']['uygun'],
                                                         'yol':r['hizli']['yol'],
                                                         'varis_soc_yuzde':r['hizli']['varis_soc']},
                                                        {'tur':'eko','uygun':r['eko']['uygun'],
                                                         'yol':r['eko']['yol'],
                                                         'varis_soc_yuzde':r['eko']['varis_soc']}))
                            p=sarj_modeli_degistir(p,p25_kap,model=p25_model,baglanti_dk=p25_baglanti)
                            ist_ozet=[(a.kod,getattr(a,'durum','SENTETIK_DEMO'),
                                        getattr(a,'mesafe_m',None)) for a in stations]
                        st.session_state['p25_rapor']=(p25_anahtar,r,p,ist_ozet)
                    except Exception as exc:
                        st.error('Senaryo hesabı tamamlanamadı: '+str(exc))
            p25_result=st.session_state.get('p25_rapor')
            if p25_result:
                son_anahtar,r,plan,ist_ozet=p25_result
                if son_anahtar!=p25_anahtar:
                    st.info('Ayarlar veya güzergâh değişti. Güncel değerlerle tekrar hesapla.')
                else:
                    e,h,opt=r['eko'],r['hizli'],r['soc_opt']
                    karar_alani=st.empty()
                    x1,x2,x3=st.columns(3)
                    x1.metric('Ekonomik rota, enerji',f"{e['enerji_wh']:.1f} Wh")
                    x2.metric('Ekonomik rota, süre',f"{e['sure_dk']:.2f} dk")
                    x3.metric('SoC-farkında rota','Uygun' if opt['durum']=='UYGUN' else 'Bulunamadı')
                    st.write('En hızlı rota:', 'Uygun' if h['uygun'] else 'Rezerv ihlali',
                             '· Ekonomik rota:', 'Uygun' if e['uygun'] else 'Rezerv ihlali')
                    if opt['durum']=='UYGUN':
                        st.write(f"SoC-optimum varış: **%{opt['varis_soc_yuzde']:.3f}** · "
                                 f"Süre: **{opt['sure_dk']:.2f} dk** · Ekonomik yol ile aynı: "
                                 f"**{'Evet' if opt['eko_yoluyla_ayni'] else 'Hayır'}**")
                        if opt['marj_durumu']=='SINIRDA_50WH_ALTI':
                            st.warning(f"En düşük SoC'nin rezerv üzerinde kalan marjı: "
                                       f"{opt['rezerv_marji_wh']:.2f} Wh. Bu, gerçek sürüşte güvenli marj kanıtı değildir.")
                        prof=soc_profil_noktalari(p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik),
                            opt['yol'],kapasite_kwh=p25_kap,baslangic_soc=p25_soc,rezerv_soc=p25_rez)
                        st.line_chart(pd.DataFrame(prof).set_index('Mesafe (km)')[['SoC (%)','Rezerv (%)']])
                        st.caption('SoC çizgisi yalnızca yol düğümleri sonunda hesaplandı; '
                                   'kenar içi en düşük doluluk gösterilmiyor.')
                        st.markdown('**Enerji belirsizliğine karşı SoC dayanıklılığı**')
                        stres=rota_soc_dayaniklilik(p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik),
                            opt['yol'],kapasite_kwh=p25_kap,baslangic_soc=p25_soc,rezerv_soc=p25_rez)
                        st.dataframe(pd.DataFrame(stres),hide_index=True,use_container_width=True)
                        if any(x['durum']!='UYGUN' for x in stres[1:]):
                            st.warning('Nominal rota uygun, ancak keşifsel muhafazakâr enerji senaryolarının '
                                       'bazılarında rezerv ihlal ediliyor. Gerçek yol güvenliği kanıtlanmış değildir.')
                        st.caption('Enerji sapmaları (+%10/+%20 tüketim, azaltılmış rejenerasyon) '
                                   'ölçülmüş hata aralığı değil, keşifsel stres senaryosudur.')
                    with st.expander('İleri kontrol: stres altında yeniden rota (isteğe bağlı)', expanded=False):
                        st.markdown('**🛡️ İsteğe bağlı: stres altında yeniden rota ve şarj kontrolü**')
                        st.caption('Burada enerji sapması biliniyor varsayılarak aynı başlangıç–hedef için '
                                   'SoC araması yeniden çalıştırılır. Gerçek yol güvenliği garantisi değildir.')
                        if st.button('Stres altında yeniden rota ara ve şarj adayını denetle',key='p27_hesapla'):
                            try:
                                with st.spinner('Nominal, %10 ve %20 sapmada SoC-optimum yollar aranıyor…'):
                                    Hg=p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik)
                                    arac=p25_arac_obj=arac_olustur(p25_arac,p25_kap)
                                    robust=stres_altinda_yeniden_rota(Hg,s,t,kapasite_kwh=p25_kap,
                                        baslangic_soc=p25_soc,rezerv_soc=p25_rez,kutle_kg=arac.kutle_kg,
                                        nominal_sonuc=opt,yollar_dahil=True)
                                    charge=sarjli_aday_stres_kontrol(Hg,plan['secim'],kapasite_kwh=p25_kap,
                                        baslangic_soc=p25_soc,rezerv_soc=p25_rez,model=p25_model,
                                        baglanti_dk=p25_baglanti) if plan['secim'] else ()
                                    st.session_state['p27_rapor']=(p25_anahtar,robust,charge)
                            except Exception as exc:
                                st.error('P2.7 stres kontrolü tamamlanamadı: '+str(exc))
                        p27_rapor=st.session_state.get('p27_rapor')
                        p27_goster=None
                        if p27_rapor and p27_rapor[0]==p25_anahtar:
                            _,robust,charge=p27_rapor
                            p27_goster=robust
                            p27_rows=[]
                            for z in robust['sonuclar']:
                                p27_rows.append({'Enerji sapması (%)':z['sapma_yuzde'],
                                    'Eski yol uygun':z['nominal_yol_streste_uygun'],
                                    'Yeni yol uygun':z['yeniden_opt_uygun'],
                                    'Yol değişti':z['nominal_yoldan_farkli'],
                                    'Yeni yol min. rezerv marjı (Wh)':z['yeniden_opt_rezerv_marji_wh'],
                                    'Yeni yol süresi (dk)':z['yeniden_opt_sure_dk']})
                            st.dataframe(pd.DataFrame(p27_rows),hide_index=True,use_container_width=True)
                            p27_son=robust['sonuclar'][-1]
                            if p27_son['yeniden_yol_kurtardi']:
                                st.info('Eski yol stres altında rezervi ihlal ediyor; yeniden arama '
                                        'bu senaryoda başka bir SoC-uygun yol buldu.')
                            elif not p27_son['yeniden_opt_uygun']:
                                st.warning('Bu stres senaryosunda şarjsız SoC-uygun yol bulunamadı. '
                                           'Bu, gerçek ulaşımın olanaksızlığı kanıtı değildir.')
                            if charge:
                                st.markdown('**Aynı tek şarj durağı ve hedef SoC altında dayanıklılık**')
                                st.dataframe(pd.DataFrame([{'Enerji sapması (%)':x['sapma_yuzde'],
                                    'İlk bacak uygun':x['sarj_oncesi_uygun'],
                                    'İkinci bacak uygun':x['sarj_sonrasi_uygun'],
                                    'Plan uygun':x['uygun'],
                                    'Güncel şarj süresi (dk)':x['sarj_dk'],
                                    'Toplam süre (dk)':x['toplam_dk']} for x in charge]),
                                    hide_index=True,use_container_width=True)
                                st.caption('İstasyon yeri ve şarj hedefi sabit tutulur; daha düşük varış '
                                           'SoC’si şarj süresini uzatabilir. Şarj kuyruğu/erişim hesaba katılmaz.')
                    st.markdown('**⏱️ SoC-uygun en hızlı rota**')
                    st.caption('Şarjsız en hızlı uygun rota A* ile bulunur. Tek tuşta yalnız normal koşul, '
                               'isteğe bağlı ek kontrolde %10 ve %20 stres hesaplanır. '
                               'Normal en hızlı yol yalnızca SoC bakımından kontrol ediliyordu. '
                               'Bu arama, rezervi koruyan yollar arasında süresi en kısa olanı bulur. '
                               'P2.9 ters-Dijkstra zaman alt sınırı ve doğrulanmış enerji-uygun yol üst sınırı kullanır. '
                               'Düğüm-sonu SoC ve pozitif kenar süresi varsayılır; şarjsızdır.')
                    p28_ayrinti = st.button('İsteğe bağlı: %10/%20 enerji stresiyle yeniden hesapla',
                                 key='p28_hesapla')
                    if tek_hesap or p28_ayrinti:
                        try:
                            with st.spinner('Zaman-optimum SoC rotaları ve şarj adayları karşılaştırılıyor…'):
                                H28=p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik)
                                arac28=arac_olustur(p25_arac,p25_kap)
                                p28=uc_hedef_stres_karsilastir(H28,s,t,
                                    kapasite_kwh=p25_kap,baslangic_soc=p25_soc,
                                    rezerv_soc=p25_rez,kutle_kg=arac28.kutle_kg,
                                    enerji_nominal=opt,
                                    sapmalar=(0.,0.1,0.2) if p28_ayrinti else (0.,))
                                p28_sarj=sarj_alternatiflerini_streste_sec(
                                    H28,plan.get('alternatifler',()),kapasite_kwh=p25_kap,
                                    baslangic_soc=p25_soc,rezerv_soc=p25_rez,
                                    model=p25_model,baglanti_dk=p25_baglanti)
                                st.session_state['p28_rapor']=(p25_anahtar,'P2.9',p28,p28_sarj)
                        except Exception as exc:
                            st.error('P2.9 A* hesabı tamamlanamadı: '+str(exc))
                    p28_goster=None
                    p28_rapor=st.session_state.get('p28_rapor')
                    if p28_rapor and len(p28_rapor)==4 and p28_rapor[0]==p25_anahtar and p28_rapor[1]=='P2.9':
                        _,_,p28_data,p28_sarj=p28_rapor
                        p28_goster=p28_data
                        st.dataframe(pd.DataFrame([{
                            'Enerji sapması (%)':r28['sapma_yuzde'],
                            'En hızlı SoC durumu':r28['hizli_durum'],
                            'En hızlı SoC rota (dk)':r28['hizli_dk'],
                            'Enerji-optimum rota (dk)':r28['enerji_dk'],
                            'Kazanılan süre (dk)':r28['kazanilan_dakika'],
                            'Hız için ek batarya kaybı (Wh)':r28.get('ek_batarya_kaybi_wh'),
                            'Dakika başına ek Wh':r28.get('dakika_basina_ek_wh'),
                            'En hızlı rota min. rezerv marjı (Wh)':r28['hizli_marj_wh'],
                            'Aranan etiket':r28['hizli_etiket_sayisi'],
                            'Genişletilen etiket':r28.get('hizli_ziyaret_edilen'),
                            'Optimumluk kanıtı':r28.get('hizli_kanit'),
                            'Optimum kanıtlandı':r28.get('hizli_optimal_kanitli')
                        } for r28 in p28_data['sonuclar']]),
                            hide_index=True,use_container_width=True)
                        if any(r28['hizli_durum']=='LIMIT_ASILDI' for r28 in p28_data['sonuclar']):
                            st.warning('Bazı koşullarda arama bütçesi aşıldı. '
                                       'Bu koşullar için uygun rota yok veya zaman optimumu '
                                       'sonucu çıkarmıyoruz.')
                        else:
                            one28=p28_data['sonuclar'][0]
                            if one28['hizli_durum']=='UYGUN' and one28['kazanilan_dakika'] is not None:
                                st.info(f'Nominal koşulda SoC-uygun en hızlı rota, '
                                        f'enerji-optimum rotadan {max(0.,one28["kazanilan_dakika"]):.2f} dk '
                                        'daha hızlı. Aynı araç ve enerji varsayımları kullanıldı.')
                        if plan.get('alternatifler'):
                            st.markdown('**Önceden bulunan tek durak adaylarının stres altında yeniden sıralanması**')
                            st.dataframe(pd.DataFrame([{
                                'Enerji sapması (%)':rr['sapma_yuzde'],
                                'İncelenen aday':rr['aday_sayisi'],
                                'Uygun kalan aday':rr['uygun_aday_sayisi'],
                                'Seçilen istasyon':rr['secim_istasyon'],
                                'Şarj hedef SoC (%)':rr['secim_sarj_hedef_soc'],
                                'Toplam süre (dk)':rr['secim_toplam_dk']
                            } for rr in p28_sarj]),hide_index=True,use_container_width=True)
                            st.caption('Burada YENİ şarj bacakları ve istasyonlar aranmıyor; '
                                       'önceden bulunan adaylar aynı rota ve şarj hedefleriyle '
                                       'yeniden simüle edilip sıralanıyor. Küresel en hızlı '
                                       'şarjlı rota ve gerçek istasyon doğrulaması değildir.')
                        st.caption('P2.9 A* şarjsız zaman-optimum araması yalnızca mevcut '
                                   'deneysel enerji grafında tamlık iddiası taşır; etiket '
                                   'limiti aşılırsa sonuç eksiktir.')
                    p28_ozet=None
                    if p28_goster is not None:
                        p28_ozet=p28_goster
                    with karar_alani.container():
                        ozet_karar=karar_ozeti(r,p28_ozet,plan)
                        st.markdown('### 🎯 Yolculuk kararı — SoC özeti')
                        if ozet_karar['durum']=='UYGUN':
                            st.success(ozet_karar['mesaj'])
                        elif ozet_karar['durum']=='SARJ_ADAYI':
                            st.warning(ozet_karar['mesaj'])
                        else:
                            st.info(ozet_karar['mesaj'])
                        st.dataframe(pd.DataFrame(ozet_karar['satirlar']),hide_index=True,
                                     use_container_width=True)
                        if ozet_karar['uyari']:
                            st.warning(ozet_karar['uyari'])
                        st.caption('Yolculuk kararı deneysel L1 enerji modeli ve varsayımsal araç/batarya ile verilmiştir. '
                                   'Şarj noktaları canlı müsaitlik ve erişim garantisi değildir.')
                    p30_yol=None
                    with st.expander('Gelişmiş araştırma: SoC-Pareto (ana uygulama için gerekli değil)', expanded=False):
                        st.caption('P3.0 deneyinin Üsküdar örneklerinde 8/24 arama limiti bulunuyor. '
                                   'Ana SoC sonuçları için P2.9 A* algoritmasını kullanıyoruz.')
                        st.markdown('**⚖️ SoC-uygun dengeli rota ve Pareto kümesi (P3.0)**')
                        st.caption('Bu hesap yol boyunca batarya rezervini ve %100 batarya doyumunu '
                                   'koruyarak süre–varış SoC dengesini inceler. Ana sekmedeki '
                                   'Pareto hesabından farklı olarak batarya SoC durumunu içerir.')
                        p30_zaman=st.slider('Dengeli rota için zaman önceliği (%)',
                                 min_value=0,max_value=100,value=50,step=5,key='p30_zaman')
                        if st.button('SoC-Pareto seçeneklerini hesapla',key='p30_hesapla'):
                            try:
                                with st.spinner('SoC-kısıtlı tam Pareto kümesi hesaplanıyor…'):
                                    H30=p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik)
                                    p30=soc_pareto_rotalari(H30,s,t,
                                       kapasite_kwh=p25_kap,baslangic_soc_yuzde=p25_soc,
                                       rezerv_soc_yuzde=p25_rez,max_labels=35000,
                                       max_expansions=30000,zaman_onceligi=.5)
                                    st.session_state['p30_rapor']=(p25_anahtar,p30)
                            except Exception as exc:
                                st.error('P3.0 SoC-Pareto hesabı başarısız: '+str(exc))
                        p30_res=st.session_state.get('p30_rapor')
                        if p30_res and p30_res[0]==p25_anahtar:
                            p30_data=p30_res[1]
                            if p30_data['durum']=='LIMIT_ASILDI':
                                st.warning('SoC-Pareto etiket/arama bütçesi doldu. Kısmi küme '
                                           'gösterilmiyor ve dengeli rota optimumluğu iddia edilmiyor.')
                            elif not p30_data['rotalar']:
                                st.warning('Bu senaryo için rezervi koruyan şarjsız Pareto rotası bulunamadı.')
                            else:
                                chosen=dengeli_soc_sec(p30_data['rotalar'],
                                               zaman_onceligi=p30_zaman/100.)
                                p30_yol=chosen['yol']
                                m1,m2,m3=st.columns(3)
                                m1.metric('Tam SoC-Pareto rota sayısı',p30_data['pareto_adet'])
                                m2.metric('Dengeli rota süresi',f"{chosen['sure_dk']:.2f} dk")
                                m3.metric('Dengeli varış SoC',f"%{chosen['varis_soc_yuzde']:.3f}")
                                points=pd.DataFrame([{
                                    'Süre (dk)':rr['sure_dk'],
                                    'Varış SoC (%)':rr['varis_soc_yuzde'],
                                    'Kaybolan rejenerasyon (Wh)':rr['depolanamayan_rejen_wh']
                                } for rr in p30_data['rotalar']])
                                st.scatter_chart(points,x='Süre (dk)',y='Varış SoC (%)')
                                st.dataframe(pd.DataFrame([
                                    {'Rota':'En hızlı',**{
                                        'Süre (dk)':p30_data['en_hizli']['sure_dk'],
                                        'Varış SoC (%)':p30_data['en_hizli']['varis_soc_yuzde']}},
                                    {'Rota':'Dengeli', 'Süre (dk)':chosen['sure_dk'],
                                        'Varış SoC (%)':chosen['varis_soc_yuzde']},
                                    {'Rota':'En ekonomik',
                                        'Süre (dk)':p30_data['en_ekonomik']['sure_dk'],
                                        'Varış SoC (%)':p30_data['en_ekonomik']['varis_soc_yuzde']}
                                ]),hide_index=True,use_container_width=True)
                                H30=p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik)
                                stress30=yol_soc_kontrolu(enerji_stres_grafi(H30,.2),
                                    p30_yol,kullanilabilir_kapasite_kwh=p25_kap,
                                    baslangic_soc_yuzde=p25_soc,rezerv_soc_yuzde=p25_rez)
                                if stress30.durum=='UYGUN':
                                    st.success('Seçilen dengeli rota, +%20 keşifsel enerji '
                                               'sapmasında da düğüm-sonu rezervi koruyor.')
                                else:
                                    st.warning('Seçilen dengeli rota, +%20 keşifsel enerji '
                                               'sapmasında rezervi koruyamıyor. Bu durum '
                                               'gerçek sürüş riski için istatistiksel ölçü değildir.')
                                st.caption('Zaman önceliği hesaplanan tam kümeden seçim yapar; '
                                           'kaydırıcı etiket aramasını tekrar başlatmaz. '
                                           'Şarj/kenar içi SoC ve canlı trafik yok.')
                    st.markdown('**Tek şarj duraklı aday planı**')
                    adlandirma={'DIREKT_UYGUN':'Şarjsız rota uygun',
                     'SARJLI_ADAY_SURE_AVANTAJLI':'Şarjlı aday incelenen şarjsız yollardan kısa',
                     'YALNIZ_SARJLI_ADAY':'Yalnız şarjlı aday bulundu',
                     'ROTA_BULUNAMADI':'Verilen istasyonlarla uygulanabilir yol bulunamadı'}
                    st.write('Değerlendirme:',adlandirma.get(plan['durum'],plan['durum']),
                             '· Denenen şarj hedefi sayısı:',plan['denenen_hedef_sayisi'])
                    secim=plan['secim']
                    if secim:
                        if plan['direkt']['uygun']:
                            delta_dk=secim['toplam_dakika']-plan['direkt']['sure_dk']
                            if delta_dk >= -1e-8:
                                st.info(f'Bilinen şarjsız uygulanabilir rota {plan["direkt"]["sure_dk"]:.2f} dk; '
                                        f'bu şarjlı aday +{max(0.,delta_dk):.2f} dk daha uzun. '
                                        'Şarj eklemek bu karşılaştırmada gerekli/avantajlı değil.')
                            else:
                                st.info(f'Şarjlı aday, incelenen şarjsız adaydan {-delta_dk:.2f} dk kısa. '
                                        'Bu küresel en hızlı rota kanıtı değildir.')
                        if secim['kaynak'].startswith('SENTETIK'):
                            st.warning('Gösterilen şarj noktası SENTETİKTİR. Gerçekte bir istasyon bulunduğu anlamına gelmez.')
                        else:
                            st.warning('OSM istasyon konumu doğrulanmamış adaydır; erişim, soket ve müsaitlik teyidi gerekir.')
                        y1,y2,y3=st.columns(3)
                        y1.metric('Şarjlı aday, toplam',f"{secim['toplam_dakika']:.2f} dk")
                        y2.metric('Şarj süresi',f"{secim['sarj_dakika']:.2f} dk")
                        y3.metric('Şarj sonrası hedef SoC',f"%{secim['sarj_hedef_soc']:.1f}")
                        st.caption(f"Aday kimliği: {secim['istasyon']} · Yol süresi: "
                                   f"{secim['yol_dakika']:.2f} dk · Hedefe varış: "
                                   f"%{secim['hedefe_varis_soc']:.2f} · "
                                   'Sabit/örnek şarj eğrisi, tek durak ve enerji-optimum bacaklar kullanılır.')
                        # Aynı seçilmiş bacak ve hedef SoC üzerinden şarj eğrisi etkisi.
                        # Rota yeniden optimize edilmez; yalnız süre karşılaştırılır.
                        st.markdown('**Aynı şarj hedefi için süre karşılaştırması**')
                        sarj_karsilastirma=[]
                        for kars_model in ('sabit','kademeli'):
                            model_dk=sarj_suresi_dk(p25_kap,secim['istasyona_varis_soc'],
                                secim['sarj_hedef_soc'],secim['sarj_gucu_kw'],
                                model=kars_model,baglanti_dk=p25_baglanti)
                            sarj_karsilastirma.append({'Şarj modeli':kars_model,
                                'Şarj süresi (dk)':round(model_dk,3),
                                'Toplam aday süresi (dk)':round(secim['yol_dakika']+model_dk,3)})
                        st.dataframe(pd.DataFrame(sarj_karsilastirma),hide_index=True,
                                     use_container_width=True)
                        if abs(sarj_karsilastirma[0]['Şarj süresi (dk)']-
                               sarj_karsilastirma[1]['Şarj süresi (dk)'])<1e-6:
                            st.caption('Bu şarj aralığında model güç azaltma eşikleri aşılmadığı '
                                       'için iki senaryo aynı süreyi üretiyor.')
                    elif not p25_csv and not p25_demo:
                        st.info('OSM şarj adayı bulunamadı. OSM sorgusu yapabilir, CSV ekleyebilir '
                                'veya sentetik istasyon demosunu açabilirsin.')
                    # Karşılaştırma haritası hem doğrudan hem şarjlı aday yollarını gösterir.
                    import folium
                    from evroute.pilot_servis import geometri_yolu
                    H=p25_graf(ad,sigma,p25_arac,p25_kap,p25_trafik)
                    konum=[float(H.nodes[s]['enlem']),float(H.nodes[s]['boylam'])]
                    harita=folium.Map(location=konum,zoom_start=12,tiles='OpenStreetMap')
                    p27_robust_yol=(p27_goster['yollar'].get(0.2)
                                      if p27_goster else None)
                    p28_hizli_yol=(p28_goster['hizli_yollar'].get(0.)
                                     if p28_goster else None)
                    for yol,color,ad_r in ((e['yol'],'green','Ekonomik'),
                                 (opt.get('yol') if opt['durum']=='UYGUN' else None,'purple','SoC-optimum'),
                                 (secim['rota1'] if secim else None,'orange','Şarj öncesi'),
                                 (secim['rota2'] if secim else None,'blue','Şarj sonrası'),
                                 (p27_robust_yol,'black','%20 stres - yeniden SoC-optimum'),
                                 (p28_hizli_yol,'darkred','SoC-uygun en hızlı (P2.9 A*)'),
                                 (p30_yol,'teal','SoC-uygun dengeli (P3.0)')):
                        if yol:
                            folium.PolyLine(geometri_yolu(H,yol,geometri_indeksi(ad)),
                                  color=color,weight=5,tooltip=ad_r).add_to(harita)
                    if secim:
                        n=secim['istasyon_dugumu']
                        folium.Marker([float(H.nodes[n]['enlem']),float(H.nodes[n]['boylam'])],
                            tooltip='Şarj adayı (yola eşleştirilmiş konum)',
                            icon=folium.Icon(color='orange',icon='flash')).add_to(harita)
                    st_folium(harita,height=400,returned_objects=[],
                         key='p25_map_'+hashlib.sha256(str(p25_anahtar).encode()).hexdigest()[:12])
                    if ist_ozet:
                        st.dataframe(pd.DataFrame(ist_ozet,columns=['İstasyon kimliği','OSM durumu','Yola uzaklık (m)']),
                                     hide_index=True,use_container_width=True)
                    st.caption('Şarj adayı sonucu gerçek servis/müsaitlik veya küresel en hızlı rota garantisi değildir.')
