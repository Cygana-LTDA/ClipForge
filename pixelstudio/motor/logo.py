"""Logotipo oficial em pixels: lê os traços aprovados de animation/src/brand/logos.data.ts e preenche a grade pela área coberta.
simbolo('pixel', 40) e completo('pixel', 110) -> máscara (h, w); a proporção é a do arquivo, nunca muda.
O arquivo é o do motor de animação, no mesmo repositório. Sem ele, ou para um canal que não está nele, `tem` diz False e o nome sai escrito."""
import re,json,os,sys,numpy as np
from functools import lru_cache
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FONTE=os.path.normpath(os.path.join(A,'..','animation','src','brand','logos.data.ts'))
CHAVE=dict(shiva='shiva-labs')      # a Lotus Squad não tem vetor no repositório: nela, só o nome escrito
def _curvas(d):
    t=re.findall(r'[MmLlHhVvCcSsQqZz]|-?\d*\.?\d+(?:e-?\d+)?',d); i=0; x=y=0.; sx=sy=0.; c=None; out=[]; p=[]; lc=None
    def n():
        nonlocal i; v=float(t[i]); i+=1; return v
    while i<len(t):
        if re.match('[A-Za-z]',t[i]): c=t[i]; i+=1
        r=c.islower(); C=c.upper(); ox,oy=(x,y) if r else (0,0)
        if C=='M':
            if len(p)>2: out.append(p)
            x,y=ox+n(),oy+n(); p=[(x,y)]; sx,sy=x,y; c='l' if r else 'L'
        elif C=='L': x,y=ox+n(),oy+n(); p.append((x,y))
        elif C=='H': x=ox+n(); p.append((x,y))
        elif C=='V': y=oy+n(); p.append((x,y))
        elif C in 'CSQ':
            if C=='C': a=(ox+n(),oy+n()); b=(ox+n(),oy+n())
            elif C=='S': a=(2*x-lc[0],2*y-lc[1]) if lc else (x,y); b=(ox+n(),oy+n())
            else: q=(ox+n(),oy+n())
            e=(ox+n(),oy+n())
            if C=='Q': a=(x+(q[0]-x)*2/3,y+(q[1]-y)*2/3); b=(e[0]+(q[0]-e[0])*2/3,e[1]+(q[1]-e[1])*2/3)
            for k in range(1,13): u=k/12; v=1-u; p.append((v**3*x+3*v*v*u*a[0]+3*v*u*u*b[0]+u**3*e[0],v**3*y+3*v*v*u*a[1]+3*v*u*u*b[1]+u**3*e[1]))
            x,y=e; lc=b; continue
        elif C=='Z': x,y=sx,sy; out.append(p); p=[(x,y)]
        lc=None
    if len(p)>2: out.append(p)
    return out
@lru_cache(None)
def _dados():
    if not os.path.exists(FONTE): print(f'AVISO: não achei {os.path.basename(FONTE)}; os logotipos saem como nome escrito',file=sys.stderr); return {}
    t=open(FONTE,encoding='utf8').read(); r={}
    for m in re.finditer(r'^  "([\w-]+)": \{(.*?)^  \},',t,re.S|re.M):
        for q in re.finditer(r"(primary|symbol): \{ file: '([^']*)', viewBox: '([^']*)', width: [\d.]+, height: [\d.]+, body: (\"(?:[^\"\\]|\\.)*\")",m[2]): r.setdefault(m[1],{}).setdefault(q[1],(q[2],tuple(map(float,q[3].split())),json.loads(q[4])))
    return r
@lru_cache(None)
def mascara(marca,qual,larg):
    """Fração coberta de cada pixel, com nonzero; devolve a máscara (cobertura >= metade)."""
    f,(x0,y0,w,h),body=_dados()[CHAVE.get(marca,marca)][qual]; e=larg/w; H_=int(np.ceil(h*e-.01)); N=6; gx=(np.arange(larg*N)+.5)/N/e+x0; gy=(np.arange(H_*N)+.5)/N/e+y0; tot=np.zeros((H_*N,larg*N),bool)
    for m in re.finditer(r'<path([^>]*)>',body):
        a=m[1]; d=re.search(r'\bd="([^"]*)"',a)[1]; tr=re.search(r'transform="([^"]*)"',a); win=np.zeros(tot.shape,np.int16)
        for p in _curvas(d):
            for (ax,ay),(bx,by) in zip(p,p[1:]+p[:1]):
                if ay==by: continue
                s=1 if by>ay else -1; l=np.where((gy>=min(ay,by))&(gy<max(ay,by)))[0]
                if len(l): xs=ax+(gy[l]-ay)*(bx-ax)/(by-ay); win[l]+=(gx[None]>xs[:,None])*np.int16(s)
        tot|=(win%2!=0) if 'evenodd' in a else (win!=0)
    return tot.reshape(H_,N,larg,N).mean((1,3))>=.5
def tem(marca): return CHAVE.get(marca,marca) in _dados()
def simbolo(marca,larg=40): return mascara(marca,'symbol',larg)
def completo(marca,larg=110): return mascara(marca,'primary',larg)
if __name__=='__main__':
    from io_ import write
    im=np.zeros((320,560,3),np.float32)+.05; y=4
    x=4
    for m in ('pixel','atomx','shiva','irisac'):
        for j,(q,l) in enumerate((('symbol',24),('symbol',44),('primary',60),('primary',100))):
            k=mascara(m,q,l if not (m=='shiva' and q=='symbol') else l//2); h,w=k.shape; print(m,q,k.shape); yy=[4,34,80,150][j]; im[yy:yy+h,x:x+w][k[:max(0,320-yy)]]=(.9,.85,.75)
        x+=130
    write(sys.argv[1],im,3)
