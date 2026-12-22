"""Ağırlıklı toplamla sınırlı denge adayları; tam Pareto kümesi DEĞİL."""
from evroute.pilot_servis import geometri_yolu,yol_profilleri
from evroute.rota_motoru import rota_ozeti

def hizli_dengeli_rota(G,s,t,motor,indeks=None,temel=None):
    if motor.G is not G:raise ValueError('Motor farklı grafa ait')
    def pair(path):
        d=rota_ozeti(G,path)
        return (float(d['sure_s']),float(d['batarya_j']))
    if temel is None:
        h=motor.en_hizli(s,t);e=motor.en_ekonomik(s,t)
        if h is None or e is None:return {'durum':'ROTA_YOK'}
        hp,ep=h.yol,e.yol
    else:
        hp,ep=tuple(temel['hizli']['yol']),tuple(temel['eko']['yol'])
    ht,he=pair(hp);et,ee=pair(ep)
    dt=et-ht;de=he-ee
    if dt < -1e-6 or de < -1e-5:raise AssertionError('Uç optimumlar uyuşmuyor')
    candidates={hp:(ht,he),ep:(et,ee)}
    # Her iki hedefin uç farkını kullan; bir hedef aynıysa ortak optimum var.
    if dt>1e-6 and de>1e-5:
        for a in (.15,.3,.5,.7,.85):
            r=motor.agirlikli(s,t,a,dt,de)
            if r is not None:candidates[r.yol]=pair(r.yol)
    # Yalnızca bulunan adaylar bakımından baskın seçenekleri çıkar.
    front={p:(T,E) for p,(T,E) in candidates.items()
           if not any((T2<=T+1e-7 and E2<=E+1e-6 and (T2<T-1e-7 or E2<E-1e-6))
                      for T2,E2 in candidates.values())}
    def score(p):
        T,E=front[p]
        rt=max(0.,(T-ht)/dt) if dt>1e-6 else 0.
        re=max(0.,(E-ee)/de) if de>1e-5 else 0.
        return (max(rt,re),rt+re,T,E)
    path=min(front,key=score)
    T,E=front[path];v=rota_ozeti(G,path)
    r={**v,**yol_profilleri(G,path),'yol':path,'geometri':geometri_yolu(G,path,indeks),
       'enerji_wh':E/3600.,'enerji_kwh':E/3600000.,'ziyaret_edilen':0}
    return {'durum':'HIZLI_ADAY','rota':r,'pareto_adet':len(front),'tek_secenek':len(front)==1,
            'dengeli_ek_sure_dk':(T-ht)/60.,'dengeli_tasarruf_wh':(he-E)/3600.,
            'noktalar':[{'Süre (dk)':tt/60.,'Enerji (Wh)':en/3600.,
                         'Tür':'Dengeli rota' if p==path else 'Diğer ağırlıklı aday'} for p,(tt,en) in front.items()]}
