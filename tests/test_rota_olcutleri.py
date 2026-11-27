import networkx as nx
import pytest

from evroute.enerji_modeli import REFERANS_ARAC, kenar_enerjisi
from evroute.oyuncak_graf import oyuncak_graf_olustur
from evroute.rota_olcutleri import (duz_esdeger_enerji_j, pisman_olcutleri, tasarruf_olcutleri,
                                    yol_enerjisi_j)

ARAC = REFERANS_ARAC
TEPE = ["S", "TEPE", "T"]
ORTA = ["S", "ORTA", "T"]


def _inis_grafi():
    G = nx.DiGraph()
    for ad, h in (("A", 100.0), ("B", 20.0), ("C", 20.0)):
        G.add_node(ad, yukseklik_m=h)
    for u, v, L in (("A", "B", 500.0), ("B", "C", 300.0)):
        dh = G.nodes[v]["yukseklik_m"] - G.nodes[u]["yukseklik_m"]
        e = kenar_enerjisi(L, dh, 10.0, ARAC)
        G.add_edge(u, v, uzunluk_m=L, hiz_kmh=36.0, dh_m=dh, batarya_j=e.batarya_j,
                   sure_s=e.sure_s)
    return G


def test_pisman_ayni_yol_sifir():
    G = oyuncak_graf_olustur(90.0)
    r = pisman_olcutleri(G, ORTA, ORTA, ARAC)
    assert r["pisman_j"] == 0.0 and r["pisman_norm"] == 0.0 and r["pisman_bagil"] == 0.0


def test_pisman_pozitif_ve_normalize():
    G = oyuncak_graf_olustur(90.0)
    r = pisman_olcutleri(G, TEPE, ORTA, ARAC)
    fark = yol_enerjisi_j(G, TEPE) - yol_enerjisi_j(G, ORTA)
    assert fark > 0
    assert r["pisman_j"] == pytest.approx(fark)
    assert r["pisman_wh"] == pytest.approx(fark / 3600.0)
    assert r["duz_esdeger_j"] > 0
    assert r["pisman_norm"] == pytest.approx(fark / r["duz_esdeger_j"])
    assert r["pisman_bagil"] == pytest.approx(fark / r["e_opt_j"])


def test_bagil_pisman_dusuk_enerjide_none():
    G = _inis_grafi()
    yol = ["A", "B", "C"]
    assert yol_enerjisi_j(G, yol) < 0
    r = pisman_olcutleri(G, yol, yol, ARAC)
    assert r["pisman_bagil"] is None and r["pisman_norm"] == 0.0
    assert duz_esdeger_enerji_j(G, yol, ARAC) > 0


def test_negatif_pisman_hata():
    G = oyuncak_graf_olustur(90.0)
    with pytest.raises(ValueError):
        pisman_olcutleri(G, ORTA, TEPE, ARAC)   # ORTA, TEPE'den iyi: 'optimal' yanlış verilmiş


def test_tasarruf_olcutleri():
    G = oyuncak_graf_olustur(90.0)
    r = tasarruf_olcutleri(G, TEPE, ORTA, ARAC)
    assert r["tasarruf_j"] > 0 and 0.0 < r["tasarruf_yuzde"] < 1.0
    assert r["tasarruf_wh"] == pytest.approx(r["tasarruf_j"] / 3600.0)
    assert r["tasarruf_norm"] == pytest.approx(r["tasarruf_j"] / r["duz_esdeger_hizli_j"])
    d = _inis_grafi()
    r2 = tasarruf_olcutleri(d, ["A", "B", "C"], ["A", "B", "C"], ARAC)
    assert r2["tasarruf_j"] == 0.0 and r2["tasarruf_yuzde"] is None
