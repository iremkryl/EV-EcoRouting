"""EV-EcoRouting Streamlit v0.5.2 — model tabanlı rota karşılaştırma pilotu.

Başlat: python -m streamlit run scripts/pilot_uygulama.py
Mevcut graf/pickle/enerji motoru değiştirilmez; P0.5 ana model kararı bekleniyor.
"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))

import altair as alt
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from evroute.kenar_profili import ham_geometri_indeksi
from evroute.pilot_dengeli import dengeli_rota_hesapla
from evroute.pilot_yon_secimi import ters_ornek_indeksi
from evroute.pilot_servis import (ADLAR, SIGMALAR, DugumIndeksi,
    ana_bilesen_dugumleri, graf_ac, ornek_odler, rota_hesapla, oracle_dogrula)
from evroute.pilot_gorseller import (
    ROTA_RENKLERI, rota_sirasi, dem_aralik_ozeti, dem_satirlari,
    karsilastirma_ozeti, karsilastirma_satirlari, profil_satirlari,
    harita_ciz, od_etiketleri, odak_rota_kodu, secili_rota_ozeti, rota_dugum_satirlari,
    sade_nokta_adi)

st.set_page_config(page_title='EV-EcoRouting | Pilot v0.5.1', page_icon='⚡', layout='wide')

@st.cache_resource(show_spinner='Enerji grafları yükleniyor…')
def yukle(ad: str, sigma: int):
    return graf_ac(ROOT / 'data' / 'processed' / f'{ad}_enerji_dem{sigma}.pkl')

@st.cache_resource(show_spinner='OSM yol geometrileri yükleniyor…')
def geometri_indeksi(ad: str):
    return ham_geometri_indeksi(ROOT / 'data' / 'raw' / f'{ad}_yol_agi.graphml')

@st.cache_resource(show_spinner=False)
def scc_ve_indeks(ad: str):
    G = yukle(ad, 0)
    scc = ana_bilesen_dugumleri(G)
    return scc, DugumIndeksi.olustur(G, scc)

@st.cache_data(show_spinner=False, max_entries=100)
def hesapla(ad: str, sigma: int, s, t, geometri: bool):
    """Harita görünürlüğü ve grafik seçimlerinde A* hesaplarını tekrarlama."""
    G = yukle(ad, sigma)
    idx = geometri_indeksi(ad) if geometri else None
    return rota_hesapla(G, s, t, idx)

@st.cache_data(show_spinner=False, max_entries=40)
def oracle_hesapla(ad: str, sigma: int, s, t, yol: tuple):
    return oracle_dogrula(yukle(ad, sigma), s, t, yol)


@st.cache_data(show_spinner=False, max_entries=40)
def dengeli_hesapla(ad: str, sigma: int, s, t):
    return dengeli_rota_hesapla(
        yukle(ad, sigma), s, t, geometri_indeksi(ad),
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
uygun_ilceler = [x for x in ('uskudar','kadikoy')
                if (ROOT/'data'/'processed'/f'{x}_enerji_dem0.pkl').exists()
                and (ROOT/'data'/'raw'/f'{x}_yol_agi.graphml').exists()]
if not uygun_ilceler:
    uygun_ilceler=['uskudar']
def ilce_degisti():
    for k in ('pilot_son_secim','pilot_son_etiketler','pilot_son_oracle','p24_rapor'):
        st.session_state.pop(k,None)
    st.session_state['pilot_ters_yon']=False
ad = st.sidebar.selectbox('Pilot ilçe', uygun_ilceler,
        format_func=lambda x:{'uskudar':'Üsküdar','kadikoy':'Kadıköy'}[x],
        key='pilot_ilce',on_change=ilce_degisti)
st.caption(f'{ad.title()} · OpenStreetMap yol ağı · Copernicus GLO-30 · '
           'Ana rota paneli L1 referans araç; araç/SoC senaryoları ayrı sekmede')

try:
    scc, idx = scc_ve_indeks(ad)
    G0 = yukle(ad, 0)
    examples = ornek_odler(G0, scc)
except Exception as exc:
    st.error(f'Gerekli pilot graf dosyaları yüklenemedi: {exc}')
    st.code('python scripts\\gercek_enerji_grafi_olustur.py --ad uskudar')
    st.stop()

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

    sec = st.selectbox('Hazır güzergâh', range(len(examples)),
        format_func=lambda i: examples[i][0], key='pilot_ornek_senaryo',
        on_change=yon_sifirla) if examples else None
    serbest = st.checkbox('Koordinat girerek seç', value=False,
                          key='pilot_serbest_secim', on_change=yon_sifirla)
    if serbest:
        st.caption('Girilen konumlar yol ağındaki en yakın düğümle eşleştirilir. Adres sorgulaması yapılmaz.')
        lat1 = st.number_input('Başlangıç enlemi', value=41.025, format='%.6f')
        lon1 = st.number_input('Başlangıç boylamı', value=29.030, format='%.6f')
        lat2 = st.number_input('Hedef enlemi', value=41.015, format='%.6f')
        lon2 = st.number_input('Hedef boylamı', value=29.080, format='%.6f')
        try:
            s, ds = idx.en_yakin_latlon(lat1, lon1)
            t, dt = idx.en_yakin_latlon(lat2, lon2)
            st.caption(f'En yakın düğüme mesafe: {ds:.0f} m / {dt:.0f} m')
            if max(ds, dt) > 1000:
                st.warning('En az bir koordinat çalışma bölgesinden uzak.')
        except ValueError as exc:
            st.error(str(exc)); st.stop()
    elif sec is not None:
        _, s, t = examples[sec]
    else:
        st.warning('Örnek rota bulunamadı.'); st.stop()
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

    sigma = st.selectbox('Yükseklik verisi', SIGMALAR, index=1,
        format_func=lambda x: 'Ham yükseklik verisi' if x == 0 else f'{x} m yumuşatma')
    st.caption('Yumuşatma mesafesi bir veri işleme ayarıdır; doğruluk ölçüsü değildir.')
    yon_degisim_istegi = st.session_state.pop('pilot_yon_hesapla', False)
    hesapla_basildi = st.button('Rotaları hesapla', type='primary', use_container_width=True)
    goster = hesapla_basildi or yon_degisim_istegi
    iste_pareto = st.checkbox('Dengeli rotayı hesapla (deneysel)', value=False,
                             help='İki amaçlı Pareto kümesinden dengeli seçenek seçilir. Sınır aşılırsa rota gösterilmez.')
    st.caption('Bu bölüm L1 referans rota motorudur. SoC, trafik ve şarj adayı deneyleri için 🔋 sekmesini açın.')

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
        sonuc = hesapla(ad, sigma, s, t, True)
    if (sonuc.get('baslangic'), sonuc.get('hedef')) != (s, t):
        st.error('Hesaplanan güzergâhın başlangıç ve varış düğümleri seçiminizle uyuşmuyor.')
        st.stop()
except Exception as exc:
    st.error(f'Rota hesabı başarısız: {exc}')
    st.stop()

pareto_bilgi = None
# Sol panel ve sağ panel aynı doğrulanmış hesaplamanın etiketlerini kullanır.
# Eski/uyuşmayan seçim varsa yukarıdaki st.stop() nedeniyle bu alan boş kalır.
yon_etiketi_alani.caption(
    f'**Başlangıç:** {gorunen_baslangic}  |  **Varış:** {gorunen_hedef}')

if iste_pareto:
    try:
        with st.spinner('Dengeli rota ve Pareto kümesi doğrulanıyor…'):
            pareto_bilgi = dengeli_hesapla(ad, sigma, s, t)
        if pareto_bilgi['durum'] == 'DOGRULANDI':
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
               + ' Çizimler OpenStreetMap geometrilerini izler.')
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
    ziyaret_etiketi = 'Pareto aramasında genişleyen etiket' if odak=='denge' else 'A* tarafından incelenen düğüm'
    st.caption(f"Geri kazanım hesaplanan kenar: {secili['negatif_kenar']} · {ziyaret_etiketi}: {secili['ziyaret_edilen']:,}")
    st.caption(f"Yükseklik verisi: {'Ham DEM' if sigma==0 else f'{sigma} m yumuşatma'} · Model: uç-nokta")
    with st.expander('Teknik düğüm kimlikleri'):
        st.code(f'Başlangıç: {s}\nHedef: {t}')
    st.info('Enerji değerleri hesaplamadır; araçla yapılmış bir yol testinin sonucu değildir.', icon='ℹ️')

st.subheader('Rota karşılaştırması')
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
    '✓ Algoritma kontrolü', 'ℹ️ Yöntem ve sınırlamalar', '🔋 Araç–SoC–trafik'])

with sek_graf:
    st.markdown('**Yol boyunca yükseklik**')
    st.altair_chart(profil_grafigi(sonuc, 'yukseklik'), width='stretch')
    st.caption('Yükseklikler kavşak/düğüm noktalarından hesaplanmıştır; doğrudan yol yüzeyinde ölçüm yapılmamıştır.')
    st.markdown('**Yol boyunca biriken net enerji**')
    st.altair_chart(profil_grafigi(sonuc, 'enerji'), width='stretch')
    st.caption('Eğrinin aşağı indiği bölümlerde model net enerji geri kazanımı hesaplar. Bataryanın doluluk sınırı bu hesapta yoktur.')

with sek_pareto:
    if pareto_bilgi and pareto_bilgi['durum'] == 'DOGRULANDI':
        st.metric('Doğrulanan Pareto seçenekleri', pareto_bilgi['pareto_adet'])
        p1, p2 = st.columns(2)
        p1.metric('Dengeli rotanın enerji farkı', f"{pareto_bilgi['dengeli_tasarruf_wh']:.1f} Wh")
        p2.metric('En hızlıya göre ek süre', f"{pareto_bilgi['dengeli_ek_sure_dk']*60:.1f} sn")
        if pareto_bilgi['tek_secenek']:
            st.info('Bu başlangıç ve hedef için Pareto kümesinde tek seçenek var. '
                    'Dengeli, en hızlı ve en ekonomik rota aynı olabilir.')
        elif tuple(routes['denge']['yol']) in (tuple(routes['hizli']['yol']), tuple(routes['eko']['yol'])):
            st.info('Dengeli seçilen rota, uç seçeneklerden biriyle çakışıyor.')
        points = pd.DataFrame(pareto_bilgi['noktalar'])
        grafik = (alt.Chart(points).mark_circle(size=95).encode(
            x=alt.X('Süre (dk):Q', scale=alt.Scale(zero=False)),
            y=alt.Y('Enerji (Wh):Q', scale=alt.Scale(zero=False)),
            color=alt.Color('Tür:N', scale=alt.Scale(domain=['Dengeli rota', 'Diğer Pareto rotası'],
                range=[ROTA_RENKLERI['denge'], '#94A3B8']), title=None),
            tooltip=['Tür:N', alt.Tooltip('Süre (dk):Q', format='.3f'),
                     alt.Tooltip('Enerji (Wh):Q', format='.2f')]
        ).properties(height=330))
        st.altair_chart(grafik, width='stretch')
        st.caption('Dengeli seçenek, normalize zaman ve enerji pişmanlığını eşit önemseyen '
                   'geçici uzlaşma kuralıyla seçilir; nihai ağırlık tercihi değildir.')
    else:
        st.info('Pareto seçeneklerini görmek için sol taraftan “Dengeli rotayı hesapla” seçimini aç.')

with sek_dem:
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
    st.caption('Bu kontrol, seçilen enerji modeli için en düşük maliyetli rotayı bulup bulmadığımızı sınar; gerçek tüketimi ölçmez.')
    if st.button('Ekonomik rotayı Bellman-Ford ile kontrol et', key='oracle_v03'):
        with st.spinner('Bellman-Ford bağımsız kontrolü çalışıyor…'):
            try:
                oracle = oracle_hesapla(ad, sigma, s, t, tuple(routes['eko']['yol']))
                st.session_state['pilot_son_oracle'] = (ad, s, t, sigma, oracle)
            except Exception as exc:
                st.error(f'Oracle doğrulaması başarısız: {exc}')
    if 'pilot_son_oracle' in st.session_state:
        ada, sa, ta, sm, oracle = st.session_state['pilot_son_oracle']
        if (ada, sa, ta, sm) == (ad, s, t, sigma):
            if oracle['esit']:
                st.success('A* ve Bellman-Ford aynı minimum enerji maliyetini hesapladı.')
            else:
                st.error('Algoritma maliyetleri uyuşmuyor. Bu rota doğrulanmış sayılmamalı!')
            e1, e2 = st.columns(2)
            e1.metric('A* sonucu', f"{oracle['astar_j']/3600.:.5f} Wh")
            e2.metric('Bellman-Ford sonucu', f"{oracle['bellman_ford_j']/3600.:.5f} Wh")
            st.caption(f"Mutlak fark: {abs(oracle['astar_j']-oracle['bellman_ford_j']):.6g} J")

with sek_uyari:
    st.markdown('**Hesaplama yöntemi ve sınırlar**')
    st.markdown('''
- **Enerji hesabı:** Yol bölümlerinin tahmini batarya enerjileri toplanır. Kullanılan araç parametreleri referans değerlerdir.
- **Yükseklik:** Copernicus GLO-30 kentsel yüzey verisidir. Yol kotunu, özellikle köprü ve tünellerde, kesin olarak göstermeyebilir.
- **Hız:** Ana rota görünümünde serbest akış tahmini hızları kullanılır. Deney sekmesindeki trafik katsayıları canlı trafik veya dur-kalk modeli değildir.
- **Batarya:** Ana rota sekmesindeki üç temel yol SoC kullanmaz. 🔋 deney sekmesinde SoC-farkında rota seçimi ve tek şarj adayı karşılaştırması vardır.
- **Model seçimi:** Şimdilik uç-nokta enerji modeli kullanılır. Profil modelleriyle karşılaştırma deneyleri tamamlanmış, ana modelin nihai seçimi yapılmamıştır.
- **Farklı yükseklik seçenekleri:** Görülen min–maks değerler veri duyarlılığıdır; istatistiksel güven aralığı değildir.
- **Algoritma kontrolü:** Bellman-Ford eşleşmesi hesaplanan minimumu doğrular; bir elektrikli araçta ölçülen tüketimi değil.
- **Dengeli rota (deneysel):** Tam Pareto kümesinden seçilir; 25.000 etiket veya 30 saniye sınırı aşılırsa eksik rota gösterilmez. Seçim kuralı danışman onayı bekler.
- **Geliştirilmekte olanlar:** Gerçek istasyon uygunluğu ve güç eğrileri, doğrulanmış araç tüketimi, dur-kalk ve genişletilmiş İstanbul ağı.
''')

st.caption('EV-EcoRouting pilot v0.5.2 · Hesaplama yerel; harita altlığı ve isteğe bağlı OSM istasyon sorgusu internet ister.')


# P2.5: bağımsız senaryo sekmesi; ana referans rotalara dokunmaz.
with sek_p24:
    import hashlib
    from evroute.p2_4_entegrasyon import (KAPASITELER, TRAFIK, arac_olustur,
         trafik_senaryosu_grafi, senaryo_grafi_od, istasyon_eslestir, osm_indir)
    from evroute.p2_5_sarj_karar import (sarj_ve_direkt_karsilastir,
         sentetik_demo_istasyonu, soc_profil_noktalari,sarj_modeli_degistir, sarj_suresi_dk)
    from evroute.p2_6_saglamlik import rota_soc_dayaniklilik
    st.subheader('Araç, SoC, trafik ve şarj durağı senaryoları')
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
    p25_imza=hashlib.sha256(p25_csv.encode('utf-8')).hexdigest() if p25_csv else ''
    p25_anahtar=(ad,sigma,s,t,p25_arac,p25_kap,p25_trafik,p25_soc,
                 p25_rez,p25_model,p25_baglanti,p25_demo,p25_imza)

    if st.button('Enerji + SoC + trafik + şarj karşılaştırmasını hesapla',
                 type='primary',key='p25_hesapla'):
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
            for yol,color,ad_r in ((e['yol'],'green','Ekonomik'),
                         (opt.get('yol') if opt['durum']=='UYGUN' else None,'purple','SoC-optimum'),
                         (secim['rota1'] if secim else None,'orange','Şarj öncesi'),
                         (secim['rota2'] if secim else None,'blue','Şarj sonrası')):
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
