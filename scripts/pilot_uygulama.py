"""EV-EcoRouting Streamlit v0.3 — model tabanlı rota karşılaştırma pilotu.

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
from evroute.pilot_servis import (ADLAR, SIGMALAR, DugumIndeksi,
    ana_bilesen_dugumleri, graf_ac, ornek_odler, rota_hesapla, oracle_dogrula)
from evroute.pilot_gorseller import (
    ROTA_RENKLERI, ROTA_SIRASI, dem_aralik_ozeti, dem_satirlari,
    karsilastirma_ozeti, karsilastirma_satirlari, profil_satirlari,
    harita_ciz, od_etiketleri, odak_rota_kodu, secili_rota_ozeti, rota_dugum_satirlari,
    sade_nokta_adi)

st.set_page_config(page_title='EV-EcoRouting | Pilot v0.3', page_icon='⚡', layout='wide')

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


def profil_grafigi(sonuc, tur: str):
    veri = pd.DataFrame(profil_satirlari(sonuc, tur))
    alan = 'Yükseklik (m)' if tur == 'yukseklik' else 'Kümülatif net enerji (Wh)'
    secenek = [ADLAR[k] for k in ROTA_SIRASI]
    renkler = [ROTA_RENKLERI[k] for k in ROTA_SIRASI]
    return (alt.Chart(veri).mark_line(strokeWidth=2.6, interpolate='linear').encode(
        x=alt.X('Mesafe (km):Q', title='Güzergâh boyunca mesafe (km)'),
        y=alt.Y('Değer:Q', title=alan, scale=alt.Scale(zero=False)),
        color=alt.Color('Rota:N', scale=alt.Scale(domain=secenek, range=renkler),
                        legend=alt.Legend(orient='top', title=None)),
        strokeDash=alt.StrokeDash('Rota:N',
            scale=alt.Scale(domain=secenek, range=[[1,0],[7,4],[1,0]]),legend=None),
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
    ters_basildi = st.button('↔ Gidiş / dönüş yönünü değiştir',
                            key='pilot_ters_btn', use_container_width=True)
    if ters_basildi:
        ters = not ters
        st.session_state['pilot_ters_yon'] = ters
    if ters:
        s, t = t, s
        bas_etiket, hedef_etiket = hedef_etiket, bas_etiket
    bas_etiket, hedef_etiket = sade_nokta_adi(bas_etiket), sade_nokta_adi(hedef_etiket)
    st.caption(f'**Başlangıç:** {bas_etiket}  |  **Varış:** {hedef_etiket}')

    sigma = st.selectbox('Yükseklik verisi', SIGMALAR, index=1,
        format_func=lambda x: 'Ham yükseklik verisi' if x == 0 else f'{x} m yumuşatma')
    st.caption('Yumuşatma mesafesi bir veri işleme ayarıdır; doğruluk ölçüsü değildir.')
    goster = st.button('Rotaları hesapla', type='primary', use_container_width=True) or ters_basildi
    st.divider()
    oncelik = st.radio('Haritada vurgula',
        ['Üç rota', ADLAR['hizli'], ADLAR['kisa'], ADLAR['eko']], horizontal=False,
        format_func=lambda secim: 'Üç rota birlikte' if secim == 'Üç rota' else secim)
    st.caption('Seçtiğin rota vurgulanır. Haritadaki katman menüsünden rotaları tek tek gizleyebilirsin.')
    st.divider()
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

# Görüntülenen etiketler, son hesaplanan yolun başlangıç/hedefiyle aynı kalır.
gorunen_baslangic, gorunen_hedef = st.session_state.get(
    'pilot_son_etiketler', (bas_etiket, hedef_etiket))

try:
    G = yukle(ad, sigma)
    with st.spinner('Rotalar hesaplanıyor…'):
        sonuc = hesapla(ad, sigma, s, t, True)
except Exception as exc:
    st.error(f'Rota hesabı başarısız: {exc}')
    st.stop()

routes = sonuc['rotalar']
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
              key=f'pilot_v03_{s}_{t}_{sigma}_{oncelik}')
    st.caption('Kırmızı: en hızlı · Gri kesikli: en kısa · Yeşil: en ekonomik. Çizimler OpenStreetMap yol geometrilerini izler.')
with sag:
    st.subheader('Seçilen rota')
    odak = odak_rota_kodu(oncelik)
    secili = secili_rota_ozeti(sonuc, odak)
    st.markdown(f"**Rota:** {ADLAR[odak]}")
    if oncelik == 'Üç rota':
        st.caption('Üç rota açıkken burada en ekonomik rotanın bilgileri gösterilir.')
    st.markdown(f"**Başlangıç:** {gorunen_baslangic}")
    st.markdown(f"**Varış:** {gorunen_hedef}")
    st.metric('Tahmini net enerji', f"{secili['enerji_wh']:.1f} Wh")
    k1, k2 = st.columns(2)
    k1.metric('Mesafe', f"{secili['mesafe_km']:.2f} km")
    k2.metric('Süre', f"{secili['sure_dk']:.2f} dk")
    k3, k4 = st.columns(2)
    k3.metric('Enerji / km', f"{secili['wh_km']:.1f} Wh/km")
    k4.metric('En yüksek eğim', f"%{secili['max_egim_yuzde']:.1f}")
    st.caption(f"Geri kazanım hesaplanan kenar: {secili['negatif_kenar']} · A* tarafından incelenen düğüm: {secili['ziyaret_edilen']:,}")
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

sek_graf, sek_dem, sek_oracle, sek_uyari = st.tabs([
    '📈 Grafikler', '🌄 Yükseklik verisi', '✓ Algoritma kontrolü', 'ℹ️ Yöntem ve sınırlamalar'])

with sek_graf:
    st.markdown('**Yol boyunca yükseklik**')
    st.altair_chart(profil_grafigi(sonuc, 'yukseklik'), width='stretch')
    st.caption('Yükseklikler kavşak/düğüm noktalarından hesaplanmıştır; doğrudan yol yüzeyinde ölçüm yapılmamıştır.')
    st.markdown('**Yol boyunca biriken net enerji**')
    st.altair_chart(profil_grafigi(sonuc, 'enerji'), width='stretch')
    st.caption('Eğrinin aşağı indiği bölümlerde model net enerji geri kazanımı hesaplar. Bataryanın doluluk sınırı bu hesapta yoktur.')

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
- **Geliştirilmekte olanlar:** Dengeli çok amaçlı rota, batarya doluluğuna göre planlama, şarj durağı ve birleşik İstanbul yol ağı.
''')

st.caption('EV-EcoRouting pilot v0.3')
