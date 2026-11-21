"""Aşama B demosu: üç rota, kırılma yüksekliği taraması, doyma etkisi.
Bu bir MEKANİZMA gösterimidir; İstanbul'a ilişkin sonuç değildir."""
from __future__ import annotations

import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx

from evroute.dizinler import REPORTS
from evroute.enerji_modeli import (REFERANS_ARAC, j_den_kwh, kenar_enerjisi,
                                   kirilma_egimi)
from evroute.oyuncak_graf import oyuncak_graf_olustur, yol_ozeti
from evroute.soc_simulasyonu import yol_soc_simulasyonu


def baskin_mi(a, b):
    return (a["sure_s"] <= b["sure_s"] and a["batarya_j"] <= b["batarya_j"]
            and (a["sure_s"] < b["sure_s"] or a["batarya_j"] < b["batarya_j"]))


def bolum_rotalar():
    print("\n== 1) Üç rota (tepe_dh = 90 m) ==")
    G = oyuncak_graf_olustur(90.0)
    ozetler = [yol_ozeti(G, y) for y in nx.all_simple_paths(G, "S", "T")]
    for o in ozetler:
        o["pareto"] = not any(baskin_mi(d, o) for d in ozetler if d is not o)
    ozetler.sort(key=lambda o: o["sure_s"])
    for o in ozetler:
        kwh = j_den_kwh(o["batarya_j"])
        km = o["mesafe_m"] / 1000.0
        print(f"{'-'.join(o['yol']):<18} {km:5.2f} km  {o['sure_s']:6.1f} s  "
              f"{kwh:7.3f} kWh  {1000 * kwh / km:6.1f} Wh/km  "
              f"min_kenar={j_den_kwh(min(o['kenar_enerjileri_j'])):7.3f} kWh  "
              f"pareto={o['pareto']}")
    yol_csv = REPORTS / "oyuncak_rotalar.csv"
    with open(yol_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["yol", "mesafe_m", "sure_s", "batarya_kwh", "pareto"])
        for o in ozetler:
            w.writerow(["-".join(o["yol"]), o["mesafe_m"], round(o["sure_s"], 2),
                        round(j_den_kwh(o["batarya_j"]), 4), o["pareto"]])


def kesisim(dhs, a, b):
    for i in range(1, len(dhs)):
        f0, f1 = a[i - 1] - b[i - 1], a[i] - b[i]
        if f0 <= 0 < f1:
            return dhs[i - 1] + (0 - f0) / (f1 - f0) * (dhs[i] - dhs[i - 1])
    return None


def bolum_tepe_taramasi():
    print("\n== 2) Tepe yüksekliği taraması ==")
    G0 = oyuncak_graf_olustur(90.0)
    duz = yol_ozeti(G0, ["S", "D1", "D2", "T"])["batarya_j"]
    orta = yol_ozeti(G0, ["S", "ORTA", "T"])["batarya_j"]
    dhs = list(range(0, 151, 5))
    tepe = []
    for dh in dhs:
        G = oyuncak_graf_olustur(float(dh))
        tepe.append(yol_ozeti(G, ["S", "TEPE", "T"])["batarya_j"])
    k_orta = kesisim(dhs, tepe, [orta] * len(dhs))
    k_duz = kesisim(dhs, tepe, [duz] * len(dhs))
    print(f"Tepe rotası, ORTA rotadan pahalı olmaya başlar: ~{k_orta} m")
    print(f"Tepe rotası, DÜZ rotadan pahalı olmaya başlar: ~{k_duz} m")
    with open(REPORTS / "oyuncak_tepe_taramasi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["tepe_dh_m", "tepe_kwh", "duz_kwh", "orta_kwh"])
        for dh, t in zip(dhs, tepe):
            w.writerow([dh, round(j_den_kwh(t), 4), round(j_den_kwh(duz), 4),
                        round(j_den_kwh(orta), 4)])
    plt.figure(figsize=(7, 4.5))
    plt.plot(dhs, [j_den_kwh(t) for t in tepe], label="Tepe rotası")
    plt.axhline(j_den_kwh(duz), color="tab:orange", linestyle="--", label="Düz rota")
    plt.axhline(j_den_kwh(orta), color="tab:green", linestyle="--", label="Orta rota")
    plt.xlabel("Tepe yüksekliği farkı (m)")
    plt.ylabel("Batarya enerjisi (kWh)")
    plt.title("Oyuncak graf: tepe yüksekliğine göre rota enerjisi (varsayımsal araç)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(REPORTS / "oyuncak_tepe_taramasi.png", dpi=150)
    plt.close()


def bolum_doyma():
    print("\n== 3) Doyma etkisi (yola bağımlılık) ==")
    arac = REFERANS_ARAC
    v = 50.0 / 3.6
    kenarlar = {"inis": (1400.0, -70.0), "duz": (1000.0, 0.0), "cikis": (1000.0, 40.0)}
    enj = {k: kenar_enerjisi(L, dh, v, arac).batarya_j for k, (L, dh) in kenarlar.items()}
    print("Kenar enerjileri (kWh):", {k: round(j_den_kwh(e), 4) for k, e in enj.items()})
    toplam = sum(enj.values())
    for soc0 in (1.0, 0.6):
        print(f"-- Başlangıç SoC = %{soc0 * 100:.0f}")
        for ad, sira in (("iniş > düz > çıkış", ["inis", "duz", "cikis"]),
                         ("çıkış > düz > iniş", ["cikis", "duz", "inis"])):
            r = yol_soc_simulasyonu([enj[k] for k in sira], soc0,
                                    arac.kullanilabilir_kapasite_kwh)
            beklenen = soc0 - toplam / (arac.kullanilabilir_kapasite_kwh * 3.6e6)
            print(f"   {ad}: varış SoC = %{r.son_soc * 100:.3f}  "
                  f"(doyumsuz beklenen %{beklenen * 100:.3f})  "
                  f"doyma kaybı = {j_den_kwh(r.doyma_kaybi_j):.4f} kWh")


def bolum_kirilma():
    print("\n== 4) Kırılma eğimi (tekerlek enerjisi = 0) ==")
    for kmh in (30, 50, 70):
        g = kirilma_egimi(kmh / 3.6, REFERANS_ARAC)
        print(f"   {kmh} km/h: %{g * 100:.2f}")


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    print("Araç:", REFERANS_ARAC.ad, "(VARSAYIMSAL parametreler)")
    bolum_kirilma()
    bolum_rotalar()
    bolum_tepe_taramasi()
    bolum_doyma()
    print("\nÇıktılar:", REPORTS)


if __name__ == "__main__":
    main()
