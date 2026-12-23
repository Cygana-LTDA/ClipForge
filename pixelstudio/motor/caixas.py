"""Onde estão, na tela, o rosto e as mãos de quem está em cena. A legenda que se posiciona sozinha e o `confere` usam a mesma medida."""
import numpy as np
from motor import W,H
def rosto(a,info):
    """Caixa (x0, y0, x1, y1) do rosto na tela. No corpo vem do pescoço, não do alto do desenho: braço erguido não conta."""
    if a.get('rosto'): return a['rosto']      # close com mão ou deitado: já vem medido
    if a.get('close'): x0,y0,m=a['tela']; l,c=np.where(m); c=c[l<l.min()+70]; return x0+c.min(),y0+l.min(),x0+c.max(),y0+l.min()+70
    X,Y,z=info['cam'].ve(a['p']); x0,y0=X-a['ancora'][0],Y-a['ancora'][1]
    if a.get('caixa'): q=a['caixa']; return x0+q[0],y0+q[1],x0+q[2],y0+q[3]      # quem não tem cabeça de gente diz o que vale por rosto
    if a.get('cabeca'): e=a['ppm']/63*(.85 if a['quem']=='crianca' else 1.); cx,cy=x0+a['cabeca'][0],y0+a['cabeca'][1]; return cx-9*e,cy-11*e,cx+9*e,cy+10*e
    l,c=np.where(a['m']); alt=l.max()-l.min(); c=c[l<l.min()+alt*.2]; return x0+c.min(),y0+l.min(),x0+c.max(),y0+l.min()+alt*.2
def maos(a,info):
    """Caixas das mãos, com folga para o que elas seguram. No close são as que Close(mao=...) desenhou; as de uma peça de roupa do elenco não são contadas."""
    if a.get('close'): return list(a.get('maos') or ())
    if not a.get('maos'): return []
    X,Y,z=info['cam'].ve(a['p']); x0,y0=X-a['ancora'][0],Y-a['ancora'][1]; r=7*a['ppm']/63; return [(x0+c-r,y0+l-r,x0+c+r,y0+l+r) for c,l in filter(None,a['maos'].values())]
def na_tela(info,divisao='v'):
    """[(ator, caixa do rosto, caixas das mãos)] em pixels da tela inteira. Na tela dividida, cada caixa anda com o quadro dela e perde o que a divisória corta."""
    if 'quadros' not in info: return [(a,rosto(a,info),maos(a,info)) for a in info['atores']]
    R=[]
    for q,(dx,dy,a,b) in zip(info['quadros'],info['janelas']):
        def leva(c):
            x0,y0,x1,y1=c[0]-dx,c[1]-dy,c[2]-dx,c[3]-dy
            if divisao=='h': y0,y1=max(y0,a),min(y1,b)
            else: x0,x1=max(x0,a),min(x1,b)
            return (x0,y0,x1,y1) if x0<x1 and y0<y1 else None
        for at,f,M in na_tela(q): f=leva(f); M=[m for m in map(leva,M) if m]; R+=[(at,f,M)] if f or M else []
    return R
def toca(a,b): return not (a[2]<b[0] or a[0]>b[2] or a[3]<b[1] or a[1]>b[3])
def parte(a,b):
    """Quanto da caixa b a caixa a cobre, de 0 a 1."""
    w,h=min(a[2],b[2])-max(a[0],b[0]),min(a[3],b[3])-max(a[1],b[1]); return max(w,0)*max(h,0)/max((b[2]-b[0])*(b[3]-b[1]),1e-6) if w>0 and h>0 else 0.
