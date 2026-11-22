"""Rapor JSON'larından kısa özet yazdırır (bana yapıştırmak için)."""
import json

from evroute.dizinler import REPORTS

ADLAR = ["uskudar", "kadikoy", "besiktas", "kartal"]


def yukle(yol):
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else None


for ad in ADLAR:
    d3 = yukle(REPORTS / f"d3_egim_{ad}.json")
    a = yukle(REPORTS / f"d4a_kalite_{ad}.json")
    b = yukle(REPORTS / f"d4b_duzeltme_{ad}_tunel.json")
    print("=" * 70)
    print(ad)
    if d3:
        print("D3:", {k: d3.get(k) for k in (
            "kenar_uzunluk_medyan_m", "kenar_uzunluk_p10_m", "pay_egim_gt_25", "n_tunel_kenar",
            "n_kopru_kenar", "pay_tunel_kopru_egim_gt_10", "atilan_paralel_kenar",
            "atilan_dongu", "atilan_sifir_uzunluk")})
    if a:
        print("beklenen oran (D-B, K-G):", round(a["beklenen_oran_dogu_bati"], 5),
              round(a["beklenen_oran_kuzey_guney"], 5))
        print("oran:", {k: (round(v, 5) if isinstance(v, float) else v)
                        for k, v in a["uzunluk_oran"].items()})
        u = a["uc_egim_gt_25"]
        print("uc>25:", {k: u.get(k) for k in ("n", "pay_L_lt_30", "pay_L_lt_60", "L_medyan_m",
                                               "dh_medyan_m", "pay_tunel_kopru",
                                               "highway_sayilari")})
        print("uc>35 n:", a["uc_egim_gt_35"]["n"])
        print("kisa/uzun egim orani:", a["dh_uzunluk"]["egim_orani_kisa_uzun"])
        for s in a["dh_uzunluk"]["bin_tablosu"]:
            print("  ", s)
        print("negatif 50/30:", a["negatif_50"]["pay_negatif_enerjili"],
              a["negatif_30"]["pay_negatif_enerjili"], "| ozgul varyasyon m/km:",
              a["ozgul_varyasyon_m_km"])
        print("ilk 10 uc kenar:")
        for k in u.get("liste", [])[:10]:
            print("  ", k)
    if b:
        print("bilesen ozeti:", b["bilesen_ozeti"])
        print("ham:", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in b["ham"].items()})
        for s, r in b["sigma"].items():
            print("sigma", s, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
