"""P3.0.1: Streamlit SoC-Pareto stres paneli importlarının regresyonu."""
import ast
from pathlib import Path
import sys

import networkx as nx
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'src') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src'))

from evroute.p2_7_robust_plan import enerji_stres_grafi
from evroute.soc_simulasyon import yol_soc_kontrolu


def test_pilot_pareto_stres_fonksiyonlari_import_ediliyor():
    text = (ROOT / 'scripts' / 'pilot_uygulama.py').read_text(encoding='utf-8')
    tree = ast.parse(text)
    imports = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                imports[alias.asname or alias.name] = (node.module, node.lineno)
    for name, module in (
        ('enerji_stres_grafi', 'evroute.p2_7_robust_plan'),
        ('yol_soc_kontrolu', 'evroute.soc_simulasyon'),
    ):
        assert name in imports, f'{name}: Streamlit icinde import eksik'
        actual_module, imported_at = imports[name]
        assert actual_module == module
        uses = [node.lineno for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == name]
        assert uses and all(imported_at < line for line in uses)


def test_stres_kontrolu_rezerv_ihlali_ve_orijinal_graf():
    graph = nx.DiGraph()
    graph.add_edge('A', 'B', batarya_j=500 * 3600, sure_s=180.0)
    normal = yol_soc_kontrolu(graph, ['A', 'B'],
        kullanilabilir_kapasite_kwh=50.0,
        baslangic_soc_yuzde=21.0, rezerv_soc_yuzde=20.0)
    assert normal.durum == 'UYGUN'
    assert normal.varis_soc_yuzde == pytest.approx(20.0)
    stressed_graph = enerji_stres_grafi(graph, 0.2)
    stressed = yol_soc_kontrolu(stressed_graph, ['A', 'B'],
        kullanilabilir_kapasite_kwh=50.0,
        baslangic_soc_yuzde=21.0, rezerv_soc_yuzde=20.0)
    assert stressed.durum == 'REZERV_ALTINA_INDI'
    assert graph['A']['B']['batarya_j'] == 500 * 3600
    assert stressed_graph['A']['B']['batarya_j'] == pytest.approx(600 * 3600)


def test_stres_rejenerasyonu_azaltir_ama_dolu_bataryayi_asmaz():
    graph = nx.DiGraph()
    graph.add_edge('A', 'B', batarya_j=-100 * 3600, sure_s=60.0)
    control = yol_soc_kontrolu(enerji_stres_grafi(graph, 0.2), ['A', 'B'],
        kullanilabilir_kapasite_kwh=50.0,
        baslangic_soc_yuzde=100.0, rezerv_soc_yuzde=20.0)
    assert control.durum == 'UYGUN'
    assert control.varis_soc_yuzde == pytest.approx(100.0)
    assert control.toplam_depolanan_rejen_kaybi_wh == pytest.approx(80.0)
