import copy
import pickle

import numpy as np

from evroute.dem_karolari import KOK
from evroute.graf_hazirlama import egim_ekle
from evroute.yukseklik_duzeltme import capa_interpolasyonu, capa_ozeti

for ad in ("uskudar", "kadikoy", "besiktas", "kartal"):
    with open(KOK / "data" / "processed" / f"{ad}_yuksek.pkl", "rb") as f:
        G = pickle.load(f)
    egim_ekle(G)
    kenarlar = list(G.edges(data=True))
    eg = np.array([abs(d["egim"]) for _, _, d in kenarlar])
    L = np.array([d["uzunluk_m"] for _, _, d in kenarlar])
    isr = np.array([bool(d["tunnel"] or d["bridge"]) for _, _, d in kenarlar])
    print("=" * 60)
    print(ad, "| kenar:", len(kenarlar), "| isaretli (tunel/kopru) kenar:", int(isr.sum()))
    if isr.any():
        print(" isaretli |egim| medyan/p90/max:", float(np.median(eg[isr])),
              float(np.percentile(eg[isr], 90)), float(eg[isr].max()),
              "| isaretli ort L:", float(L[isr].mean()))
    print(" UZUNLUK agirlikli pay |egim| > %10/%25/%35:",
          [round(float(L[eg > e].sum() / L.sum()), 5) for e in (0.10, 0.25, 0.35)])
    print(" KENAR sayisi payi   |egim| > %10/%25/%35:",
          [round(float((eg > e).mean()), 5) for e in (0.10, 0.25, 0.35)])
    asiri = eg > 0.25
    print(" >%25 kenarlar icinde tunel/kopru payi:",
          float(isr[asiri].mean()) if asiri.any() else None)
    for kopru in (False, True):
        G2 = copy.deepcopy(G)
        print(" kopru =", kopru, "->", capa_ozeti(capa_interpolasyonu(G2, tunel=True, kopru=kopru)))
