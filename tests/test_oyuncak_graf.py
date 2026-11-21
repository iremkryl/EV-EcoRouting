import networkx as nx
import pytest

from evroute.enerji_modeli import REFERANS_ARAC, YERCEKIMI
from evroute.oyuncak_graf import oyuncak_graf_olustur, yol_ozeti


def test_uc_basit_yol_var():
    G = oyuncak_graf_olustur()
    assert len(list(nx.all_simple_paths(G, "S", "T"))) == 3


def test_negatif_maliyetli_kenar_var():
    G = oyuncak_graf_olustur()
    assert any(d["batarya_j"] < 0 for _, _, d in G.edges(data=True))


def test_iki_yonlu_cevrim_pozitif():
    G = oyuncak_graf_olustur()
    for u, v, d in G.edges(data=True):
        assert d["batarya_j"] + G[v][u]["batarya_j"] > 0


def test_indirgenmis_maliyetler_negatif_degil():
    G = oyuncak_graf_olustur()
    assert min(d["indirgenmis_j"] for _, _, d in G.edges(data=True)) >= -1e-6


def test_indirgenmis_toplam_kimligi():
    # sum c' = sum c - m*g*(h_hedef - h_kaynak)
    G = oyuncak_graf_olustur()
    fark_h = G.nodes["T"]["yukseklik_m"] - G.nodes["S"]["yukseklik_m"]
    for yol in nx.all_simple_paths(G, "S", "T"):
        toplam_ind = sum(G[u][v]["indirgenmis_j"] for u, v in zip(yol[:-1], yol[1:]))
        beklenen = yol_ozeti(G, yol)["batarya_j"] - REFERANS_ARAC.kutle_kg * YERCEKIMI * fark_h
        assert toplam_ind == pytest.approx(beklenen, abs=1e-6)
