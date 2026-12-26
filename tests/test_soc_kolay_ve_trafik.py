from __future__ import annotations
import ast
from pathlib import Path
import sys
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from evroute.soc_kolay_ui import (TRAFIK_ADLARI,ARAC_ADLARI,
    trafik_anlatimi,rota_secim_satirlari,rota_hizlari_dogrula)
from evroute.p2_4_entegrasyon import (arac_olustur,trafik_senaryosu_grafi)
from bitirme_soc_kabul_testi import ornek_graf,sentetik_kontrol

@pytest.mark.parametrize('trafik',('serbest','orta','yogun'))
def test_trafik_modeli_katsayi_sure(trafik):
    G=ornek_graf()
    H=trafik_senaryosu_grafi(G,arac_olustur('referans',50),trafik)
    result=rota_hizlari_dogrula(G,H,trafik,arac_olustur('referans',50))
    assert result['dogrulanan_kenar']==6


def test_senaryo_donusu_ve_idempotans():
    G=ornek_graf();a=arac_olustur('referans',50)
    middle=trafik_senaryosu_grafi(G,a,'orta')
    again=trafik_senaryosu_grafi(middle,a,'orta')
    heavy=trafik_senaryosu_grafi(middle,a,'yogun')
    assert middle[0][1]['hiz_kmh']==again[0][1]['hiz_kmh']==21
    assert heavy[0][1]['hiz_kmh']==13.5
    assert G[0][1]['hiz_kmh']==30


def test_otomatik_kabul_senaryosu():
    assert sentetik_kontrol()


def test_kolay_ekran_eski_arastirmayi_gizler():
    s=(ROOT/'scripts/pilot_uygulama.py').read_text('utf-8')
    ast.parse(s)
    assert "with sek_p24:" in s
    assert "kolay_soc_panel(" in s
    assert "if st.checkbox('Gelişmiş araştırma ekranını aç" in s
    assert "🔋 Batarya ve SoC" in s


def test_trafik_etiketleri_canli_olmayan():
    from evroute.p2_4_entegrasyon import TRAFIK
    assert set(TRAFIK_ADLARI) == set(TRAFIK) == {'serbest', 'orta', 'yogun'}
    assert set(ARAC_ADLARI) == {'referans', 'tesla', 'togg'}
    assert all(isinstance(v, str) and v.strip() for v in TRAFIK_ADLARI.values())
    assert len(set(TRAFIK_ADLARI.values())) == 3
    assert all(isinstance(trafik_anlatimi(k), str) and trafik_anlatimi(k).strip() for k in TRAFIK)
    for k in ('orta', 'yogun'):
        anlatim = trafik_anlatimi(k)
        assert str(round(100 * TRAFIK[k]['ana'])) in anlatim
        assert str(round(100 * TRAFIK[k]['yerel'])) in anlatim
    with pytest.raises(ValueError):
        trafik_anlatimi('realtime')


def test_kullanici_ozeti_yalniz_uygun_yol():
    a={'soc_opt':{'durum':'UYGUN','sure_dk':12.4,'varis_soc_yuzde':25.1}}
    h={'sonuclar':[{'sapma_yuzde':0,'hizli_durum':'UYGUN','hizli_dk':10.,'hizli_varis_soc':24.9}]}
    rows=rota_secim_satirlari(a,h)
    assert rows[0]['Sonuç']=='Uygun' and rows[1]['Süre (dk)']==10.
    a['soc_opt']={'durum':'ROTA_YOK'}
    h['sonuclar'][0]['hizli_durum']='LIMIT_ASILDI'
    rows=rota_secim_satirlari(a,h)
    assert rows[0]['Süre (dk)'] is None and rows[1]['Sonuç']=='Hesaplama sınırı'
    with pytest.raises(ValueError):rota_secim_satirlari(a,{'sonuclar':[]})


def test_uygulama_dosyalarinda_saglam_syntax():
    for p in ('src/evroute/soc_kolay_ui.py','scripts/bitirme_soc_kabul_testi.py'):
        ast.parse((ROOT/p).read_text('utf-8'))


def test_yeni_ekran_tam_hesapla_ve_harita_hata_tolere_et(monkeypatch,tmp_path):
    """Streamlit sunucusu olmadan tıkla/hesapla akışının kontrolü."""
    import sys
    from types import SimpleNamespace
    from evroute.soc_kolay_ui import kolay_soc_panel
    class FakeUI:
        def __init__(self):
            self.session_state={}
            self.messages=[]
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def form(self,*args,**kwargs):return self
        def columns(self,n):return (self,)*n
        def expander(self,*args,**kwargs):return self
        def spinner(self,*args,**kwargs):return self
        def selectbox(self,label,options,**kwargs):return tuple(options)[0]
        def slider(self,label,min_value,max_value,value,*args,**kwargs):return value
        def checkbox(self,*args,**kwargs):return False
        def form_submit_button(self,*args,**kwargs):return True
        def progress(self,*args,**kwargs):pass
        def dataframe(self,*args,**kwargs):pass
        def metric(self,*args,**kwargs):pass
        def divider(self,*args,**kwargs):pass
        def __getattr__(self,name):
            if name in {'subheader','caption','info','success','warning','error','markdown','write'}:
                def f(*args,**kwargs):self.messages.append((name,args));return None
                return f
            raise AttributeError(name)
    fake=FakeUI()
    monkeypatch.setitem(sys.modules,'streamlit',fake)
    called=[]
    def no_geometry(ad):
        called.append(ad)
        raise RuntimeError('Geometri yok (test için)')
    kolay_soc_panel(ad='uskudar',sigma=30,kaynak=0,hedef=2,
        root=tmp_path,graf_yukle=lambda ad,sm:ornek_graf(),
        baslangic_adi='Başlangıç',varis_adi='Varış',
        geometri_al=no_geometry,st_folium=lambda *a,**k:None)
    assert 'kolay_sonuc' in fake.session_state
    assert fake.session_state['kolay_sonuc'][4]['durum']=='UYGUN'
    assert any(name=='success' for name,args in fake.messages)
    assert any(name=='warning' for name,args in fake.messages)  # Harita bağımlılığı yokken çökmüyor
    assert called==['uskudar']


@pytest.mark.parametrize('trafik', ('serbest', 'orta', 'yogun'))
@pytest.mark.parametrize('dh_m', (80.0, -80.0))
def test_trafik_dogrulama_egimli_yolda_sure(trafik, dh_m):
    """Regresyon: gerçek DEM kenarları düz değildir, süre hypot(L,dh)/v'dir."""
    import math
    G=ornek_graf()
    G[0][1]['dh_m']=dh_m
    arac=arac_olustur('referans',50.)
    H=trafik_senaryosu_grafi(G,arac,trafik)
    assert rota_hizlari_dogrula(G,H,trafik,arac)['dogrulanan_kenar']==6
    actual=H[0][1]['sure_s']
    v_ms=H[0][1]['hiz_kmh']/3.6
    assert math.isclose(actual,math.hypot(500.,dh_m)/v_ms)
    assert actual>500./v_ms
    assert G[0][1]['dh_m']==dh_m and G[0][1]['hiz_kmh']==30.


def test_trafik_dogrulama_gercek_sure_hatasini_yakalar():
    G=ornek_graf()
    G[0][1]['dh_m']=90.
    arac=arac_olustur('referans',50.)
    H=trafik_senaryosu_grafi(G,arac,'orta')
    H[0][1]['sure_s'] *= 1.05
    with pytest.raises(AssertionError,match='trafik süre hesabı yanlış'):
        rota_hizlari_dogrula(G,H,'orta',arac)


def test_trafik_dogrulama_gercek_enerji_hatasini_yakalar():
    G=ornek_graf()
    G[0][1]['dh_m']=-90.
    arac=arac_olustur('referans',50.)
    H=trafik_senaryosu_grafi(G,arac,'yogun')
    H[0][1]['batarya_j'] += 1000.
    with pytest.raises(AssertionError,match='trafik enerji hesabı yanlış'):
        rota_hizlari_dogrula(G,H,'yogun',arac)
