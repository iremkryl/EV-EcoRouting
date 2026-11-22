import networkx as nx
import numpy as np
import pytest

from evroute.graf_hazirlama import egim_ekle, teorem_kontrolu
from evroute.yukseklik_duzeltme import agda_gauss_yumusat, capa_interpolasyonu


def _yol_grafi(h, aralik=100.0, tunel=(), kopru=()):
    G = nx.DiGraph()
    for i, hi in enumerate(h):
        G.add_node(i, yukseklik_m=float(hi))
    for i in range(len(h) - 1):
        for u, v in ((i, i + 1), (i + 1, i)):
            G.add_edge(u, v, uzunluk_m=aralik, tunnel=(i in tunel), bridge=(i in kopru),
                       highway="primary", oklid_m=aralik)
    return G


def test_tunel_interpolasyonu():
    G = _yol_grafi([10, 12, 14, 90, 95, 20, 22], tunel=(2, 3, 4))
    rapor = capa_interpolasyonu(G)
    assert len(rapor) == 1 and rapor[0]["durum"] == "islendi"
    assert G.nodes[3]["yukseklik_m"] == pytest.approx(16.0)
    assert G.nodes[4]["yukseklik_m"] == pytest.approx(18.0)
    assert G.nodes[3]["yukseklik_ham_m"] == 90.0
    assert G.nodes[3]["kilitli"] and G.nodes[4]["kilitli"] and not G.nodes[2].get("kilitli")
    assert rapor[0]["max_sapma_m"] == pytest.approx(77.0)
    assert G.nodes[2]["yukseklik_m"] == 14.0 and G.nodes[5]["yukseklik_m"] == 20.0


def test_dallanmis_bilesen_atlanir():
    G = nx.DiGraph()
    yuk = {"c": 50.0, "a1": 10.0, "a2": 20.0, "a3": 30.0, "n1": 11.0, "n2": 21.0, "n3": 31.0}
    for n, h in yuk.items():
        G.add_node(n, yukseklik_m=h)
    for u, v, tun in (("c", "a1", True), ("c", "a2", True), ("c", "a3", True),
                      ("a1", "n1", False), ("a2", "n2", False), ("a3", "n3", False)):
        for x, y in ((u, v), (v, u)):
            G.add_edge(x, y, uzunluk_m=100.0, tunnel=tun, bridge=False, highway="primary")
    rapor = capa_interpolasyonu(G)
    assert len(rapor) == 1 and rapor[0]["durum"].startswith("atlandi")
    assert G.nodes["c"]["yukseklik_m"] == 50.0 and not G.nodes["c"].get("kilitli")


def test_kopru_anahtari():
    h = [10, 12, 14, -30, -25, 20, 22]
    kapali = _yol_grafi(h, kopru=(2, 3, 4))
    capa_interpolasyonu(kapali)                      # kopru=False (varsayılan)
    assert kapali.nodes[3]["yukseklik_m"] == -30.0
    acik = _yol_grafi(h, kopru=(2, 3, 4))
    capa_interpolasyonu(acik, kopru=True)
    assert acik.nodes[3]["yukseklik_m"] == pytest.approx(16.0)


def test_gauss_sabit_ve_sifir_sigma():
    G = _yol_grafi([50.0] * 30, aralik=10.0)
    agda_gauss_yumusat(G, 20.0)
    assert all(d["yukseklik_m"] == pytest.approx(50.0) for _, d in G.nodes(data=True))
    G2 = _yol_grafi([1, 5, 2, 8, 3], aralik=10.0)
    agda_gauss_yumusat(G2, 0.0)
    assert [G2.nodes[i]["yukseklik_m"] for i in range(5)] == [1.0, 5.0, 2.0, 8.0, 3.0]


def test_gauss_dogrusal_rampa_ic_dugum():
    G = _yol_grafi([0.2 * i for i in range(41)], aralik=10.0)
    agda_gauss_yumusat(G, 20.0)
    assert G.nodes[20]["yukseklik_m"] == pytest.approx(4.0, abs=1e-9)


def test_gauss_kilitli_degismez():
    rng = np.random.default_rng(5)
    G = _yol_grafi(list(rng.normal(0, 3, 41)), aralik=10.0)
    G.nodes[10]["kilitli"] = True
    h10 = G.nodes[10]["yukseklik_m"]
    agda_gauss_yumusat(G, 20.0)
    assert G.nodes[10]["yukseklik_m"] == h10


def test_gauss_toplam_varyasyonu_azaltir():
    rng = np.random.default_rng(3)
    n = 201
    h = 0.2 * np.arange(n) + rng.normal(0, 2.0, n)
    G = _yol_grafi(h, aralik=10.0)
    once = np.abs(np.diff([G.nodes[i]["yukseklik_m"] for i in range(n)])).sum()
    agda_gauss_yumusat(G, 20.0)
    sonra = np.abs(np.diff([G.nodes[i]["yukseklik_m"] for i in range(n)])).sum()
    assert sonra < 0.6 * once


def test_teorem_duzeltme_sonrasi_korunur():
    rng = np.random.default_rng(7)
    n = 101
    h = 0.3 * np.arange(n) + rng.normal(0, 4.0, n)
    G = _yol_grafi(h, aralik=15.0, tunel=(30, 31, 32))
    capa_interpolasyonu(G)
    agda_gauss_yumusat(G, 25.0)
    egim_ekle(G)
    assert teorem_kontrolu(G)["min_indirgenmis_j"] >= -1e-6


def _duzensiz_yol(konumlar):
    G = nx.DiGraph()
    for i, s in enumerate(konumlar):
        G.add_node(i, yukseklik_m=0.2 * s)
    for i in range(len(konumlar) - 1):
        L = float(konumlar[i + 1] - konumlar[i])
        for u, v in ((i, i + 1), (i + 1, i)):
            G.add_edge(u, v, uzunluk_m=L, tunnel=False, bridge=False, highway="primary",
                       oklid_m=L)
    return G


def test_tek_kenarli_tunel_ic_dugum_yok():
    G = _yol_grafi([10, 12, 90, 20], tunel=(1,))
    rapor = capa_interpolasyonu(G)
    assert len(rapor) == 1 and rapor[0]["durum"] == "ic_dugum_yok"
    assert rapor[0]["n_ic_dugum"] == 0 and rapor[0]["n_degisen_dugum"] == 0
    assert [G.nodes[i]["yukseklik_m"] for i in range(4)] == [10.0, 12.0, 90.0, 20.0]
    assert not any(d.get("kilitli") for _, d in G.nodes(data=True))


def test_capa_ozeti_karisik():
    from evroute.yukseklik_duzeltme import capa_ozeti
    G = _yol_grafi([0, 1, 2, 50, 60, 5, 6, 7, 8, 9, 10], tunel=(2, 3, 4, 8))
    rapor = capa_interpolasyonu(G)
    oz = capa_ozeti(rapor)
    assert oz["n_bilesen"] == 2
    assert oz["durumlar"] == {"islendi": 1, "ic_dugum_yok": 1}
    assert oz["n_ic_dugum_toplam"] == 2 and oz["n_degisen_dugum_toplam"] == 2
    assert oz["max_sapma_m"] == pytest.approx(56.0)
    assert G.nodes[3]["yukseklik_m"] == pytest.approx(3.0)
    assert G.nodes[4]["yukseklik_m"] == pytest.approx(4.0)


def test_gauss_kutle_agirlikli_yogunluk_yanlisligini_azaltir():
    konumlar = [0, 50, 100] + [105 + 5 * k for k in range(10)] + [200]
    dogru = 0.2 * 100.0
    G1 = _duzensiz_yol(konumlar)
    agda_gauss_yumusat(G1, 30.0)
    G2 = _duzensiz_yol(konumlar)
    agda_gauss_yumusat(G2, 30.0, kutle_agirlikli=True)
    duz = abs(G1.nodes[2]["yukseklik_m"] - dogru)
    kutle = abs(G2.nodes[2]["yukseklik_m"] - dogru)
    assert duz > 2.0 and kutle < 1.5 and kutle < duz
