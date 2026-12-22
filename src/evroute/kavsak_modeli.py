"""L1 trafik senaryosuna kavşak beklemesi ve beklenen dur-kalk kaybı.

Gözlem değil: kavşağı yol ağının komşuluğundan (varsa düğüm etiketinden)
seçer; bekleme ve durma olasılığı deneysel varsayımdır. Net ek kayıp kenar
sonunda uygulanır, frenleme/hızlanma zaman serisi veya gerçek sinyal fazı
hesaplanmaz. Mevcut hız-only deneyleri ve disk grafları değişmez.
"""
from __future__ import annotations

import math
from evroute.p2_4_entegrasyon import trafik_senaryosu_grafi

# (durma olasılığı, durulduğunda bekleme saniyesi).
KAVSAK_SENARYOLARI = {
    'serbest': {'olasi_kavsak': (.15, 4.), 'isik': (.40, 15.), 'dur': (1., 3.)},
    'orta': {'olasi_kavsak': (.35, 12.), 'isik': (.60, 25.), 'dur': (1., 6.)},
    'yogun': {'olasi_kavsak': (.65, 25.), 'isik': (.80, 40.), 'dur': (1., 12.)},
}
MODEL = 'L1_KAVSAK_BEKLENEN_DUR_KALK'


def _etiketler(value):
    if isinstance(value, (list, tuple, set)):
        return {str(x).lower() for x in value}
    return {str(value).lower()}


def kavsak_turleri(G):
    """Bir düğümü, çift yönlü tek yolu iki yol saymadan sınıflandır."""
    out = {}
    for n, d in G.nodes(data=True):
        tags = _etiketler(d.get('highway'))
        if 'traffic_signals' in tags:
            out[n] = 'isik'
        elif 'stop' in tags:
            out[n] = 'dur'
        else:
            # Yönlü kenar sayısı değil, ayrı fiziksel komşu sayısı.
            neighbors = (set(G.predecessors(n)) | set(G.successors(n))) - {n}
            out[n] = 'olasi_kavsak' if len(neighbors) >= 3 else 'yok'
    return out


def kavsak_ek_maliyeti(arac, hiz_ms, trafik, tur):
    """Beklenen bekleme + tahrik/geri kazanım arasındaki kinetik enerji farkı.

    Aynı yaklaşım hızına dönüş varsayılır. Bekleme anında yalnız yardımcı
    güç tüketilir; hareket süresi ve yol dirençleri L1'de kalır.
    """
    if trafik not in KAVSAK_SENARYOLARI:
        raise ValueError('Geçersiz trafik senaryosu')
    if not math.isfinite(hiz_ms) or hiz_ms <= 0:
        raise ValueError('Geçersiz hız')
    if tur == 'yok':
        p, wait = 0., 0.
    else:
        p, wait = KAVSAK_SENARYOLARI[trafik][tur]
    kinetic = .5 * arac.kutle_kg * hiz_ms**2
    stop_j = p * kinetic * (1./arac.tahrik_verimi - arac.rejen_verimi)
    wait_s = p * wait
    aux_j = arac.yardimci_guc_w * wait_s
    return {'kavsak_turu': tur, 'durma_olasiligi': p, 'bekleme_s': wait_s,
            'dur_kalk_j': stop_j, 'bekleme_j': aux_j,
            'kavsak_ek_j': stop_j + aux_j}


def dur_kalk_senaryosu_grafi(G, arac, trafik='serbest', *, etkin=True):
    """Aynı grafın yeni kopyası; tekrar çağrı ek maliyeti iki kez eklemez."""
    H = trafik_senaryosu_grafi(G, arac, trafik)
    turler = kavsak_turleri(H) if etkin else {}
    for u, v, d in H.edges(data=True):
        tur = turler.get(v, 'yok')
        # Kontrollü erişimli otoyol birleşimini şehir kavşağı sayma.
        if _etiketler(d.get('highway')) & {'motorway', 'motorway_link'}:
            tur = 'yok'
        ek = kavsak_ek_maliyeti(arac, d['hiz_kmh']/3.6, trafik, tur)
        d.update(hareket_s=d['sure_s'], hareket_j=d['batarya_j'], **ek)
        d['sure_s'] += ek['bekleme_s']
        d['batarya_j'] += ek['kavsak_ek_j']
    H.graph.update(kavsak_etkin=bool(etkin),
                   p24_enerji_modeli=MODEL if etkin else 'L1_SENARYO')
    return H


def rota_kavsak_ozeti(H, yol):
    """Aynı rota için ilave süre/enerji; canlı kavşak/durma sayısı değildir."""
    edges = [H[u][v] for u, v in zip(yol[:-1], yol[1:])]
    return {'olasi_kavsak': sum(d.get('kavsak_turu', 'yok') != 'yok' for d in edges),
            'beklenen_durma': sum(d.get('durma_olasiligi', 0.) for d in edges),
            'bekleme_dk': sum(d.get('bekleme_s', 0.) for d in edges)/60.,
            'dur_kalk_wh': sum(d.get('dur_kalk_j', 0.) for d in edges)/3600.,
            'bekleme_wh': sum(d.get('bekleme_j', 0.) for d in edges)/3600.,
            'ek_enerji_wh': sum(d.get('kavsak_ek_j', 0.) for d in edges)/3600.}
