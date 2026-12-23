"""Traço dos desenhos pequenos: polígono, linha, desfoque e fios de cabelo e barba. Usado por e2.py e gente_cabeca.py.

As coordenadas de `poly` e `fill` nasceram num quadro de 252 de largura; `fill` converte da largura pedida para ele."""
import numpy as np
def poly(pts, w, h):
    s=w/252; P=np.array(pts,float)*s; yy,xx=np.mgrid[0:h,0:w]+.5; ins=np.zeros((h,w),bool)
    for (x1,y1),(x2,y2) in zip(P,np.roll(P,-1,0)):
        if y1!=y2: ins^=((y1>yy)!=(y2>yy))&(xx<(x2-x1)*(yy-y1)/(y2-y1)+x1)
    return ins
def box(a, r):
    """Mean of a (2r+1) window, edges repeated."""
    p = np.pad(a,((r+1,r),(r+1,r))+((0,0),)*(a.ndim-2),'edge').cumsum(0).cumsum(1); n=2*r+1
    return (p[n:,n:]-p[:-n,n:]-p[n:,:-n]+p[:-n,:-n])/(n*n)
def blur(a, r): 
    for _ in range(3): a = box(a,max(1,int(r)))
    return a
def line(M, pts, val=True, thick=1):
    h,w=M.shape
    for (x1,y1),(x2,y2) in zip(pts,pts[1:]):
        n=int(max(abs(x2-x1),abs(y2-y1))*1.4)+1
        for i in range(n+1):
            x=x1+(x2-x1)*i/n; y=y1+(y2-y1)*i/n
            for dy in range(thick):
                for dx in range(thick):
                    a,b=int(y)+dy,int(x)+dx
                    if 0<=a<h and 0<=b<w: M[a,b]=val
    return M
def fill(pts,w,h): return poly([(x*252/w,y*252/w) for x,y in pts],w,h)
def curls(mask, gap, seed, r=(2.2,4.2)):
    """Lit arcs of curly hair: value = position along the arc, so that the top of each curl is brighter."""
    g=np.random.default_rng(seed); h,w=mask.shape; out=np.zeros((h,w)); ys=np.arange(0,h,gap)
    for j,y0 in enumerate(ys):
        for x0 in np.arange((j%2)*gap/2,w,gap):
            x=x0+g.uniform(-.35,.35)*gap; y=y0+g.uniform(-.35,.35)*gap
            if not(0<=int(y)<h and 0<=int(x)<w and mask[int(y),int(x)]): continue
            R=g.uniform(*r); a0=g.uniform(-2.9,-1.9); sp=g.uniform(2.2,4.4)
            for i in range(int(R*sp*1.6)+2):
                u=i/(R*sp*1.6+1); a=a0+sp*u; q=R*(1-.35*u); py,px=int(y+np.sin(a)*q),int(x+np.cos(a)*q)
                if 0<=py<h and 0<=px<w and mask[py,px]: out[py,px]=max(out[py,px],1-.75*u)
    return out
def waves(mask, whorl, gap, seed, length=(14,34), amp=.35):
    """Strands leaving the crown and bending down with the head."""
    g=np.random.default_rng(seed); h,w=mask.shape; out=np.zeros((h,w))
    for y0 in np.arange(0,h,gap):
        for x0 in np.arange(0,w,gap):
            x=x0+g.uniform(-.5,.5)*gap; y=y0+g.uniform(-.5,.5)*gap; n=int(g.uniform(*length)); ph=g.uniform(0,6.28); tw=g.uniform(-.25,.25)
            for i in range(n):
                if not(0<=int(y)<h and 0<=int(x)<w and mask[int(y),int(x)]): break
                out[int(y),int(x)]=max(out[int(y),int(x)],np.sin(np.pi*(i+1)/(n+1)))
                a=np.arctan2(y-whorl[1],(x-whorl[0])*.8); a+=.5*np.sign(np.cos(a))*(1-abs(np.sin(a)))+tw+amp*np.sin(ph+i*.28); x+=np.cos(a); y+=np.sin(a)
    return out
def whisker(mask, gap, seed, length=(4,9), cx=None):
    """Beard hairs: downwards, closing towards the chin."""
    g=np.random.default_rng(seed); h,w=mask.shape; out=np.zeros((h,w)); cx=cx or w/2
    for y0 in np.arange(0,h,gap):
        for x0 in np.arange(0,w,gap):
            x=x0+g.uniform(-.5,.5)*gap; y=y0+g.uniform(-.5,.5)*gap; n=int(g.uniform(*length)); dx=(cx-x)/w*.9+g.uniform(-.3,.3)
            for i in range(n):
                if not(0<=int(y)<h and 0<=int(x)<w and mask[int(y),int(x)]): break
                out[int(y),int(x)]=max(out[int(y),int(x)],1-i/n*.6); y+=.9; x+=dx*(.4+i/n)
    return out
