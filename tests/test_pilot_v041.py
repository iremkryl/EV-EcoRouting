"""v0.4.1 yön ters çevirme ve sonuç/etiket senkronizasyonu regresyon testleri."""
import ast
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
METIN = (ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf-8')


def test_kod_gecerli_ve_ters_cevirme_callback_ile_calistirilir():
    ast.parse(METIN)
    assert 'on_click=yon_degistir' in METIN
    assert "st.session_state['pilot_yon_hesapla'] = True" in METIN
    assert "st.session_state.pop('pilot_yon_hesapla', False)" in METIN
    assert 'goster = hesapla_basildi or yon_degisim_istegi' in METIN
    assert 'ters_basildi' not in METIN


def test_onceki_hesap_ve_oracle_ters_cevirince_gecersiz_kilinir():
    """Uygulamadaki gerçek callback gövdesini küçük bir SessionState ile yürüt."""
    dugum = next(n for n in ast.walk(ast.parse(METIN))
                 if isinstance(n, ast.FunctionDef) and n.name == 'yon_degistir')
    durum = {'pilot_ters_yon': False,
             'pilot_son_secim': ('uskudar',1,2,30),
             'pilot_son_etiketler': ('Doğu noktası','Batı noktası'),
             'pilot_son_oracle': {'esit':True}}
    ortam = {'st': SimpleNamespace(session_state=durum)}
    exec(compile(ast.Module(body=[dugum], type_ignores=[]), '<callback>', 'exec'), ortam)
    ortam['yon_degistir']()
    assert durum['pilot_ters_yon'] is True
    assert durum['pilot_yon_hesapla'] is True
    assert all(anahtar not in durum for anahtar in
               ('pilot_son_secim', 'pilot_son_etiketler', 'pilot_son_oracle'))
    durum['pilot_yon_hesapla'] = False
    ortam['yon_degistir']()
    assert durum['pilot_ters_yon'] is False
    assert durum['pilot_yon_hesapla'] is True


def test_dugum_ve_etiket_eslesmesi_olmayan_sonuc_gosterilmez():
    assert "st.session_state['pilot_son_secim'] != (ad, s, t, sigma)" in METIN
    assert "st.session_state.get('pilot_son_etiketler') != (bas_etiket, hedef_etiket)" in METIN
    assert "(sonuc.get('baslangic'), sonuc.get('hedef')) != (s, t)" in METIN
    assert 'Güncel güzergâhı yeniden hesapla.' in METIN


def test_pareto_ve_baska_ozellikler_korunmus():
    assert "pareto_bilgi['durum'] == 'DOGRULANDI'" in METIN
    assert '⚖️ Zaman–enerji dengesi' in METIN
    assert 'Bellman-Ford ile kontrol et' in METIN
