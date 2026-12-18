"""P2.2.2: ortak L1 katsayılarının tek-değişkenli (OAT) belirsizlik taraması.

Kütle üç senaryoda sabit tutulur; her taramada SADECE bir fiziksel katsayı
başlangıç L1 değerinden değiştirilir. Togg/Tesla marka model kalibrasyonu değildir.
Kullanılabilir kapasite yer tutucudur ve enerji hesabı dışında kullanılmaz.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from statistics import median
import math

from evroute.p2_2_kutle_senaryolari import kutle_senaryosu
from evroute.p2_2_kutle_karsilastirma import tekrar_enerji_grafi
from evroute.p2_2_kutle_kararlilik import yol_kimligi, yakin_esit_esigi_wh
from evroute.rota_motoru import RotaMotoru, rota_ozeti


@dataclass(frozen=True)
class FizikVaryanti:
    kod: str
    alan: str | None
    deger: float | None
    dayanak: str


# Literatür/alan bilgisi parametrelerin duyarlılığını araştırmaya gerekçe olur;
# burada belirlenen sayılar birer deney SENARYOSUDUR, üretici ölçümü değildir.
# Baz: Crr=0.010, CdA=0.64m², eta_d=0.90, eta_r=0.65, Paux=500W.
VARYANTLAR = (
    FizikVaryanti('l1_baz', None, None, 'L1 deneysel referans'),
    FizikVaryanti('crr_alt', 'yuvarlanma_katsayisi', 0.008, 'EPA PERE 0.008–0.013 kıyas aralığı'),
    FizikVaryanti('crr_ust', 'yuvarlanma_katsayisi', 0.013, 'EPA PERE 0.008–0.013 kıyas aralığı'),
    FizikVaryanti('cda_alt', 'cd_a_m2', 0.52, 'Keşifsel aralık; marka/model kaynağı değil'),
    FizikVaryanti('cda_ust', 'cd_a_m2', 0.76, 'Keşifsel aralık; marka/model kaynağı değil'),
    FizikVaryanti('tahrik_alt', 'tahrik_verimi', 0.85, 'Keşifsel etkin yol verimi senaryosu'),
    FizikVaryanti('tahrik_ust', 'tahrik_verimi', 0.95, 'Keşifsel etkin yol verimi senaryosu'),
    FizikVaryanti('rejen_alt', 'rejen_verimi', 0.50, 'Keşifsel rejenerasyon verimi senaryosu'),
    FizikVaryanti('rejen_ust', 'rejen_verimi', 0.80, 'Keşifsel rejenerasyon verimi senaryosu'),
    FizikVaryanti('yardimci_alt', 'yardimci_guc_w', 300.0, 'Keşifsel yardımcı güç senaryosu'),
    FizikVaryanti('yardimci_ust', 'yardimci_guc_w', 900.0, 'Keşifsel yardımcı güç senaryosu'),
)

PROFILLER = {
    'referans': 'referans',
    'tesla': 'tesla_modely_rwd_2026',
    'togg': 'togg_t10x_v2_2025',
}


def varyant_araci(temel, varyant: FizikVaryanti):
    """Tek katsayıyı değiştir; başka hiçbir fizik/SoC parametresine dokunma."""
    if varyant.alan is None:
        return temel
    return replace(temel, **{varyant.alan: varyant.deger})


def fizik_taramasi(G, ornekler, *, profiller=('referans',), mutlak_wh=0.5,
                    goreli_oran=0.001, ilce=''):
    """Aynı OD'lerde 11 katsayı senaryosu ve seçilen kütle profillerini test eder.

    Bütün yeniden-optimum sonuçları, HER kütle profiline ait L1 baz
    ekonomik yolla karşılaştırılır. Baz yol bir başka profilden alınmaz.
    """
    if not ornekler:
        raise ValueError('En az bir O-D çifti gerekli')
    if not profiller or len(set(profiller)) != len(profiller):
        raise ValueError('Profil listesi boş veya tekrar içeriyor')
    if any(k not in PROFILLER for k in profiller):
        raise ValueError('Bilinmeyen araç kütle senaryosu')
    ziyaret = set()
    for etiket, kaynak, hedef in ornekler:
        if kaynak == hedef or kaynak not in G or hedef not in G or (kaynak, hedef) in ziyaret:
            raise ValueError(f'Geçersiz veya tekrarlanan OD: {etiket}')
        ziyaret.add((kaynak, hedef))
    satirlar, ozetler = [], []
    for p in profiller:
        k_sen = kutle_senaryosu(PROFILLER[p])
        temel = k_sen.arac
        # Her varyant için bir graf/motor, bütün OD'lerde yeniden kullanılır.
        graflar = {}
        motorlar = {}
        for v in VARYANTLAR:
            arac = varyant_araci(temel, v)
            g = tekrar_enerji_grafi(G, arac)
            graflar[v.kod] = g
            motorlar[v.kod] = RotaMotoru(g, arac=arac)
        for etiket, kaynak, hedef in ornekler:
            baz = motorlar['l1_baz'].en_ekonomik(kaynak, hedef)
            if baz is None:
                raise ValueError(f'Başlangıç-hedef erişilemiyor: {etiket}')
            baz_yol = tuple(baz.yol)
            baz_kimlik = yol_kimligi(baz_yol)
            baz_wh = rota_ozeti(graflar['l1_baz'], baz_yol)['batarya_j']/3600
            for v in VARYANTLAR:
                sonuc = motorlar[v.kod].en_ekonomik(kaynak, hedef)
                if sonuc is None:
                    raise ValueError(f'Optimum bulunamadı: {etiket}/{p}/{v.kod}')
                gg = graflar[v.kod]
                yeni_yol = tuple(sonuc.yol)
                yeni_ozet = rota_ozeti(gg, yeni_yol)
                sabit_ozet = rota_ozeti(gg, baz_yol)
                sabit_wh = sabit_ozet['batarya_j']/3600
                optimum_wh = yeni_ozet['batarya_j']/3600
                kazanc = sabit_wh - optimum_wh
                if kazanc < -1e-6:
                    raise AssertionError(f'Yeniden optimum sabit yoldan kötü: {etiket}/{p}/{v.kod}')
                esik = yakin_esit_esigi_wh(sabit_wh, mutlak_wh=mutlak_wh, goreli_oran=goreli_oran)
                degisti = yeni_yol != baz_yol
                sinif = 'AYNI_YOL' if not degisti else ('YAKIN_ESDEGER' if kazanc <= esik else 'ESIK_USTU_MODEL_FARKI')
                satirlar.append({
                    'ilce': ilce, 'od_etiketi': etiket, 'kaynak': str(kaynak),
                    'hedef': str(hedef), 'kutle_profili': p,
                    'toplam_kutle_kg': k_sen.kutle_kg,
                    'varyant': v.kod, 'degisen_katsayi': v.alan or 'yok',
                    'katsayi_degeri': v.deger if v.deger is not None else '',
                    'kaynak_notu': v.dayanak,
                    'baz_rota_kimligi': baz_kimlik,
                    'optimum_rota_kimligi': yol_kimligi(yeni_yol),
                    'rota_degisti': degisti, 'sinif': sinif,
                    'baz_enerji_wh': baz_wh,
                    'sabit_yol_yeni_katsayi_wh': sabit_wh,
                    'yeniden_optimum_wh': optimum_wh,
                    'optimum_km': yeni_ozet['mesafe_m']/1000,
                    'optimum_dk': yeni_ozet['sure_s']/60,
                    'sabit_yolda_katsayi_etkisi_wh': sabit_wh - baz_wh,
                    'yeniden_optimizasyon_kazanci_wh': kazanc,
                    'yakin_esdeger_esik_wh': esik,
                })
        for v in VARYANTLAR:
            part = [r for r in satirlar if r['kutle_profili'] == p and r['varyant'] == v.kod]
            ozetler.append({
                'kutle_profili': p, 'toplam_kutle_kg': k_sen.kutle_kg,
                'varyant': v.kod, 'degisen_katsayi': v.alan or 'yok',
                'katsayi_degeri': v.deger,
                'medyan_optimum_wh': median(r['yeniden_optimum_wh'] for r in part),
                'medyan_sabit_yol_etkisi_wh': median(r['sabit_yolda_katsayi_etkisi_wh'] for r in part),
                'rota_degisen_od': sum(r['rota_degisti'] for r in part),
                'yakin_esdeger_od': sum(r['sinif']=='YAKIN_ESDEGER' for r in part),
                'esik_ustu_fark_od': sum(r['sinif']=='ESIK_USTU_MODEL_FARKI' for r in part),
                'maks_optimizasyon_kazanci_wh': max(r['yeniden_optimizasyon_kazanci_wh'] for r in part),
            })
    rapor = {
        'deney': 'P2.2.2 / OAT fizik varsayimi duyarliligi; URETICI MODEL KALIBRASYONU DEGIL',
        'n_od': len(ornekler), 'n_profil': len(profiller),
        'n_varyant': len(VARYANTLAR), 'n_satir': len(satirlar),
        'katsayilar': [dict(kod=v.kod, alan=v.alan, deger=v.deger, kaynak_notu=v.dayanak)
                       for v in VARYANTLAR],
        'ozetler': ozetler,
        'yaklasik_esdeger_esigi': {'mutlak_wh': mutlak_wh, 'goreli_oran': goreli_oran},
        'uyari': ('Kütle dışındaki parametre aralıkları kısmen keşifsel varsayımdır. '
                  'Togg/Tesla üreticiye özgü CdA/verim/Crr olduğu iddia EDİLMEZ. '
                  '50 kWh kapasite yer tutucu; SoC ve şarj değerlendirmesi YOK. '
                  'OAT etkileşimleri ölçmez. Trafik ve gerçek tüketim kalibrasyonu YOK.'),
    }
    return satirlar, rapor
