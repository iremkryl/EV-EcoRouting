import ast
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=(ROOT/'scripts/pilot_uygulama.py').read_text(encoding='utf-8')


def test_ui_ast_ve_tek_dugme():
    ast.parse(s)
    assert 'tek_hesap = st.button' in s
    assert 'if tek_hesap or p28_ayrinti:' in s
    assert "sapmalar=(0.,0.1,0.2) if p28_ayrinti else (0.,)" in s


def test_pareto_sadece_ileri_tercihle_calisir():
    assert "with st.expander('Gelişmiş araştırma: SoC-Pareto" in s
    assert "if st.button('SoC-Pareto seçeneklerini hesapla'" in s


def test_kritik_guvenlik_uyarilari_ve_korunan_ozellikler():
    for val in ('karar_ozeti(', 'on_click=yon_degistir',
                'OSM istasyon konumu doğrulanmamış adaydır',
                'Şarj noktaları canlı müsaitlik',
                "(sonuc.get('baslangic'), sonuc.get('hedef')) != (s, t)"):
        assert val in s


def test_sarj_ayarlari_ayri_ve_istem_disina_cikmaz():
    assert "with st.expander('Şarj istasyonu ve şarj modeli" in s
    assert 'p25_anahtar=' in s
    assert 'p25_csv=None' in s
