"""Streamlit v0.4.2: sol panelde eski yön etiketi kalmamalı."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METIN = (ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf-8')


def test_sidebar_etiketi_dogrulanmis_sonuctan_sonra_cizilir():
    """Başlangıç/varış açıklaması, eski seçimden korunmuş bir değer kullanmamalı."""
    ast.parse(METIN)
    assert 'yon_etiketi_alani = st.empty()' in METIN
    assert "yon_etiketi_alani.caption(" in METIN
    assert "f'**Başlangıç:** {gorunen_baslangic}  |  **Varış:** {gorunen_hedef}'" in METIN
    assert "st.caption(f'**Başlangıç:** {bas_etiket}" not in METIN

    kaydedilen = METIN.index('gorunen_baslangic, gorunen_hedef =')
    dugum_kontrol = METIN.index("(sonuc.get('baslangic'), sonuc.get('hedef')) != (s, t)")
    cizim = METIN.index('yon_etiketi_alani.caption(')
    sag_panel = METIN.index('st.markdown(f"**Başlangıç:** {gorunen_baslangic}")')
    assert kaydedilen < dugum_kontrol < cizim < sag_panel


def test_baglanti_degistiginde_onceki_sonuc_engellenir():
    assert "st.session_state['pilot_son_secim'] != (ad, s, t, sigma)" in METIN
    assert "st.session_state.get('pilot_son_etiketler') != (bas_etiket, hedef_etiket)" in METIN
    assert "st.session_state['pilot_yon_hesapla'] = True" in METIN
    assert 'on_click=yon_degistir' in METIN
    assert "'pilot_son_etiketler'" in METIN


def test_yon_etiketleri_kuzey_guney_ve_tersi():
    """Örnek senaryolar aynı etiket üreticisini kullanmalı."""
    metin = (ROOT/'src/evroute/pilot_gorseller.py').read_text(encoding='utf-8')
    agac = ast.parse(metin)
    fonksiyonlar = [n for n in agac.body if isinstance(n, ast.FunctionDef)
                   and n.name in ('od_etiketleri','sade_nokta_adi')]
    assert len(fonksiyonlar) == 2
    import math
    ortam = {'math': math}
    exec(compile(ast.Module(body=fonksiyonlar, type_ignores=[]),
                 'etiket_fonksiyonlari', 'exec'), ortam)
    a, b = map(ortam['sade_nokta_adi'], ortam['od_etiketleri']('Kuzey → Güney'))
    assert (a, b) == ('Kuzey noktası', 'Güney noktası')
    a, b = b, a
    assert (a, b) == ('Güney noktası', 'Kuzey noktası')
