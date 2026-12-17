"""EV-EcoRouting Streamlit v0.4.2 — model tabanlı rota karşılaştırma pilotu.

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
from evroute.pilot_servis import (ADLAR, SIGMALAR, DugumIndeksi,
    ana_bilesen_dugumleri, graf_ac, ornek_odler, rota_hesapla, oracle_dogrula)
from evroute.pilot_gorseller import (
    ROTA_RENKLERI, rota_sirasi, dem_aralik_ozeti, dem_satirlari,
    karsilastirma_ozeti, karsilastirma_satirlari, profil_satirlari,
    harita_ciz, od_etiketleri, odak_rota_kodu, secili_rota_ozeti, rota_dugum_satirlari,
    sade_nokta_adi)

st.set_page_config(page_title='EV-EcoRouting | Pilot v0.4.2', page_icon='⚡', layout='wide')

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
st.caption('Üsküdar · OpenStreetMap yol ağı · Copernicus GLO-30 yükseklik verisi · Referans araç · Uç-nokta modeli')

try:
    ad = 'uskudar'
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
    st.caption('Batarya doluluğuna göre yönlendirme ve şarj durağı planlama henüz eklenmedi.')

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
    k3.metric('Enerji / km', f"{secili['wh_km']:.1f} Wh/km")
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

sek_graf, sek_pareto, sek_dem, sek_oracle, sek_uyari = st.tabs([
    '📈 Grafikler', '⚖️ Zaman–enerji dengesi', '🌄 Yükseklik verisi',
    '✓ Algoritma kontrolü', 'ℹ️ Yöntem ve sınırlamalar'])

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
- **Hız:** Yol sınıfına göre belirlenen tahmini hızlar kullanılır. Trafik yoğunluğu, trafik ışıkları ve beklemeler hesaba katılmaz.
- **Batarya:** Doluluk sınırı, başlangıç şarj seviyesi ve şarj durağı bu sürümde rota seçimini etkilemez.
- **Model seçimi:** Şimdilik uç-nokta enerji modeli kullanılır. Profil modelleriyle karşılaştırma deneyleri tamamlanmış, ana modelin nihai seçimi yapılmamıştır.
- **Farklı yükseklik seçenekleri:** Görülen min–maks değerler veri duyarlılığıdır; istatistiksel güven aralığı değildir.
- **Algoritma kontrolü:** Bellman-Ford eşleşmesi hesaplanan minimumu doğrular; bir elektrikli araçta ölçülen tüketimi değil.
- **Dengeli rota (deneysel):** Tam Pareto kümesinden seçilir; 25.000 etiket veya 30 saniye sınırı aşılırsa eksik rota gösterilmez. Seçim kuralı danışman onayı bekler.
- **Geliştirilmekte olanlar:** Batarya doluluğuna göre planlama, şarj durağı ve birleşik İstanbul yol ağı.
''')

st.caption('EV-EcoRouting pilot v0.4.2 · Rotalar bilgisayarında hesaplanır. Harita altlığı için internet gerekir.')
