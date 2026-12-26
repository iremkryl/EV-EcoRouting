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
    metin = (ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf-8')
    tree = ast.parse(metin)
    # Uyarının tam cümlesi değil, kullanıcıya gösterilen kapsamı kontrol edilir.
    panel = next(n for n in ast.walk(tree) if isinstance(n, ast.With)
                 and any(ast.unparse(i.context_expr) == 'sek_uyari' for i in n.items))
    def yazi(node):
        return ' '.join(n.value for n in ast.walk(node)
                        if isinstance(n, ast.Constant) and isinstance(n.value, str)).lower()
    messages = [yazi(n) for n in ast.walk(panel) if isinstance(n, ast.Call)
                and ast.unparse(n.func) in ('st.markdown', 'st.caption', 'st.info', 'st.warning')]
    assert any(('tahmin' in m or 'simülasyon' in m or 'deneysel' in m)
               and 'canlı' in m and ('yok' in m or 'değil' in m)
               and ('saha' in m or 'ölçüm' in m) for m in messages)
    captions = [yazi(n) for n in ast.walk(tree) if isinstance(n, ast.Call)
                and ast.unparse(n.func) == 'st.caption']
    assert any('güven aralığı' in m and ('değil' in m or 'yok' in m) for m in captions)
    assert any('doluluk' in m and ('sınır' in m or '%100' in m)
               and ('değil' in m or 'yok' in m or 'hariç' in m) for m in captions)
    for soz in ('Koşullu model içi oran', 'Odak rota özeti', 'Model içi enerji farkı'):
        assert soz not in metin
