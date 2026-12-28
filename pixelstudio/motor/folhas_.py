"""A folha de movimento: todos os desenhos de um plano, doze por segundo, lado a lado. Sombra que desliza, mão que se solta do puxador e pé que patina
duram dois ou três desenhos e não aparecem numa folha de amostras."""
import os
import numpy as np, formato
from formato import W,H
from io_ import write
POR_FOLHA=48      # 4 s: mais que isso não se olha de uma vez
def _corte(c):
    """'x0,y0,x1,y1' em pixels do desenho -> a janela, dentro da tela."""
    try: x0,y0,x1,y1=map(int,c.split(','))
    except ValueError: raise SystemExit(f'corte={c}: use corte=x0,y0,x1,y1, em pixels do desenho ({W}x{H})') from None
    x0,y0,x1,y1=max(x0,0),max(y0,0),min(x1,W),min(y1,H)
    if x1-x0<8 or y1-y0<8: raise SystemExit(f'corte={c}: o pedaço tem de ter ao menos 8 pixels dentro da tela de {W}x{H}')
    return x0,y0,x1,y1
def movimento(v,planos=None,saida=None,procs=2,corte=None,zoom=0):
    """Uma folha por plano pedido (ou por pedaço de 4 s dele). Uma fila é um segundo. Em cada desenho: o segundo do vídeo, o número dele no plano e «=» quando é igual ao de antes.
    planos = números de 1 em diante; None = todos. corte = 'x0,y0,x1,y1' mostra só esse pedaço, ampliado."""
    import fonte,render_; Q=render_.QPS; v.monta(); P=[p for p in v.planos if not planos or p.i+1 in planos]; N={p.i:[n for n in range(int(round(p.ini*Q)),int(round((p.ini+p.dur)*Q))) if n<v.n] for p in P}
    R=render_.desenhos(v,sorted({n for L in N.values() for n in L}),procs); x0,y0,x1,y1=_corte(corte) if corte else (0,0,W,H); z=zoom or (max(1,min(6,formato.escolhe(180,480)//(x1-x0))) if corte else 1)
    cols=formato.escolhe(12,6); base,ext=os.path.splitext(saida or os.path.join(v.pasta,v.nome+'-movimento.png')); S=[]
    for p in P:
        L=N[p.i]
        for f in range(0,len(L),POR_FOLHA):
            C=[]
            for n in L[f:f+POR_FOLHA]:
                i=render_.le(R[n]); igual=n>L[0] and (i==render_.le(R[n-1])).all(); i=i[y0:y1,x0:x1].astype(np.float32)/255; i=i.repeat(z,0).repeat(z,1); larg=max(i.shape[1],64); c=np.zeros((14+i.shape[0]+2,larg+4,3),np.float32)+.1; c[14:14+i.shape[0],2:2+i.shape[1]]=i
                m=fonte.escreve(f'{n/Q:.2f}  {n-L[0]+1}{"=" if igual else ""}')[:12,:larg]; c[1:1+m.shape[0],2:2+m.shape[1]][m]=(.55,.53,.5) if igual else (1,.85,.4); C.append(c)
            while len(C)%cols and len(L)>cols: C.append(np.zeros_like(C[0])+.1)
            a=f'{base}-p{p.i+1:02d}'+(f'-{f//POR_FOLHA+1}' if len(L)>POR_FOLHA else '')+ext; write(a,np.concatenate([np.concatenate(C[k:k+cols],1) for k in range(0,len(C),cols)],0)); S.append(a); print(a,len(L[f:f+POR_FOLHA]),'desenhos')
    return S
