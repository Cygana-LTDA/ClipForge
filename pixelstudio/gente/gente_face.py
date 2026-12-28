"""Olhos e boca desenhados no tamanho em que a pessoa sai na tela: Ator(..., boca_nitida=True). Só age abaixo do tamanho 1, em que a boca de fábrica vira pontos soltos ou some; no tamanho 1 e de perto, o desenho é o aprovado."""
import numpy as np
def guarda(T,quem,info,M,P,pos,E,vista,espelho,oculos):
    """Chamado por gente_cabeca no lugar de desenhar os traços: guarda onde eles ficam."""
    F=dict(E=E,lado=vista=='lado',esp=espelho,P=P,olhos=[],boca=None)
    if E<.75 and oculos!='escuro': F['olhos']=[(*pos(j,i),M[j][i] in 'D' or M[j][i-1]=='D') for j,i,tipo,_ in info['olhos'] if tipo!='o']      # daí para cima o olho tem três pontos, e gente_cabeca já o faz bem
    if info['boca']:
        from gente_cabeca import traco
        m,a,c,f,ex,_=info['boca']; (x1,y),(x2,_)=pos(m,a),pos(m,c); F['boca']=((x1+x2)/2 if not F['lado'] else x2 if espelho else x1,y,f,ex,traco(quem,'dentes'))
    T.face=F
def _linhas(e,f,ex,dentes):
    """A boca em letras: k = escuro, r = lábio, w = dente. A primeira linha é a da boca, salvo quando os cantos sobem."""
    w=5 if e>=.75 else 4 if e>=.55 else 3 if e>=.4 else 2; sobe=ex in('feliz','rindo','emocionado','segurando_riso'); cai=ex in('preocupado','cansado','bravo','culpado')
    if f==0:
        if ex=='surpreso': return 0,['k'*max(w-3,1)]*(2 if e>=.55 else 1)
        if dentes and sobe: return 0,['w'*w]
        if w<3: return 0,['k'*w if sobe or cai else 'r'*w]
        if sobe and w==3: return 0,['kkk']      # com três pontos, cantos levantados fariam um V ou um bigode
        if sobe: return -1,['k'+'.'*(w-2)+'k','.'+'k'*(w-2)+'.']
        if ex=='confiante': return -1,['.'*(w-1)+'k','k'*(w-1)+'.']
        if cai: return 0,['.'+'k'*(w-2)+'.','k'+'.'*(w-2)+'k']
        return 0,['r'*w]
    if f==3: return 0,['k'*max(w-3,1)]*(2 if e>=.45 else 1)
    if f==4 and e>=.7: return 0,['w'*w,'k'*w]
    if f==1: return 0,['k'*max(w-1,1)]
    if sobe and w>3: return -1,['r'+'.'*(w-2)+'r','k'*w,*(['.'+'r'*(w-2)+'.'] if e>=.75 else [])]
    return 0,['k'*w,'.'+'r'*(w-2)+'.'] if e>=.75 else ['k'*w]
def desenha(img,m,F,r=1.):
    """Põe os traços guardados em F no desenho (img, m), que foi reduzido r vezes. Devolve a imagem nova."""
    img=img.copy(); P=F['P']; e=F['E']*r
    def p(x,y,c):
        a,b=int(np.floor(x)),int(np.floor(y))
        if 0<=a<m.shape[1] and 0<=b<m.shape[0] and m[b,a]: img[b,a]=P[c]
    for x,y,fechado in F['olhos']: p(x*r,y*r,'D' if fechado else 'k')
    if F['boca']:
        x,y,f,ex,dentes=F['boca']; d,L=_linhas(e,f,ex,dentes)
        if F['lado']: L=[q[:2] if '.' not in q[:2] else 'k.' if q[0]!='.' else '.k' for q in L]; L=[q[::-1] for q in L] if F['esp'] else L; x0=x*r-(len(L[0])-1 if F['esp'] else 0)
        else: L=[q[::-1] for q in L] if F['esp'] else L; x0=x*r-(len(L[0])-1)/2
        for j,q in enumerate(L):
            for i,c in enumerate(q):
                if c!='.': p(x0+i,y*r+d+j,c)
    return img
