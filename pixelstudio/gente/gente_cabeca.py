"""Cabeças pequenas: gradinhas feitas à mão, expressão, olhar, boca, inclinação, espelho e as mesmas cabeças em outras escalas.

Na escala 1, sem giro, sai o desenho exato da gradinha. Em outra escala (ou com a cabeça girada) a forma é refeita na grade nova:
contorno e luz vêm da gradinha como um campo suave, e olho, sobrancelha, boca, óculos e fios de cabelo são desenhados de novo,
com 1 px de traço. Nunca se estica pixel.
"""
import numpy as np
from functools import lru_cache
from gente_grades import G,META,linhas
from gente_tela import hexs,RAMPA,X0,Y0
from gente_cores import FIO_CORPO as CABELO
# META: y0 = linha da tela onde a gradinha começa; boca = (linha, coluna inicial, coluna final) na frente; bl = linha da boca no perfil;
# fios = número que sorteia os fios do cabelo; sem ele, sai das letras do id, e mudar o id muda o cabelo;
# traco = o que só aquela cabeça tem (o que faltar vale TRACO). Quem desenha não pergunta o nome da pessoa.
TRACO=dict(cores={},        # letra da gradinha -> cor, por cima das do cabelo e da pele
 oculos=None,               # desenhado na gradinha: 'escuro' (lente cheia, esconde olho e sobrancelha) ou 'aro' (redondo fino). Óculos do elenco de apoio são corpo=dict(oculos=cor)
 sobr_forte=False,          # sobrancelha preta mesmo em cabelo claro
 dentes=False,              # barba cheia em que o sorriso mostra os dentes; ao falar a barba fecha em volta da boca
 labio_duplo=False,         # boca fechada com linha escura e lábio embaixo
 barba_longa=False,         # o fio que passa da boca para baixo é barba, não cabelo
 barba_luz=False,           # a barba tem o tom mais claro do cabelo
 topo_fixo=False,           # sem mecha que balança: careca, gorro
 sardas=False)
# expressões que o close tem e a gradinha desenha com outro jeito de sobrancelha, olho e boca; de perfil e ao falar valem as da coluna do meio
PARECIDA=dict(rindo=('feliz',''),segurando_riso=('confiante','^'),emocionado=('feliz','^'),faroeste=('bravo','f'),culpado=('preocupado','^'))
def traco(quem,n): return META[quem].get('traco',{}).get(n,TRACO[n])
def paleta(quem,spec):
    S=RAMPA[spec['skin']]; hc={a:hexs(v)[0] for a,v in CABELO[spec['hair']].items()}
    p={**hc,'S':S[4]*.35+S[3]*.65,'s':S[2],'d':S[1],'D':S[0],'r':S[2]*.8+np.array([.12,.0,.0]),'k':hexs('#120C10')[0],'i':hexs(spec['iris'])[0],'w':hexs('#C9C2AA')[0],
       'A':hexs('#B9D4D6')[0],'g':hexs('#2A2022')[0],'G':hexs('#7A3F3C')[0],'o':hexs('#2A1418')[0],'c':S[2]*.6+hexs('#6E6460')[0]*.4,'f':hexs('#C6C4B4')[0],'l':hexs('#A03A3C')[0]}
    p.update({a:hexs(c)[0] for a,c in traco(quem,'cores').items()})
    p['l']=hexs(spec['batom'])[0] if spec.get('batom') else p['r']
    pano=spec.get('lenco') or spec.get('chapeu') or spec.get('cap') or spec.get('boneramp') or (spec['top'] if spec.get('bone') else None)
    if pano: q=RAMPA[pano]; p.update(Y=q[4]*.5+q[3]*.5,P=q[3]*.55+q[2]*.45,Q=q[2]*.7+q[1]*.3,X=q[1])
    if spec.get('bolinha') or spec.get('flor'): p['m']=hexs(spec.get('bolinha') or spec['flor'])[0]
    if spec.get('flor'): p['y_flor']=hexs('#F2CB66')[0]
    if spec.get('dino'): p['n']=RAMPA[spec['dino']][3]; p['N']=RAMPA[spec['dino']][1]
    if spec.get('brinco'): p['n']=hexs(spec['brinco'])[0]
    return {k:np.asarray(v,np.float32) for k,v in p.items()}
@lru_cache(None)
def grade(quem,vista):
    L=linhas(G[quem][vista])
    w=max(map(len,L)); w=max(w,22); return tuple(q.ljust(w,'.') for q in L)
PELE='DdsS'; FIO='hHy'; PANO='XQPY'
def bigode_caido(quem):
    """Outra cabeça da mesma pessoa, com as pontas do bigode abaixo da boca: de longe, uma faixa reta e clara parece um sorriso. Devolve o nome dela."""
    n=quem+'~caido'
    if n in G: return n
    g={}
    for v,q in G[quem].items():
        L=[list(l) for l in linhas(q)]; bl=META[quem]['boca'][0] if v=='frente' else META[quem]['bl']; pel=lambda j:[i for i,ch in enumerate(L[j]) if ch in 'bB']
        if v in('frente','lado'):
            F=[j for j in range(bl-3,bl+1) if len(pel(j))>=5]
            if F:
                k=pel(F[-1]); pontas=(k[0],k[0]+1,k[-1]-1,k[-1]) if v=='frente' else (k[-1]-1,k[-1])
                for d in (1,2):
                    for i in (pontas if d==1 else (pontas[0],pontas[-1])):
                        if F[-1]+d<len(L) and i<len(L[F[-1]+d]) and L[F[-1]+d][i] in PELE+'r': L[F[-1]+d][i]='b'
                if v=='frente': m=(k[0]+k[-1])//2; L[F[0]][m]=L[F[0]][m+1]='b'
        g[v]='\n'.join(''.join(l) for l in L)
    G[n]=g; META[n]=META[quem]; return n
def _olhos(L):
    """[(linha, coluna da íris, tipo)] a partir da própria gradinha."""
    o=[]
    for j,q in enumerate(L):
        i=q.find('ik')
        while i>=0: o.append((j,i,'n')); i=q.find('ik',i+1)
        for i,ch in enumerate(q):
            if ch=='o': o.append((j,i,'o'))
        if o: break
    return o
def _acha_sobr(L,j,i):
    q=L[j-1]; a=i
    while a>0 and q[a-1] in 'bk' : a-=1
    b=i
    while b<len(q)-1 and q[b+1] in 'bk': b+=1
    return (a,b) if q[i] in 'bk' else None
def _pele(M,j,a):
    for k in (j-1,j-2,j+1):
        if 0<=k<len(M) and M[k][a] in PELE: return M[k][a]
    return 'S'
def _face(quem,vista,boca,olhar,piscar,expr):
    """Mexe nos pixels da gradinha: olhos, sobrancelhas e boca. Devolve a gradinha e onde está cada traço."""
    L=grade(quem,vista); M=[list(q) for q in L]; O=_olhos(L); meta=META[quem]; info=dict(olhos=[],sobr=[],boca=None)
    if vista in('costas','3q_costas'): return M,info
    ox=int(np.sign(round(olhar[0]))); oy=int(np.sign(round(olhar[1]))); oculos=traco(quem,'oculos'); lente,aro=oculos=='escuro',oculos=='aro'; dentes=traco(quem,'dentes'); armacao=bool(meta.get('lentes')); alto=2 if armacao or meta.get('olho2') else 1
    jeito={'bravo':'v','preocupado':'^','surpreso':'n','cansado':'-','confiante':'c','desconfiado':'d'}.get(expr,'')
    ex0=expr; expr,jeito=PARECIDA.get(expr,(expr,jeito)); novo=ex0!=expr
    if ex0=='culpado' and not ox and not oy: ox=1
    if ex0=='rindo': piscar=True; boca=boca or (0 if dentes else 1)
    for k,(j,i,tipo) in enumerate(O):
        dentro=1 if k==0 else -1                     # lado do nariz
        sb=None if lente or aro else _acha_sobr(L,j,i)
        if aro: sb=(i-1,i+1) if vista=='frente' else (i-1,i); js=j-2
        elif armacao: sb=(i-1,i+1) if vista=='frente' else (i-1,i); js=j-2
        elif alto==2: sb=(i-1,i) if vista=='frente' else (i-1,i); js=j-2
        else: js=j-1
        if lente: sb=None
        if vista=='lado': dentro=-1
        if sb:
            a,b=sb; sobe=0; info['sobr'].append((js,a,b,dentro,jeito))
            ch='k' if traco(quem,'sobr_forte') else 'b'
            if jeito in('v','^','n','c','d','f'):
                if not lente:
                    for c in range(a,b+1): M[js][c]=_pele([list(q) for q in L],js,c)
                for c in range(a,b+1):
                    u=(c-a)/max(b-a,1); p=u if dentro>0 else 1-u   # p=1 junto do nariz
                    dy=0
                    if jeito in 'vf': dy=-1 if p<.4 else 0
                    if jeito=='^': dy=-1 if p>.55 else 0
                    if jeito=='n': dy=-1
                    if jeito=='c': dy=-1 if k==1 else 0
                    if jeito=='d': dy=(-1 if k==1 else 0)
                    if js+dy>=0 and M[js+dy][c] in PELE+'bk'+(FIO if jeito=='n' else ''): M[js+dy][c]=ch
        fechado=piscar
        if tipo=='o':
            if fechado: M[j][i]='G'
            elif ox: M[j][i],M[j][i+ox]=M[j][i+ox],'o'
        elif vista=='frente':
            trio=[M[j][i-1],M[j][i],M[j][i+1]]
            if fechado: trio=['s','D','D'] if k==0 else ['D','D','s']
            elif jeito in('-','f') or oy>0: trio=['d','k','k']
            elif jeito=='d': trio=['d','i','k']
            elif ox<0: trio=['i','k','w'] if not aro else ['i','k','s']
            elif ox>0: trio=['w','w','k'] if not aro else ['s','i','k']
            if aro and not fechado and ox==0 and jeito not in '-d' : trio=[M[j][i-1],'i','k']
            M[j][i-1:i+2]=trio
            if jeito=='n' and not aro and not armacao and not fechado: M[j-1][i-1:i+2]=['w','w','w']
            if alto==2 and not armacao and (fechado or oy>0 or jeito in '-d' and jeito): M[j-1][i-1:i+2]=['S','S','S']
            if jeito=='-' and not aro and M[j+1][i] in PELE: M[j+1][i]='s'; M[j+1][i+(-1 if k==0 else 1)]='s'
        else:
            if fechado: M[j][i],M[j][i+1]='D','D'
            elif oy>0 or jeito=='-': M[j][i],M[j][i+1]='d','k'
            elif ox>0: M[j][i],M[j][i+1]='w','k'
            if jeito=='n' and not aro and not armacao and not fechado: M[j-1][i],M[j-1][i+1]='w','w'
            if alto==2 and not armacao and fechado: M[j-1][i],M[j-1][i+1]='S','S'
        if ex0=='emocionado' and tipo!='o' and not fechado and M[j+1][i] in PELE: M[j+1][i]='A'
        info['olhos'].append((j,i,tipo,k))
    # boca
    if vista=='frente':
        m,a,b=meta['boca']; barba=L[m][a-1] in 'bB' or L[m+1][a] in 'bB'; f=boca
        riso=expr in('feliz','confiante')
        def poe(j,c,ch):
            if 0<=j<len(M) and M[j][c]!='.': M[j][c]=ch
        if dentes and not(f==0 and expr in('neutro','feliz')):
            for c,ch in zip(range(5,12),'bbbbbbb'): poe(m,c,ch)
            for c,ch in zip(range(5,12),'SbbbbbS'): poe(m+1,c,ch)
            a,b=7,9
            for c in range(a,b+1): poe(m,c,'r')
        L2=b-a+1
        if f==0 and novo and not dentes:
            c=(a+b)//2; k_='r' if barba else 'k'
            for q in range(a,b+1): poe(m,q,_pele(M,m,q) if not barba else 'b')
            if ex0=='segurando_riso': poe(m,c,'k'); poe(m,c+1,'k'); poe(m,a-1,'r'); poe(m,b+1,'r'); poe(m-1,b+1,k_)
            elif ex0=='emocionado': [poe(m,q,'k' if a<q<b else 'r') for q in range(a,b+1)]; poe(m-1,a-1,k_); poe(m-1,b+1,k_)
            elif ex0=='faroeste': [poe(m,q,'k') for q in range(a,b+1)]; poe(m-1,b+1,k_)
            else: poe(m,b-1,'k'); poe(m,b,'k'); poe(m+1,b+1 if not barba else b,'d' if not barba else 'k')
        elif f==0:
            if expr=='feliz' and not dentes:
                for c in range(a,b+1): poe(m,c,'r')
                poe(m-1,a-1,'k' if not barba else 'r'); poe(m-1,b+1,'k' if not barba else 'r'); poe(m,a,'k'); poe(m,b,'k')
            elif expr=='confiante': poe(m-1,b+1,'k'); poe(m,b,'k'); poe(m,b-1,'k')
            elif expr in('preocupado','cansado'):
                for c in range(a,b+1): poe(m,c,'d' if not barba else 'r')
                poe(m+1,a-1 if not barba else a,'d' if not barba else 'k'); poe(m+1,b+1 if not barba else b,'d' if not barba else 'k')
            elif expr=='bravo':
                for c in range(a,b+1): poe(m,c,'k')
            elif expr=='surpreso':
                for c in range(a,b+1): poe(m,c,_pele(M,m,c) if not barba else 'b')
                c=(a+b)//2
                for j in(m,m+1): poe(j,c,'k'); poe(j,c+1,'k')
            elif expr=='desconfiado': 
                for c in range(a,b): poe(m,c,'k')
        else:
            for c in range(a,b+1): poe(m,c,'r')
            if f==1:
                for c in range(a+1,b): poe(m,c,'k')
            elif f==2:
                for c in range(a,b+1): poe(m,c,'k')
                for c in range(a+1,b): poe(m+1,c,'r' if L2<5 else 'k')
            elif f==3:
                c=(a+b)//2
                for q in range(a,b+1): poe(m,q,'b' if barba else _pele(M,m,q))
                for j in(m,m+1): poe(j,c,'k'); poe(j,c+1,'k')
            else:
                for c in range(a,b+1): poe(m,c,'w'); poe(m+1,c,'k' if a<c<b or L2<5 else 'r')
            if riso: poe(m-1,a-1,'k' if not barba else 'r'); poe(m-1,b+1,'k' if not barba else 'r')
        info['boca']=(m,a,b,f,ex0 if f==0 and not dentes else expr,barba)
    else:
        m=meta['bl']; q=''.join(M[m]); a=len(q)-len(q.lstrip('.')); f=boca
        if dentes and (f or expr not in('neutro','feliz')):
            for j,t in ((m-1,'bbbb'),(m,'rrrb')):
                for c,ch in enumerate(t): M[j][a+c]=ch
        if f==1: M[m][a+1]='k'
        elif f in(2,3): M[m][a]='r'; M[m][a+1]='k'; M[m][a+2]='k'; M[m+1][a]='r'; M[m+1][a+1]='k' if f==3 else 'r'
        elif f==4: M[m][a]='w'; M[m][a+1]='w'; M[m][a+2]='k'; M[m+1][a]='r'; M[m+1][a+1]='k'
        elif expr in('feliz','confiante') and not dentes: M[m][a+1]='r'; M[m][a+2]='k'; M[m-1][a+3]='k' if M[m-1][a+3] in PELE else 'r'
        elif expr in('preocupado','cansado','bravo'): M[m][a+1]='k'; M[m+1][a+2]='k' if M[m+1][a+2] not in PELE else 'd'
        elif expr=='surpreso': M[m][a]='r'; M[m][a+1]='k'; M[m+1][a]='r'; M[m+1][a+1]='k'
        info['boca']=(m,a,a+2,f,expr,False)
    return M,info
def _altura(M,info,v,quem):
    """Olhar para baixo (v>0) mostra mais topo da cabeça; para cima (v<0), mais queixo. O tamanho total não muda."""
    v=int(np.clip(v,-2,2)); mapa=list(range(len(M)))
    if v==0: return M,info
    topo=4; base=info['boca'][0]+2 if info['boca'] else 14; base=min(base,len(M)-2); testa=info['olhos'][0][0]-3 if info['olhos'] else 8
    for k in range(abs(v)):
        if v>0: mapa.insert(topo+k*2,mapa[topo+k*2]); mapa.pop((base+1+1) if k==0 else testa+3)
        else: mapa.insert(base+2,mapa[base+1]); mapa.pop(topo+k)
    f=lambda j: mapa.index(j) if j in mapa else j
    i2=dict(info); i2['olhos']=[(f(j),i,t,k) for j,i,t,k in info['olhos']]; i2['sobr']=[(f(j),*r) for j,*r in info['sobr']]
    if info['boca']: i2['boca']=(f(info['boca'][0]),*info['boca'][1:])
    return [list(M[j]) for j in mapa],i2
def _espelha(M,info,perfil):
    """Vira a cabeça e devolve a luz para a esquerda: a faixa de sombra do lado direito troca de lado; o resto só vira."""
    w=len(M[0]); N=[]
    for q in M:
        r=q[::-1]; po=[c for c in range(w) if q[c] in PELE]
        if po and perfil:
            pn=[c for c in range(w) if r[c] in PELE]
            if r[pn[-1]]=='S': r[pn[-1]]='s'
        elif po:
            n=0
            while n<len(po) and q[po[-1]-n] in 'sdD': n+=1
            n=min(n,5); a,b=w-1-po[-1],w-1-po[0]
            for k in range(n):
                if r[a+k] in PELE: r[a+k]='s' if k==0 and q[po[0]]!='S' else 'S'
                if r[b-k] in PELE: r[b-k]=q[po[-1]-k]
        for grupo in (FIO,'bB',PANO):
            fo=[c for c in range(w) if q[c] in grupo]; fn=[c for c in range(w) if r[c] in grupo]
            if grupo=='bB' and len(fo)<9: continue
            for a,b in zip(fo,fn): r[b]=q[a]
        N.append(r)
    i2=dict(olhos=[(j,w-1-i,t,k) for j,i,t,k in info['olhos']],sobr=[(j,w-1-b,w-1-a,-d,z) for j,a,b,d,z in info['sobr']],boca=None)
    if info['boca']: m,a,b,*r=info['boca']; i2['boca']=(m,w-1-b,w-1-a,*r)
    return N,i2
CENTRO=9.5
@lru_cache(4096)
def monta(quem,vista,boca,olhar,piscar,expr,vert,mecha,espelho):
    M,info=_face(quem,vista,boca,(-olhar[0] if espelho else olhar[0],olhar[1]),piscar,expr)
    M,info=_altura(M,info,vert+(1 if olhar[1]>1 else -1 if olhar[1]<-1 else 0),quem)
    if info['boca'] and META[quem].get('batom'):
        m0=info['boca'][0]
        for q in M[m0:m0+2]:
            for c,ch in enumerate(q):
                if ch=='r': q[c]='l'
    if mecha:
        for j in range(0 if traco(quem,'topo_fixo') else 3):
            q=M[j]; M[j]=(['.']+q[:-1]) if mecha>0 else (q[1:]+['.'])
    if espelho: M,info=_espelha(M,info,vista=='lado')
    return M,info
def pivo(quem,vista,espelho):
    """Coluna e linha (na gradinha) do pé do pescoço."""
    c={'frente':CENTRO,'costas':CENTRO,'3q_costas':CENTRO+.5,'lado':10.5}[vista]
    c+=META[quem].get('dx',{}).get(vista,0)
    w=len(monta(quem,vista,0,(0,0),False,'neutro',0,0,False)[0][0]); return (w-c if espelho else c),36-META[quem]['y0']
def desenha_cabeca(T,quem,spec,x,y,vista='frente',boca=0,olhar=(0,0),piscar=False,expr='neutro',vert=0,mecha=0,ang=0.,espelho=False):
    """Põe a cabeça com o pé do pescoço em (x, y) da tela (unidades). ang em graus, positivo inclina para a direita."""
    M,info=monta(quem,vista,int(boca),(int(olhar[0]),int(olhar[1])),bool(piscar),expr,int(vert),int(mecha),bool(espelho)); P=paleta(quem,spec); cx,cy=pivo(quem,vista,espelho)
    if abs(T.E-1)<1e-6 and abs(ang)<14:
        ox=int(np.floor(x-cx-X0+.5)); oy=int(round(y-cy-Y0)); tg=np.tan(np.radians(ang))
        for j,q in enumerate(M):
            dx=int(round((cy-3-j)*tg)) if ang else 0; l=oy+j
            if not 0<=l<T.h: continue
            for i,ch in enumerate(q):
                if ch!='.' and 0<=ox+i+dx<T.w: T.img[l,ox+i+dx]=P[ch]; T.m[l,ox+i+dx]=True; T.r[l,ox+i+dx]=-1
        return
    _grande(T,quem,M,info,P,x,y,cx,cy,vista,np.radians(ang),spec,espelho)
# escalas ---------------------------------------------------------------------------------------------------------
_TOM={'X':0.,'Q':.33,'P':.66,'Y':1.,'N':0.,'n':1.,'h':0.,'H':.5,'y':1.,'D':0.,'d':.33,'s':.66,'S':1.,'b':.25,'B':.8,'c':.5}
def _grande(T,quem,M,info,P,x,y,cx,cy,vista,ang,spec,espelho):
    E=T.E; h,w=len(M),len(M[0]); L=[list(q) for q in M]
    # 1. tira os traços: sobram cabelo, pele e barba
    lin_o=info['olhos'][0][0] if info['olhos'] else -9; bm=info['boca'][0] if info['boca'] else 99
    verm=np.zeros((h,w),np.float32); oculos=[]
    for j in range(h):
        for i in range(w):
            ch=L[j][i]
            if ch in 'wikgGofA' or (ch in 'kb' and lin_o-4<=j<=lin_o+1 and vista in('frente','lado')):
                if ch in 'gGw' or ch=='o': oculos.append((j,i,ch))
                viz=[L[j+dj][i+di] for dj,di in ((1,0),(-1,0),(0,1),(0,-1),(2,0),(0,2),(0,-2)) if 0<=j+dj<h and 0<=i+di<w and L[j+dj][i+di] in 'SsdbBhHy']
                pel=[v for v in viz if v in 'Ssd']; L[j][i]=(pel or viz or ['S'])[0]
                if j>=lin_o+3 and viz and viz.count('b')+viz.count('B')>=2: L[j][i]='b'
            elif ch=='r' or (ch=='l'): 
                if j>=bm-1:
                    viz=[L[j+dj][i+di] for dj,di in ((1,0),(-1,0),(0,1),(0,-1),(2,0)) if 0<=j+dj<h and 0<=i+di<w]; L[j][i]='b' if sum(v in 'bB' for v in viz)>=2 else 'S'
                else: verm[j,i]=1; L[j][i]='S'
    grupo=np.full((h,w),0); tom=np.zeros((h,w),np.float32)
    for j in range(h):
        for i in range(w):
            c=L[j][i]
            if c!='.': grupo[j,i]=1 if c in FIO else 2 if c in PELE else 3 if c in 'bB' else 5 if c in PANO else 6 if c in 'nN' else 7 if c=='m' else 4; tom[j,i]=_TOM.get(c,.5)
    if traco(quem,'barba_longa'):
        for j in range(bm-1,h):
            for i in range(w):
                if grupo[j,i]==1: grupo[j,i]=3
    # 2. campo suave na grade nova
    R=int(np.ceil(16*E))+4; X,Y=T.tela(x,y); c0,l0=int(X)-R,int(Y)-int(27*E)-3; c1,l1=int(X)+R,int(Y)+int(8*E)
    if abs(ang)>1.05: R=int(np.ceil(27*E))+4; c0,l0,c1,l1=int(X)-R,int(Y)-R,int(X)+R,int(Y)+R      # cabeça de quem está deitado: a caixa em pé cortaria a nuca
    c0,l0=max(c0,0),max(l0,0); c1,l1=min(c1,T.w),min(l1,T.h)
    if c1<=c0 or l1<=l0: return
    px=((np.arange(c0,c1)+.5-X)/E)[None,:]; py=((np.arange(l0,l1)+.5-Y)/E)[:,None]; ca,sa=np.cos(ang),np.sin(ang)
    gx=px*ca+py*sa+cx-.5; gy=-px*sa+py*ca+cy-.5
    sig=.50 if E>=1 else .42/E; base_i=np.floor(gx).astype(int); base_j=np.floor(gy).astype(int); G_=np.zeros((8,)+gx.shape,np.float32); Tm=np.zeros_like(G_); Vm=np.zeros(gx.shape,np.float32); St=0
    for dj in range(-1,3):
        for di in range(-1,3):
            jj,ii=base_j+dj,base_i+di; wgt=np.exp(-((gx-ii)**2+(gy-jj)**2)/(2*sig*sig)); ok=(jj>=0)&(jj<h)&(ii>=0)&(ii<w); ja,ia=np.clip(jj,0,h-1),np.clip(ii,0,w-1)
            g=np.where(ok,grupo[ja,ia],0); t=tom[ja,ia]; St=St+wgt
            for k in range(8): z=wgt*(g==k); G_[k]+=z; Tm[k]+=z*t
            Vm+=wgt*ok*verm[ja,ia]
    g=G_.argmax(0); tt=np.take_along_axis(Tm,g[None],0)[0]/np.maximum(np.take_along_axis(G_,g[None],0)[0],1e-6); Vm/=St
    m=g>0
    # 3. fios na grade nova
    from traco import curls,waves,whisker
    sem=int(META[quem].get('fios',sum(map(ord,quem.split('~')[0]))))+len(vista); fio=np.zeros(g.shape); cab=g==1; bar=g==3
    if cab.any():
        if META[quem]['fio']=='cacho': fio=curls(cab,2.6*max(E,1)/1.3,sem,(1.3*E/1.3,2.3*E/1.3))
        else: fio=waves(cab,(X-c0-1*E,Y-l0-20*E),2.6*max(E,1)/1.3,sem,(int(5*E),int(11*E)))
    bf=whisker(bar,2.2,sem,(3,int(6*E)),X-c0) if bar.any() and E>1.2 else np.zeros(g.shape)
    out=np.zeros(g.shape+(3,),np.float32); n=np.random.default_rng(5).random(g.shape); luz=1-np.clip((px+.28*(py+20)+8+(n-.5)*3)/19,0,1)
    vh=.30*tt+.42*luz+.55*fio-.18; niv=np.digitize(vh,(.24,.62)); out[cab]=np.stack([P['h'],P['H'],P['y']])[niv][cab]
    pel=np.stack([P['D'],P['d'],P['s'],P['S']]); out[g==2]=pel[np.digitize(tt,(.17,.5,.80))][g==2]
    vb=.55*tt+.5*bf+.12*luz; bb=np.stack([P['b'],P['B'],P['y'] if traco(quem,'barba_luz') else P['B']]); out[bar]=bb[np.digitize(vb,(.46,.95))][bar]
    out[g==4]=P['c']
    if 'P' in P: pa=np.stack([P['X'],P['Q'],P['P'],P['Y']]); out[g==5]=pa[np.digitize(tt+(n-.5)*.10,(.17,.5,.84))][g==5]
    if 'N' in P: out[g==6]=np.stack([P['N'],P['n']])[(tt>.5).astype(int)][g==6]
    if 'm' in P: out[g==7]=P['m']
    vv=(Vm>.45)&(g==2); out[vv]=P['r']
    I=T.img[l0:l1,c0:c1]; I[m]=out[m]; T.m[l0:l1,c0:c1]|=m; T.r[l0:l1,c0:c1][m]=-1
    # 4. traços
    def pos(j,i):
        u,v=i+.5-cx,j+.5-cy; return X+(u*ca-v*sa)*E,Y+(u*sa+v*ca)*E
    def p(cx_,cy_,cor,so=True):
        a,b=int(np.floor(cx_)),int(np.floor(cy_))
        if 0<=a<T.w and 0<=b<T.h and (not so or T.m[b,a]): T.img[b,a]=P[cor] if isinstance(cor,str) else cor; T.m[b,a]=True; T.r[b,a]=-1
    grande=E>=1.35; meio=.35; armacao=traco(quem,'oculos'); nitido=spec.get('nitido') and not grande and vista in('frente','lado')      # olhos e boca ficam para gente_face
    if nitido: import gente_face; gente_face.guarda(T,quem,info,M,P,pos,E,vista,espelho,armacao)
    if vista in('costas','3q_costas'):
        for j,q in enumerate(M):
            for i,ch in enumerate(q):
                if ch in 'fk': p(*pos(j,i),ch if ch!='k' else 'd')
                if ch=='n' and 'N' not in P: p(*pos(j,i),'n'); p(pos(j,i)[0],pos(j,i)[1]+1,'n')
            a=[i for i,ch in enumerate(q) if ch in 'gGw']
            if a:
                (xa,ya),(xb,yb)=pos(j,a[0]),pos(j,a[-1])
                for z in range(int(abs(xb-xa))+1): p(min(xa,xb)+z,ya,'g' if armacao=='escuro' else 'w')
        return
    # sobrancelha
    for (j,a,b,den,z) in info['sobr']:
        ch='b' if spec['hair'] not in('black','curly','escuro') else 'k'
        if armacao=='escuro': ch='h'
        x1,y1=pos(j,a); x2,y2=pos(j,b); x1-=.5*E-.5; x2+=.5*E-.5; n_=max(int(round(np.hypot(x2-x1,y2-y1))),1)
        for q in range(n_+1):
            u=q/n_; pp=u if den>0 else 1-u; dy=0.
            if z=='v': dy=(-1.0+1.5*pp)*.9*E
            elif z=='^': dy=(.35-1.35*pp)*.9*E
            elif z=='f': dy=(-.4+1.*pp)*.9*E
            elif z=='n': dy=-1.25*E
            elif z=='c': dy=-1.0*E if den<0 else 0
            elif z=='d': dy=(-1.0*E if den<0 else .35*E)
            elif z=='-': dy=(.3-.4*pp)*E
            else: dy=-.35*(1-abs(2*u-1)) if grande else 0
            p(x1+(x2-x1)*u,y1+(y2-y1)*u+dy,ch)
            if grande and .15<pp<=1.01 and spec.get('sobr',1): p(x1+(x2-x1)*u,y1+(y2-y1)*u+dy+1,ch)
    # olhos
    for (j,i,tipo,k) in info['olhos']:
        fora=-1 if k==0 else 1; xx,yy=pos(j,i); perfil=vista=='lado'
        if tipo=='o': continue
        fechado=M[j][i] in 'D' or (M[j][i-1]=='D'); q3=''.join(M[j][max(i-1,0):i+2]); semi='d' in q3 and 'k' in q3 and armacao!='aro'
        ox=0
        if not perfil: ox={'ikw':-1,'iks':-1 if armacao=='aro' else 0,'wwk':1}.get(q3,0)
        if not grande:
            if E<.75 and nitido: continue
            if E<.75: p(xx,yy,'D' if fechado else 'k'); continue
            for d_,cc in zip((-1,0,1),q3): 
                if cc in 'wikdDs': p(xx+d_,yy,cc)
            continue
        W_=5 if not perfil else 3; esq=xx-W_/2
        if perfil: esq=xx-1.5 if not espelho else xx-1.5
        cols=[esq+.5+q for q in range(W_)]; _=0
        if fechado:
            for q,c in enumerate(cols): p(c,yy+.5+(.0 if 0<q<W_-1 else -1),'D')
            continue
        gr=z_n=any(s[4]=='n' for s in info['sobr'])
        cimo=yy-1.0-(1 if gr else 0); alt=(2 if E>=1.95 or META[quem].get('olho2') and not semi else 1)+(1 if gr else 0)
        for q,c in enumerate(cols): p(c,cimo,'k' if (0<q<W_-1 or W_==3) else 'D')
        pup=(2+ox) if not perfil else (0 if not espelho else 2)
        for a in range(alt):
            for q,c in enumerate(cols):
                if perfil: cc='i' if q==1 else 'k' if q==pup else 'w'
                else:
                    cc='i' if q==pup else 'k' if q==pup+1 else 'w'
                if semi and cc=='w': cc='s'
                p(c,cimo+1+a,cc)
        if E>=1.5:
            for q,c in enumerate(cols[1:-1] if W_>3 else cols): p(c,cimo+1+alt,'s' if not semi else 'd')
    # óculos
    if oculos and armacao and info['olhos']:
        _oculos(T,quem,M,info,P,p,pos,E,vista,espelho)
    if spec.get('oculos') and info['olhos']:
        _aro(info,p,pos,E,vista,espelho,hexs(spec['oculos'])[0])
    # nariz: um traço de sombra que a gradinha tem em 1 px
    # boca
    if info['boca'] and not nitido: _boca(info['boca'],M,P,p,pos,E,vista,espelho,quem,grande)
    for j,q in enumerate(M):
        for i,ch in enumerate(q):
            if ch=='f': p(*pos(j,i),'f')
            if ch=='A': x_,y_=pos(j,i); [p(x_,y_+q,'A') for q in range(1 if not grande else 3)]
            if ch=='n' and 'N' not in P: p(*pos(j,i),'n'); p(pos(j,i)[0],pos(j,i)[1]+1,'n')
            if ch=='r' and traco(quem,'sardas') and j<(info['boca'] or (99,))[0]-1: p(*pos(j,i),'r')
def _retalho(p,x0,y0,linhas):
    for b,q in enumerate(linhas):
        for a,ch in enumerate(q):
            if ch!='.': p(x0+a,y0+b,ch)
def _boca(b,M,P,p,pos,E,vista,espelho,quem,grande):
    m,a,c,f,ex,barba=b; x1,y1=pos(m,a); x2,_=pos(m,c); cxm=(x1+x2)/2; dentes=traco(quem,'dentes')
    if not grande:
        for j in(m-1,m,m+1):
            for i in range(a-1,c+2):
                if j<len(M) and M[j][i] in 'kwr' and (j==m or M[j][i] in 'kw'): p(*pos(j,i),M[j][i])
        return
    if vista=='lado':
        q={0:['rrk.'],1:['rkk.','rr..'],2:['rkkk','rkk.','rr..'],3:['rkk.','rkk.','rr..'],4:['rwwk','rkkk','rr..']}[f]
        if f==0:
            if ex in('feliz','confiante') or dentes and ex=='neutro': q=['wwwwb','wwwbb','rrrbb'] if dentes else ['...k','rrk.']
            elif ex in('preocupado','cansado','bravo'): q=['rkk.','...k']
            elif ex=='surpreso': q=['rkk.','rkk.','rr..']
        if espelho: q=[s[::-1] for s in q]
        x0=x1-.5 if not espelho else x2-len(q[0])+1.5; _retalho(p,x0,y1-(1 if len(q)>1 and (q[0].startswith('.') or len(q[0])>4) else 0),q); return
    fechada={'neutro':['.kkkkk.','..rrr..'],'feliz':['k.....k','.kkkkk.','..rrr..'],'confiante':['......k','.kkkkk.','..rr...'],'preocupado':['..kkk..','.k...k.','..rr...'],'cansado':['.kkkkk.','k.....k'],
      'bravo':['.kkkkk.','k.rrr.k'],'surpreso':['..kkk..','..kkk..','..rrr..'],'desconfiado':['.kkkk..','..rr.k.'],
      'segurando_riso':['r.....k','rrkkkrr','..rrr..'],'emocionado':['k.....k','.kkkkk.','.rrrrr.'],'faroeste':['......k','kkkkkk.','..rrr..'],'culpado':['...kkk.','..r...k']}
    if f==0:
        q=fechada[ex]
        if dentes and ex in('neutro','feliz'): q=['.wwwwww.','.wwwwww.','..wwww..']
        elif ex=='neutro' and META[quem].get('batom'): q=['.lllll.','..rrr..']
        elif ex=='neutro': q=['.kkkkk.','.rrrrr.'] if traco(quem,'labio_duplo') else ['.rrrrr.']
    else:
        s=ex in('feliz','confiante'); q={1:['.rrrrr.','..kkk..','..rrr..'],2:['.kkkkk.','.krrrk.','..rrr..'],3:['..kkk..','..kkk..','..rrr..'],4:['.wwwww.','.kkkkk.','..rrr..']}[f]
        if s: q=['k'+q[0][1:-1]+'k']+q[1:]
    w=len(q[0]); _retalho(p,cxm-w/2+.5,y1-(1 if len(q)>2 else 0),q)
def _aro(info,p,pos,E,vista,espelho,cor):
    for (j,i,t,k) in info['olhos']:
        x,y=pos(j,i); r=2.1*E
        if vista=='lado': r=1.5*E
        n=int(r*7)
        for q in range(n): a=2*np.pi*q/n; p(x+np.cos(a)*r,y+np.sin(a)*r*.9,cor)
    if len(info['olhos'])==2:
        (j,i1,*_),(j2,i2,*_)=info['olhos']; a,b=pos(j,min(i1,i2)),pos(j,max(i1,i2))
        for x in np.arange(a[0]+2.1*E,b[0]-2.1*E+.6,1): p(x,a[1]-.3*E,cor)
def _oculos(T,quem,M,info,P,p,pos,E,vista,espelho):
    ol=info['olhos']; escuro=traco(quem,'oculos')=='escuro'; cor='g' if escuro else 'w'
    for (j,i,t,k) in ol:
        x,y=pos(j,i); 
        if escuro:
            x+=.5*E*(1 if vista=='frente' else -.2)*(-1 if espelho else 1); y+=.4*E; rx,ry=2.5*E,1.95*E
        else: rx,ry=2.25*E,1.9*E
        if vista=='lado': rx*=.62
        for b in range(int(np.floor(y-ry)),int(np.ceil(y+ry))+1):
            for a in range(int(np.floor(x-rx)),int(np.ceil(x+rx))+1):
                d=(abs((a+.5-x)/rx)**2.6+abs((b+.5-y)/ry)**2.6)
                if d<=1:
                    borda=(abs((a+.5-x)/(rx-1))**2.6+abs((b+.5-y)/(ry-1))**2.6)>1 if rx>1.6 else False
                    if borda: p(a,b,cor)
                    elif escuro: p(a,b,'G' if (a-x)+(b-y)>-.9*E else P['G']*1.28+.03)
        if escuro:
            fe=M[j][i]=='G' and 'o' not in M[j]
            if not fe:
                for a in range(2): 
                    for b in range(2 if E>=1.35 else 1): p(x-.6+a-(.5 if vista=='frente' else 0),y-.4*E+b-.3,'o')
            else:
                for a in range(3): p(x-1.4+a,y,'o')
    j,i=ol[0][0],ol[0][1]
    if len(ol)==2:
        xs=sorted(pos(q[0],q[1])[0] for q in ol); y=pos(j,i)[1]
        for x in np.arange(xs[0]+2.2*E,xs[1]-2.0*E+.8,1): p(x,y+.1*E,cor)
        # haste até a orelha, do lado que se vê
        lado=1 if not espelho else -1; xh=(xs[1]+2.4*E+(.5*E if escuro else 0)) if lado>0 else (xs[0]-2.4*E-(.5*E if escuro else 0))
        for q in range(int(2.6*E)): p(xh+lado*q,y-.2*E-(q>1.6*E),cor)
    else:
        x,y=pos(j,i); lado=1 if not espelho else -1
        for q in range(int(1.4*E),int(8.2*E)): p(x+lado*q,y-.7*E,cor)
