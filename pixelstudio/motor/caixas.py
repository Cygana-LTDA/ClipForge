"""Onde estão, na tela, o pedaço de um plano e o rosto e as mãos de quem está em cena. A legenda que se posiciona sozinha e o `confere` usam a mesma medida."""
import numpy as np, formato
from motor import W,H
import efeitos      # depois de motor: num processo que desenha, render_.py é o primeiro a ser importado e chega aqui antes de estudio.py
from movimento_ import valor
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
# o que se vê de um plano: a tela toda ou, na tela dividida, a janela dele
def _centro(p,t):
    """A coluna (ou a linha, em 'h') que aparece no meio do pedaço do plano na tela dividida."""
    c=valor(p.centro,t,p); return c if c is not None else 110 if getattr(p,'janela',(0,0,'v'))[2]=='h' else W/2
def _pedaco(p,t,folga=0):
    """O que se vê do plano, em pixels da tela dele: ela toda ou, na tela dividida, só a janela. Com folga, sem as margens do formato nem o que fica rente à divisória."""
    T=formato.TEXTO if folga else formato.Area(0,0,W,H)
    if not getattr(p,'janela',None): return T
    n,i,div=p.janela; dx,dy,a,b=efeitos.janelas(n,div,[_centro(p,t)]*n)[i]; a,b=int(a),int(b); f=folga+(efeitos.FOLGA_DIAG if folga and div=='diag' else 0); a+=f*(i>0); b-=f*(i<n-1)
    return formato.Area(T.x0,max(a,T.y0)+dy,T.x1,min(b,T.y1)+dy) if div=='h' else formato.Area(max(a,T.x0)+dx,T.y0,min(b,T.x1)+dx,T.y1)
# para onde aponta um balão ou um efeito: um ator, um ponto do mundo ou um pixel
def _cara(p,em,t,info):
    """A caixa do rosto para onde o balão aponta: a do ator, ou o ponto, que não tem tamanho. None se não está em cena."""
    em=valor(em,t,p)
    if isinstance(em,str): a=next((a for a in info['atores'] if a['nome']==em or a['nome'].startswith(em)),None); return a and rosto(a,info)
    X,Y=(info['cam'].ve(em) if len(em)==3 and info['cam'] is not None else em)[:2]; return X,Y,X,Y
def _ponto(p,em,t,info):
    """Ponto da tela (col, lin, profundidade): cabeça de um ator, ponto do mundo ou pixel."""
    if em is None: return None
    em=valor(em,t,p)
    if isinstance(em,str):
        for a in info['atores']:
            if a['nome']==em or a['nome'].startswith(em):
                if a.get('rosto'): b=a['rosto']; return (b[0]+b[2])/2,b[1],0.      # com mão na frente ou deitado, o alto do desenho não é a cabeça
                if a.get('close'): x0,y0,m=a['tela']; l,c=np.where(m); k=l<l.min()+30; return x0+c[k].mean(),y0+l.min(),0.
                X,Y,z=info['cam'].ve(a['p']); l,c=np.where(a['m']); k=l<l.min()+14; return X-a['ancora'][0]+c[k].mean(),Y-a['ancora'][1]+l.min(),z
        return None
    if len(em)==3 and info['cam'] is not None: return info['cam'].ve(em)
    return em[0],em[1],0.
