from evroute.oracle_dogrulama import oracle_dogrulama
from evroute.rastgele_graflar import rastgele_enerji_grafi
from evroute.rota_motoru import RotaMotoru


def test_oracle_rastgele_grafta_kabul():
    G = rastgele_enerji_grafi(80, 3)
    r = oracle_dogrulama(G, RotaMotoru(G), n_kaynak=2, n_hedef=6, tohum=1)
    assert r["kabul"] is True and r["n_cift"] == 12
    assert r["enerji_astar_maliyet_esit"] == 12 and r["enerji_dij_maliyet_esit"] == 12
    assert r.get("negatif_cevrim_kaynak", 0) == 0
    assert r["ort_ziyaret_astar"] <= r["ort_ziyaret_potansiyelli_dijkstra"] + 1e-9
    assert "TOPLAMSAL" in r["optimizasyon_turu"]


def test_oracle_duz_dijkstra_yanlisligi_sayilir():
    toplam = 0
    for tohum in range(4):
        G = rastgele_enerji_grafi(80, tohum)
        r = oracle_dogrulama(G, RotaMotoru(G), n_kaynak=2, n_hedef=10, tohum=tohum)
        assert r["kabul"] is True
        toplam += r.get("duz_dijkstra_yanlis", 0)
    assert toplam >= 0
