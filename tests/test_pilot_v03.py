"""Streamlit pilot v0.3; teknik hesap değişmeden metin ve yön senkronizasyonu."""
import ast
from pathlib import Path
from evroute.pilot_gorseller import sade_nokta_adi, od_etiketleri

ROOT = Path(__file__).resolve().parents[1]

def test_nokta_adi_adres_uydurmadan_sadelesir():
    assert sade_nokta_adi('Doğu örnek noktası') == 'Doğu noktası'
    assert sade_nokta_adi('Batı geçiş noktası') == 'Batı noktası'
    assert sade_nokta_adi('Koordinat (41.00000, 29.00000)') == 'Koordinat (41.00000, 29.00000)'
    bas, hedef = od_etiketleri('Doğu → Batı')
    assert (sade_nokta_adi(hedef), sade_nokta_adi(bas)) == ('Batı noktası', 'Doğu noktası')


def test_arayuz_derlenebilir_ve_etiketler_hesaba_bagli():
    metin = (ROOT/'scripts'/'pilot_uygulama.py').read_text(encoding='utf-8')
    ast.parse(metin)
    assert "st.session_state['pilot_son_etiketler'] = (bas_etiket, hedef_etiket)" in metin
    assert "'pilot_son_etiketler', (bas_etiket, hedef_etiket)" in metin
    assert 'gorunen_baslangic' in metin and 'gorunen_hedef' in metin
    assert 'kisa_nokta_adi' not in metin  # işlev adı doğrudan test ettiğimiz sade_nokta_adi


def test_arayuzde_abartili_kesinlik_ve_yapay_terimler_yok():
    metin = (ROOT/'scripts'/'pilot_uygulama.py').read_text(encoding='utf-8')
    for soz in ('Koşullu model içi oran', 'Odak rota özeti', 'Model içi enerji farkı'):
        assert soz not in metin
    assert 'gerçek araç ölçümüne dayanmıyor' in metin
    assert 'bir güven aralığı değildir' in metin
    assert 'Bataryanın doluluk sınırı' in metin
