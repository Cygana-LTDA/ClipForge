"""O que se carrega na mão e o que se veste por cima. Peças em 3D simples (blocos e tubos) no referencial do corpo: valem para todas as vistas."""
import numpy as np
from math import sin,cos,pi,radians
from gente_tela import RAMPA,hexs
from gente_corpo import _ry,_rx,_rz,_quadros
DUAS={'caixa','computador','cobertor','pilha','bandeja','assadeira','placa','gato'}
def _cor(h): return hexs(h)[0]
def bloco(T,E,C,med,ramp,yaw=0,pitch=0,roll=0,det=None,sombra=.12,claro=0.):
    """Caixa de centro C (corpo) e medidas (l, y, f). det(face, uv) desenha por cima: uv(u, v) leva 0..1 à tela."""
    m=np.array(med,float)/2; R=lambda v:_ry(_rx(_rz(v,roll),pitch),yaw); g=E.g
    P=lambda v: E.tela(np.asarray(C)+_ry(R(np.array(v)*m),g)); fs=[]
    for nome,n,q in (('frente',(0,0,1),[(-1,1,1),(1,1,1),(1,-1,1),(-1,-1,1)]),('tras',(0,0,-1),[(1,1,-1),(-1,1,-1),(-1,-1,-1),(1,-1,-1)]),('esq',(-1,0,0),[(-1,1,-1),(-1,1,1),(-1,-1,1),(-1,-1,-1)]),('dir',(1,0,0),[(1,1,1),(1,1,-1),(1,-1,-1),(1,-1,1)]),('cima',(0,1,0),[(-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1)]),('baixo',(0,-1,0),[(-1,-1,1),(1,-1,1),(1,-1,-1),(-1,-1,-1)])):
        a=[P(v) for v in q]; pts=np.array([p for p,_ in a]); z=np.mean([w for _,w in a]); nv=_ry(R(np.array(n,float)),g); ar=np.sum(pts[:,0]*np.roll(pts[:,1],-1)-np.roll(pts[:,0],-1)*pts[:,1])*E.esp
        if ar>.4: fs.append((z,nome,pts,nv))
    fs.sort(key=lambda f:f[0])
    for i,(z,nome,pts,nv) in enumerate(fs):
        o,_=E.tela(np.zeros(3)); d=E.tela(nv*10)[0]-o; ny=nv[1]; nx=d[0]/10
        t=.14-.20*max(ny,0)+.22*max(-ny,0)+.16*nx-claro
        T.poli([tuple(p) for p in pts],ramp,t,anc=(round(pts[:,0].mean()-44),round(pts[:,1].mean()-60)),sombra=sombra if i==len(fs)-1 else 0,queda=.22)
        if det:
            def uv(u,v,p=pts): return tuple(p[0]*(1-u)*(1-v)+p[1]*u*(1-v)+p[2]*u*v+p[3]*(1-u)*v)
            det(nome,uv)
def bola(T,p,r,ramp,sh=0.,ry=None,sombra=.12):
    n=14; ry=ry or r; T.poli([(p[0]+r*cos(2*pi*i/n),p[1]+ry*sin(2*pi*i/n)) for i in range(n)],ramp,sh,anc=(round(p[0]-44),round(p[1]-60)),sombra=sombra)
def bastao(T,a,b,w,ramp,sh=0.): T.tubo([np.array(a),np.array(b)],[(0,w),(1,w)],ramp,sh,sombra=.1)
def _papel(T,linhas=(.25,.42,.59),cor='#7A737A',titulo=None):
    def d(face,uv):
        if face in('frente','cima','tras'):
            for v in linhas: T.risca([uv(.18,v),uv(.82,v)],_cor(cor),novo=False)
            if titulo: T.risca([uv(.2,.12),uv(.6,.12)],_cor(titulo),novo=False)
    return d
CORES_PASTA=('red','ambar','azul')
def na_mao(T,E,nome,L,h2,c2,t,P):
    """Objeto de uma mão, desenhado antes da mão (que fecha por cima)."""
    O,C,H=E.br[L]; H=np.array(H); s=-1 if L=='e' else 1; ex=E.esp; f=lambda l,y,z=0.:E.tela(H+_ry(np.array([l*s,y,z],float),E.g))[0]; lado=abs(E.teta-90)<30
    if nome in('celular','celular_ouvido'):
        if nome=='celular_ouvido': bloco(T,E,H+_ry((-s*1.2,4.6,.6),E.g),(1.6,9.5,4.8),'slate',pitch=8,roll=-s*10)
        else: bloco(T,E,H+_ry((0,4.5,1.5),E.g),(5.4,9.4,1.3),'grey',pitch=-24,det=lambda n,uv:(T.poli([uv(.14,.1),uv(.86,.1),uv(.86,.88),uv(.14,.88)],'azulclaro',-.2) if n=='tras' else T.px([tuple(np.floor(uv(.3,.2)))],RAMPA['shoe'][0]) if n=='frente' else None))
    elif nome=='tablet': bloco(T,E,H+_ry((-s*5,4,1),E.g),(17,12,1.4),'metal',pitch=-24,det=lambda n,uv:(T.poli([uv(.1,.12),uv(.9,.12),uv(.9,.88),uv(.1,.88)],'azulclaro',-.15) if n=='tras' else None))
    elif nome=='leitor': bloco(T,E,H+_ry((0,6.2,2.2),E.g),(7,7.5,8),'amarelo',pitch=-10,det=lambda n,uv:(T.poli([uv(.14,.2),uv(.86,.2),uv(.86,.8),uv(.14,.8)],'shoe',.0),T.risca([uv(.25,.5),uv(.8,.5)],_cor('#E0483A'))) if n=='frente' else T.poli([uv(.2,.2),uv(.8,.2),uv(.8,.7),uv(.2,.7)],'azulclaro',-.15) if n=='tras' else None); T.tubo([f(0,3,0),f(0,-3.4,-1.4)],[(0,2.),(1,2.2)],'amarelo',.12)
    elif nome=='medidor':
        bloco(T,E,H+_ry((0,4,2),E.g),(7.5,11,3),'ambar',pitch=-24,det=lambda n,uv:(T.poli([uv(.18,.12),uv(.82,.12),uv(.82,.55),uv(.18,.55)],'verde',-.25) if n in('frente','tras') else None)); T.risca([f(2.4,9,2),f(2.4,16,1)],RAMPA['metal'][3])
    elif nome=='prancheta': bloco(T,E,H+_ry((-s*6,3,1),E.g),(14,19,1.2),'terra',pitch=-24,det=lambda n,uv:(T.poli([uv(.1,.12),uv(.9,.12),uv(.9,.94),uv(.1,.94)],'creme',-.18),_papel(T,(.35,.5,.65,.8))(n,uv),T.poli([uv(.35,.02),uv(.65,.02),uv(.65,.14),uv(.35,.14)],'metal',-.1)) if n=='tras' or (n=='frente' and E.teta>90) else None)
    elif nome in('folha','lista','orcamento'): bloco(T,E,H+_ry((-s*4,5,1),E.g),(12.5,16.5,.8),'creme',pitch=-20,det=_papel(T),claro=.12)
    elif nome in('cartao','convite'):
        w,h=(11,7.5) if nome=='cartao' else (10,13); bloco(T,E,H+_ry((-s*3,4,1),E.g),(w,h,.8),'creme',pitch=-15,det=lambda n,uv:(T.poli([uv(.38,.3),uv(.5,.42),uv(.62,.3),uv(.66,.5),uv(.5,.75),uv(.34,.5)],'coral',-.1) if n in('frente','tras') else None),claro=.14)
    elif nome in('pastas','notebook'):
        if nome=='notebook': bloco(T,E,H+_ry((s*1.0,2,-1),E.g),(2,15,21),'grey',claro=.1,det=lambda n,uv: T.px([tuple(np.floor(uv(.5,.5)))],RAMPA['red'][3]) if n==('dir' if s>0 else 'esq') else None)
        else:
            for i,r in enumerate(CORES_PASTA): bloco(T,E,H+_ry((s*(-3.2+2.2*i),3+i*.7,-2-i),E.g),(2.,16,22),r,det=lambda n,uv:(T.poli([uv(.25,.25),uv(.75,.25),uv(.75,.5),uv(.25,.5)],'creme',-.1) if n in('dir','esq') else None),sombra=.12)
    elif nome=='maleta':
        w=12 if E.k>.7 else 9; bloco(T,E,H+_ry((0,-11.5,0),E.g),(9,14,25),'azul',det=lambda n,uv:(T.risca([uv(0,.32),uv(1,.32)],RAMPA['azul'][0],novo=False),T.px([tuple(np.floor(uv(.25,.34))),tuple(np.floor(uv(.72,.34)))],RAMPA['creme'][3])) if n!='cima' else None); T.risca([f(0,-4.4,-5),f(0,-1.2,-3.4),f(0,-1.2,3.4),f(0,-4.4,5)],RAMPA['shoe'][3])
    elif nome=='lanterna': a,b=f(0,1,-4),f(0,1.4,8); T.tubo([a,b],[(0,1.9),(1,1.9)],'shoe',.0,sombra=.1); T.tubo([b,f(0,1.6,11)],[(0,2.6),(1,3.2)],'metal',.05); q=f(0,1.6,11.6); T.risca([(q[0]-.5,q[1]-2),(q[0]-.5,q[1]+2)],_cor('#F8E9A8')) 
    elif nome=='rolo_massa':
        a,b=np.array(f(0,-3,1.5)),np.array(f(0,20,-9)); d=(b-a)/max(np.linalg.norm(b-a),1e-6); T.tubo([a,b+d*4],[(0,1.3),(1,1.3)],'terra',.05); T.tubo([a+d*7,b],[(0,3.),(1,3.)],'papelao',-.04,reto=(True,True),sombra=.14)
    elif nome in('pao','pao_queijo','bolacha'):
        p=np.array(f(0,8.4 if P.get('na_boca') else 4,2)); r,rx,ry={'pao':('papelao',4.8,3.4),'pao_queijo':('ambar',3.4,3.1),'bolacha':('terra',3.2,3.2)}[nome]; bola(T,p,rx,r,-.12 if nome!='bolacha' else -.05,ry)
        if nome=='pao': T.risca([p+[-2,-1.4],p+[0,.4]],RAMPA['creme'][3]); T.risca([p+[.4,-1.8],p+[2.2,0]],RAMPA['creme'][3])
        if nome=='bolacha': T.px([tuple(np.floor(p+q)) for q in([-1.4,-1],[1,-1.2],[0,1.1])],RAMPA['terra'][0])
        if nome=='pao_queijo': T.px([tuple(np.floor(p+q)) for q in([-1.2,-1.4],[.6,.4])],RAMPA['creme'][3])
        if P.get('mordido'):  # a mordida é um recorte de volta para o rosto/roupa: escurece em meia-lua
            T.risca([p+[-2.2*ex,-2.6],p+[-.8*ex,-1.6],p+[.6*ex,-2.8]],RAMPA[r][1]); T.px([tuple(np.floor(p+[-.8*ex,-2.4]))],RAMPA[r][4])
    elif nome in('buque_rosas','buque_girassois'):
        g=nome=='buque_rosas'; n=1. if g else .72; p=np.array(f(0,0,0)); q=np.array(f(-1,15*n,3)); T.poli([p+[-1.6,5],p+[1.8,5],q+[8*n,1],q+[-8*n,1]],'creme' if g else 'papelao',.0,sombra=.14)
        pos=[(-6,0),(-2,-3),(3,-2.6),(6.4,.4),(-4,-5.6),(1,-7.2),(5,-6),(0,.6)] if g else [(-3.6,-1),(3.4,-1.6),(0,-5.4)]
        for x,y in pos[:2]: T.px([tuple(np.floor(q+np.array([x*1.2-2,y-2])))],RAMPA['verde'][3])
        bola(T,q+[0,-1],9.4*n,'verde',.12,4.6)
        for i,(x,y) in enumerate(pos):
            z=q+np.array([x,y])
            if g: bola(T,z,2.7,'coral',-.10+.03*x,sombra=.18); T.px([tuple(np.floor(z)),tuple(np.floor(z+[1,.6]))],RAMPA['coral'][1])
            else: bola(T,z,3.5,'amarelo',-.12,sombra=.2); bola(T,z,1.4,'brown',.0,sombra=0)
    elif nome=='caixa_anel':
        ab=P.get('dois'); p0=H if not ab else (np.array(E.br['e'][2])+H)/2; bloco(T,E,p0+_ry((0,2.6,2),E.g),(6.5,4,6),'vinho',claro=.1); bloco(T,E,p0+_ry((0,6.8,-1.6),E.g),(6.5,5,1.6),'vinho',pitch=-18,claro=.02); q=np.floor(E.tela(p0+_ry((0,5.2,2.5),E.g))[0]); T.px([tuple(q),tuple(q+[0,-1])],_cor('#F2CB66')); T.px([tuple(q+[0,-2])],_cor('#FFFFFF'))
    elif nome=='chave_fenda':
        up=f(0,17,1); p=np.array(f(0,3,0)); T.risca([p,up],_cor('#C9C4B0'),2 if T.E<1.3 else 3); T.tubo([f(0,-3,0),f(0,6,.4)],[(0,1.7),(1,1.8)],'red',-.1)
    elif nome=='chave_inglesa': a,b=np.array(f(0,-3,0)),np.array(f(0,13,2)); T.tubo([a,b],[(0,1.3),(1,1.3)],'metal',-.08,sombra=.1); bola(T,b+[0,-1.5],3.2,'metal',-.05); T.px([tuple(np.floor(b+[0,-4])),tuple(np.floor(b+[0,-3])),tuple(np.floor(b+[0,-2]))],RAMPA['metal'][0])
    elif nome=='pinca': a=np.array(f(0,2,0)); b=np.array(f(0,-6,8)); T.risca([a+[-1,0],b],RAMPA['metal'][4]); T.risca([a+[1,0],b],RAMPA['metal'][2])
    elif nome=='caneta': T.risca([f(0,6,-1),f(0,-3,4)],RAMPA['red'][3],1 if T.E<1.3 else 2)
    elif nome=='caneca': p=np.array(f(0,2.6,2.6)); T.poli([p+[-3,-3.4],p+[3,-3.4],p+[2.7,3.4],p+[-2.7,3.4]],'white',-.1,sombra=.12); T.risca([p+[-2.4,-3.2],p+[2.4,-3.2]],RAMPA['brown'][1])
    elif nome=='guardanapo': p=np.array(f(0,2,1.5)); T.poli([p+[-3.4,-3],p+[2.6,-3.6],p+[3.6,2],p+[1,4.4],p+[-3,3]],'white',-.16,[[p+[-1,-2],p+[.6,2.4]]],sombra=.1)
    elif nome=='cabo':
        p=np.array(f(0,-4,1))
        for r in(6,4.4): T.risca([(p[0]+r*cos(a)*.8,p[1]+r*sin(a)) for a in np.linspace(0,2*pi,22)],RAMPA['red'][3 if r>5 else 2])
        T.risca([(p[0]+5.2*cos(a)*.8,p[1]+5.2*sin(a)) for a in np.linspace(0,2*pi,22)],RAMPA['creme'][3])
    elif nome=='trena': p=np.array(f(0,2.5,2)); T.poli([p+[-3,-3],p+[3,-3],p+[3,3],p+[-3,3]],'ambar',-.1,sombra=.12); T.risca([p+[-3*ex,2],p+[-13*ex,2]],RAMPA['amarelo'][3]); T.px([tuple(np.floor(p))],RAMPA['shoe'][1])
    elif nome=='dinossauro':
        p=np.floor(np.array(f(0,4,2))); 
        for y,q in enumerate(['..NNN.','..NkNN','..NN..','NNNNn.','NNNNN.','.N.N..']):
            for x,ch in enumerate(q):
                if ch!='.': T.px([tuple(p+[(x-3)*ex,y-5])],{'N':RAMPA['dino'][3],'n':RAMPA['dino'][4],'k':RAMPA['shoe'][0]}[ch])
    elif nome=='fone': p=np.array(f(0,1,1)); T.risca([p+[-5,6],p+[-5,1],p+[-2,-3],p+[2,-3],p+[5,1],p+[5,6]],RAMPA['white'][3],2 if T.E>1.3 else 1); bola(T,p+[-5,6],2.2,'red',-.1); bola(T,p+[5,6],2.2,'red',.1)
def nas_duas(T,E,nome,t,P):
    """Objeto grande, entre as duas mãos."""
    A,B=np.array(E.br['e'][2]),np.array(E.br['d'][2]); M=(A+B)/2; m=lambda l,y,f: M+_ry(np.array([l,y,f],float),E.g); kk=1. if E.k>.7 else .7
    if nome=='caixa': bloco(T,E,m(0,5.5,2),(24*kk,18*kk,17*kk),'papelao',det=lambda n,uv: (T.poli([uv(.42,0),uv(.58,0),uv(.58,1),uv(.42,1)],'creme',.06) if n=='cima' else T.poli([uv(.42,0),uv(.58,0),uv(.58,.3),uv(.42,.3)],'creme',.1) if n in('frente','tras') else None))
    elif nome=='computador': 
        def d(n,uv):
            if n=='frente' or n=='tras': T.risca([uv(.08,.3),uv(.5,.3)],RAMPA['metal'][3]); T.risca([uv(.08,.5),uv(.5,.5)],RAMPA['shoe'][3]); T.px([tuple(np.floor(uv(.85,.5)))],_cor('#7BD67A'))
            if n in('esq','dir'):
                for v in(.35,.5,.65): T.risca([uv(.25,v),uv(.75,v)],RAMPA['shoe'][0],novo=False)
        bloco(T,E,m(0,5,2),(27,13,21),'slate',det=d)
    elif nome=='cobertor':
        c0=np.array(E.tela(m(0,5,1))[0]); lado=abs(E.teta-90)<30; rx=13.5 if lado else 15; b=sin(2*pi*t/.62)
        # o fio e a tomada balançam por baixo: é a pista de que não é um bebê
        q=np.array([c0[0]+4*E.esp,c0[1]+8]); s1=q+[1.5*b,12]; s2=q+[4.*sin(2*pi*(t/.62-.12)),26+1.5*abs(b)]; T.risca([q,q+[.6*b,6],s1,s2],RAMPA['shoe'][2],1 if T.E<1.3 else 2); T.poli([s2+[-1.8,-1],s2+[1.8,-1],s2+[1.8,3],s2+[-1.8,3]],'claro',-.1); T.risca([s2+[-1,3],s2+[-1,5]],RAMPA['metal'][4]); T.risca([s2+[1,3],s2+[1,5]],RAMPA['metal'][4])
        pts=[(-1,-.2),(-.86,-.72),(-.4,-.95),(.1,-.9),(.6,-1.02),(.95,-.55),(1.02,.1),(.8,.72),(.3,.9),(-.3,1.),(-.8,.78)]; pts=[tuple(c0+[x*rx*E.esp,y*9.5]) for x,y in pts]
        r=lambda x,y: tuple(c0+[x*rx*E.esp,y*9.5])
        mk,cx=T.poli(pts,'azul',.02,[[r(-.7,-.3),r(-.2,.1),r(.2,.7)],[r(.5,-.8),r(.3,-.1),r(.7,.4)],[r(-.6,.5),r(-.1,.8)]],anc=tuple(np.round(c0-[44,60])),sombra=.16)
        yy=np.arange(cx[0].start,cx[0].stop)[:,None]-int(round((c0[1]+34)*T.E)); xx=np.arange(cx[1].start,cx[1].stop)[None]-int(round((c0[0]+46)*T.E)); p=int(round(6*max(T.E,.8))); d1=mk&((xx+yy)%p==0); d2=mk&((xx-yy)%p==0); T.img[cx][d1]=T.img[cx][d1]*.45+_cor('#C2463C')*.55; T.img[cx][d2]=T.img[cx][d2]*.6+_cor('#E0D7B8')*.4
        T.poli([r(.55,-.98),r(.98,-.6),r(.9,-.25),r(.5,-.55)],'slate',-.1)
    elif nome=='pilha':
        for i,r in enumerate(CORES_PASTA): bloco(T,E,m(0,1.5+3.2*i,2),(22,3,17),r,yaw=(i-1)*2)
    elif nome in('bandeja','assadeira'):
        w,d=(24,17) if nome=='bandeja' else (30,21); bloco(T,E,m(0,1,3),(w,2.,d),'metal')
        itens=P.get('itens') or ('pao' if nome=='assadeira' else None)
        if itens=='pao':
            for f in(-6,0,6):
                for l in(-10.5,-3.5,3.5,10.5): bola(T,E.tela(m(l,3.6,3+f))[0],3.1,'papelao',-.14,2.2,sombra=.2)
        elif itens=='shiva':
            for l in(-8,-1.5,4): bola(T,E.tela(m(l,3.4,3))[0],2.7,'terra',-.08,1.8,sombra=.2)
            q=np.floor(E.tela(m(9,3.,3))[0]); 
            for y,s in enumerate(['..NN.','..NkN','..N..','NNNN.','N.N..']):
                for x,ch in enumerate(s):
                    if ch!='.': T.px([tuple(q+[(x-2)*E.esp,y-4])],{'N':RAMPA['dino'][3],'k':RAMPA['shoe'][0]}[ch])
    elif nome=='placa': bloco(T,E,m(0,5,2),(27,15,1.6),'creme',det=lambda n,uv: (T.risca([uv(.04,.08),uv(.96,.08),uv(.96,.92),uv(.04,.92),uv(.04,.08)],RAMPA['red'][3],novo=False),T.risca([uv(.2,.4),uv(.8,.4)],RAMPA['shoe'][2],novo=False),T.risca([uv(.3,.62),uv(.7,.62)],RAMPA['shoe'][2],novo=False)) if n in('frente','tras') else None)
    elif nome=='gato':
        from gente_gato import gato_no_colo; gato_no_colo(T,E,m,t,P)
def escada_ombro(T,E,t,longe=False):
    """Escada carregada de lado sobre o ombro 'dir'. longe=True desenha só a parte que passa por trás da cabeça."""
    O=np.array(E.od); g=lambda y,f: E.tela(O+_ry(np.array([4.5,y,f],float),E.g))[0]
    for y,r in((8.5,-.05),(-2.5,.12)): T.tubo([g(y,-46),g(y,46)],[(0,1.35),(1,1.35)],'ambar',r,sombra=.12)
    for f in range(-42,46,12): T.tubo([g(7.4,f),g(-1.6,f)],[(0,1.),(1,1.)],'ambar',.18)
# vestir por cima ----------------------------------------------------------------------------------------------------------
def enfeites(T,info,quem,c,x,vista,espelho):
    """fone, lupa, capacete e farinha, presos à cabeça e ao tronco."""
    H=info['cabeca']; s=-1 if espelho else 1; q=lambda x_,y_: np.array([H[0]+s*x_,H[1]+y_]); g=1 if T.E<1.3 else 2
    if x.get('fone'):
        if vista=='lado': T.risca([q(-1.5,-21.5),q(.5,-22),q(2.,-20),q(2.4,-13)],RAMPA['white'][3],g); bola(T,q(1.6,-9.5),2.6,'red',-.08,3.4); T.risca([q(0,-7),q(-5,-3.5),q(-9,-3.5)],RAMPA['shoe'][3]); T.risca([q(-9.5,-3.5),q(-8.5,-3.5)],RAMPA['red'][3])
        elif vista=='frente': T.risca([q(-9.3,-13),q(-9.,-18),q(-5,-22.3),q(3,-22.3),q(7.5,-19),q(8.6,-13)],RAMPA['white'][3],g); bola(T,q(8.6,-9.8),2.2,'red',.1,3.2); bola(T,q(-9.2,-9.8),1.6,'red',-.1,3.); T.risca([q(-9.5,-7),q(-7.5,-3.2),q(-4.5,-3)],RAMPA['shoe'][3])
        else: T.risca([q(-9.3,-11),q(-9.,-17),q(-5,-22.3),q(4,-22.3),q(8,-17),q(8.6,-11)],RAMPA['white'][3],g); bola(T,q(8.4,-9.6),1.9,'red',.1,3.); bola(T,q(-9.4,-9.6),1.9,'red',-.1,3.)
    if x.get('lupa'):
        y=-15.5; bx=x['lupa']=='baixa'
        if vista=='lado': T.risca([q(-8,y),q(8.4,y-1)],RAMPA['shoe'][2],2*g); T.poli([q(-11,(-13.5 if bx else -20.5)),q(-7.,(-13.5 if bx else -20.5)),q(-7.,(-8.5 if bx else -15.5)),q(-11,(-8.5 if bx else -15.5))],'azulclaro',-.2)
        elif vista=='frente':
            T.risca([q(-7.6,y),q(8.4,y)],RAMPA['shoe'][2],2*g); y0=-13.5 if bx else -21.; T.poli([q(-7.4,y0),q(5.6,y0),q(5.2,y0+5.2),q(-7.,y0+5.2)],'shoe',-.05); T.poli([q(-6.4,y0+1),q(-1.6,y0+1),q(-1.6,y0+4.2),q(-6.2,y0+4.2)],'azulclaro',-.22); T.poli([q(-.4,y0+1),q(4.6,y0+1),q(4.4,y0+4.2),q(-.4,y0+4.2)],'azulclaro',-.16)
        else: T.risca([q(-8,y),q(8,y)],RAMPA['shoe'][2],2*g)
    if x.get('capacete'):
        T.poli([q(-9.5,-14.5),q(-9.2,-18),q(-6.5,-22),q(-1.5,-24.2),q(3.5,-23.8),q(7.6,-20.5),q(9.2,-14.5)],'white',-.12); b=(-13 if vista=='lado' else -11.) if vista in('frente','lado') else -9.6; T.poli([q(b,-15.2),q(9.6,-15.2),q(9.6,-13.6),q(b,-13.4)],'white',-.05); T.risca([q(-1.5,-24),q(-1.5,-19)],RAMPA['white'][2],novo=False)
    if x.get('arnes'):
        V=info['V']; r=RAMPA['ambar']; w=2 if T.E<1.3 else 3
        for a,b in (((36,41),(40,74)),((53,41),(49,74))) if vista=='frente' else (((44,41),(44,74)),) if vista=='lado' else (((36,41),(52,74)),((53,41),(37,74))): T.risca([V(*a),V(*b)],r[3 if a[0]<45 else 2],w,novo=False)
        T.risca([V(33,56),V(56,56)],r[2],w,novo=False); T.risca([V(33,73),V(57,73)],r[3],w,novo=False)
    if quem=='crianca' and x.get('capuz')=='baixo':
        V=info['V']; a,b=(V(30,41),V(58,41)) if vista!='lado' else (V(43,43),V(56,41)); T.tubo([a,b],[(0,3.),(1,3.4)],'amarelo',.12,sombra=.12) if vista!='frente' else (T.tubo([V(33,42),V(41,45)],[(0,2.8),(1,1.8)],'amarelo',.0),T.tubo([V(56,42),V(48,45)],[(0,2.8),(1,1.8)],'amarelo',.25))
    if x.get('farinha'):
        r=np.random.default_rng(4); V=info['V']; f=x['farinha'] if x['farinha'] is not True else 1.
        for i in range(int(46*f)):
            a,b=r.uniform(33,56),r.triangular(42,70,76); p=np.floor(np.array(V(a,b))); T_=T.m[int((p[1]+34)*T.E),int((p[0]+46)*T.E)]
            if T_: T.px([tuple(p)],RAMPA['white'][4 if i%3 else 3])
        for a,b in((-6,-6.5),(-5,-5.8),(4,-7.),(-2,-15.5),(3,-18)): 
            if vista=='frente': T.px([tuple(np.floor(q(a,b)))],RAMPA['white'][4])
def avental_extra(T,V,vista,ramp='white'):
    N=lambda pts:[V(*p) for p in pts]; A=RAMPA[ramp]
    if vista=='frente': T.risca(N([(37.5,39.5),(38.5,50)]),A[3]); T.risca(N([(51.5,39.5),(50.5,50)]),A[2]); T.poli(N([(37.5,49),(51.5,49),(53,60),(57.4,63),(57.6,90),(32,90),(32,63),(36,60)]),ramp,-.0,[N([(36,82),(39,87)]),N([(50,80),(53,87)]),N([(34,66),(40,69)])],sombra=.14); T.risca(N([(38,72),(51.5,72)]),A[1]); T.risca(N([(38,72),(38,80),(51.5,80),(51.5,72)]),A[1])
    elif vista=='lado': T.poli(N([(37.4,49),(41,49),(42,60),(47,63),(47,90),(34,90),(34.4,62),(34.4,54)]),ramp,-.02,[N([(38,80),(41,87)])],sombra=.12); T.risca(N([(40.5,49),(43,40)]),A[3]); T.risca(N([(46.5,64),(52.6,64.5)]),A[3])
    else: T.risca(N([(38,40),(44.5,50)]),A[3]); T.risca(N([(51,40),(44.5,50)]),A[3]); T.risca(N([(32,63.5),(58,63.5)]),A[3]); T.risca(N([(43,64),(41,73)]),A[3]); T.risca(N([(46,64),(48,72)]),A[2])
