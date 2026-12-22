from pathlib import Path
import ast
import sys
import math
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from p3_1_kavsak_dur_kalk_dogrulama import ornek_kavsak_grafi, denetle
from evroute.kavsak_modeli import (kavsak_turleri, kavsak_ek_maliyeti,
    dur_kalk_senaryosu_grafi, rota_kavsak_ozeti)
from evroute.p2_4_entegrasyon import arac_olustur, trafik_senaryosu_grafi, senaryo_grafi_od
from evroute.enerji_modeli import REFERANS_ARAC

def test_kavsak_kinetik_ve_bekleme_birimleri():
    a=REFERANS_ARAC
    d=kavsak_ek_maliyeti(a,10.,'orta','olasi_kavsak')
    assert d['bekleme_s']==pytest.approx(.35*12)
    assert d['bekleme_j']==pytest.approx(.35*12*500)
    assert d['dur_kalk_j']==pytest.approx(.35*.5*1800*10**2*(1/.9-.65))
    assert d['kavsak_ek_j']==pytest.approx(d['dur_kalk_j']+d['bekleme_j'])

def test_kavsak_yonlu_komsuluk_cift_sayilmaz():
    G=ornek_kavsak_grafi()
    assert kavsak_turleri(G)=={0:'yok',1:'olasi_kavsak',2:'yok',3:'yok'}
    G.add_edge(1,0);G.add_edge(2,1)
    assert kavsak_turleri(G)[0]=='yok'
    assert kavsak_turleri(G)[1]=='olasi_kavsak'
    G.nodes[2]['highway']='traffic_signals'
    assert kavsak_turleri(G)[2]=='isik'
    G.nodes[3]['highway']='stop'
    assert kavsak_turleri(G)[3]=='dur'

@pytest.mark.parametrize('trafik',['serbest','orta','yogun'])
def test_ek_model_topoloji_idempotans_kapama(trafik):
    G=ornek_kavsak_grafi();a=REFERANS_ARAC
    B=trafik_senaryosu_grafi(G,a,trafik)
    H=dur_kalk_senaryosu_grafi(G,a,trafik)
    H2=dur_kalk_senaryosu_grafi(H,a,trafik)
    K=dur_kalk_senaryosu_grafi(H,a,trafik,etkin=False)
    assert set(G.edges)==set(H.edges)
    for u,v in G.edges:
        assert G[u][v]['batarya_j']==0. and 'bekleme_s' not in G[u][v]
        assert H[u][v]==H2[u][v]
        assert K[u][v]['batarya_j']==B[u][v]['batarya_j']
        assert K[u][v]['sure_s']==B[u][v]['sure_s']
        assert H[u][v]['batarya_j']>=B[u][v]['batarya_j']
        assert H[u][v]['sure_s']>=B[u][v]['sure_s']
    assert H[0][1]['bekleme_s']>0 and H[1][2]['bekleme_s']==0

def test_otoyol_birlesimi_kavsak_degildir():
    G=ornek_kavsak_grafi();G[0][1]['highway']='motorway'
    H=dur_kalk_senaryosu_grafi(G,REFERANS_ARAC,'yogun')
    assert H[0][1]['kavsak_turu']=='yok'
    assert H[0][1]['kavsak_ek_j']==0

def test_egimli_kenarda_hareket_suresi_degisken():
    G=ornek_kavsak_grafi();G[0][1]['dh_m']=-25.
    H=dur_kalk_senaryosu_grafi(G,REFERANS_ARAC,'orta')
    d=H[0][1]
    assert d['hareket_s']==pytest.approx(math.hypot(100,25)/(d['hiz_kmh']/3.6))
    assert d['sure_s']==pytest.approx(d['hareket_s']+d['bekleme_s'])

def test_kavsak_maliyeti_rotayi_ve_soc_uygunlugunu_degistirir():
    G=ornek_kavsak_grafi();a=arac_olustur('referans',50.)
    B=trafik_senaryosu_grafi(G,a,'yogun')
    H=dur_kalk_senaryosu_grafi(G,a,'yogun')
    base=senaryo_grafi_od(B,0,2,a,25.,20.)
    new=senaryo_grafi_od(H,0,2,a,25.,20.)
    assert base['hizli']['yol']==(0,1,2)
    assert new['hizli']['yol']==(0,2)
    assert base['eko']['yol']==(0,1,2)
    assert new['eko']['yol']==(0,2)
    budget=(base['eko']['enerji_wh']+new['eko']['enerji_wh'])/2
    soc=20.+budget/(a.kullanilabilir_kapasite_kwh*10)
    assert senaryo_grafi_od(B,0,2,a,soc,20.)['soc_opt']['durum']=='UYGUN'
    assert senaryo_grafi_od(H,0,2,a,soc,20.)['soc_opt']['durum']=='ROTA_YOK'
    r=rota_kavsak_ozeti(H,(0,1,2))
    assert r['bekleme_dk']>0 and r['ek_enerji_wh']>0

def test_senaryo_kontrolu():
    r=denetle(ornek_kavsak_grafi(),0,2,'sentetik')
    assert len(r)==3 and all(x['soc_eko']=='UYGUN' for x in r)

def test_sade_ekran_arsivden_ayri():
    t=ast.parse((ROOT/'scripts/pilot_uygulama.py').read_text('utf-8'))
    kosul=next(n for n in ast.walk(t) if isinstance(n,ast.If) and
              '--teknik-arsiv' in ast.unparse(n.test))
    assert any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and
               n.func.id=='kolay_soc_panel' for x in kosul.body for n in ast.walk(x))
    assert not any(isinstance(n,ast.Name) and n.id=='kolay_soc_panel'
                   for x in kosul.orelse for n in ast.walk(x))
    ui=(ROOT/'src/evroute/soc_kolay_ui.py').read_text('utf-8')
    assert ui.count('st.form(')==1 and ui.count('st.form_submit_button(')==1

def test_ui_gercek_streamlit_formu(tmp_path):
    from streamlit.testing.v1 import AppTest
    code=f"""
from pathlib import Path
from p3_1_kavsak_dur_kalk_dogrulama import ornek_kavsak_grafi
from evroute.soc_kolay_ui import kolay_soc_panel
kolay_soc_panel(ad='uskudar',sigma=30,kaynak=0,hedef=2,root=Path({str(tmp_path)!r}),
 graf_yukle=lambda *a:ornek_kavsak_grafi(),baslangic_adi='A',varis_adi='B',
 geometri_al=lambda a:None,st_folium=lambda *a,**k:None)
"""
    app=AppTest.from_string(code).run()
    assert not app.exception
    assert len(app.button)==1 and app.checkbox[0].value
    app.button[0].click().run()
    assert not app.exception and not app.error and app.success
    assert app.session_state['kolay_sonuc'][5]['En ekonomik']['ek_enerji_wh']>=0
    app.checkbox[0].set_value(False)
    app.button[0].click().run()
    assert not app.exception and app.success
    assert app.session_state['kolay_sonuc'][5]['En ekonomik']['ek_enerji_wh']==0.
    app.slider[0].set_value(20.)
    app.button[0].click().run()
    assert not app.exception and not app.error and app.warning
    assert any('OSM şarj listesi yok' in x.value for x in app.info)
    app.slider[0].set_value(10.)
    app.button[0].click().run()
    assert not app.exception and app.error
    assert 'kolay_sonuc' not in app.session_state
