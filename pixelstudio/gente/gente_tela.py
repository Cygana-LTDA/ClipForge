"""Tela de desenho dos personagens: polígonos e tubos sombreados em rampas de 5 cores, luz da esquerda.

As medidas são as do desenho aprovado: 1 unidade = 1 px na escala 1 (63 por metro), chão em y=128, centro do corpo em x=44,5.
A escala E muda a grade, não o desenho: a geometria é a mesma e os detalhes (dobras, fios) continuam com 1 px.
Cada ponto guarda a rampa e o tom (0..1), para que uma parte possa fazer sombra em outra sem sair da paleta.
"""
import numpy as np
def hexs(*h): return np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in h],np.float32)/255
CORTES=np.array([.12,.36,.66,.90],np.float32)
X0,X1,Y0,Y1=-46,136,-34,150
def _box(a):
    p=np.pad(a,((2,1),(2,1)),'edge').cumsum(0).cumsum(1); return (p[3:,3:]-p[:-3,3:]-p[3:,:-3]+p[:-3,:-3])/9
def _ruido():
    # O mesmo grão do desenho aprovado (semente 11, 136x88): é o que deixa a pose parada idêntica.
    n=np.random.default_rng(11).random((136,88)).astype(float)
    for _ in range(3): n=_box(n)
    return ((n-n.mean())/n.std()).astype(np.float32)
RUIDO=_ruido()
RAMPA={}
def _lima(m):
    """Tira dentes de 1 ou 2 px da borda: só fica o pixel que está numa coluna de 3 ou mais."""
    z=np.pad(m,((2,2),(0,0))); r=z[:-2]&z[1:-1]&z[2:]; return m&(r[:-2]|r[1:-1]|r[2:])
def rampa(nome,*cores): RAMPA[nome]=hexs(*cores)
for _n,_c in {'black':('#08090D','#111219','#1B1D27','#292B36','#403C40'),'pants':('#07080B','#0F1117','#181B22','#242830','#34363A'),
 'slate':('#0B0E14','#171C25','#26303B','#374450','#505A5C'),'brown':('#120C12','#2A1A22','#452B28','#5C3D2B','#7A5932'),
 'white':('#38333F','#665F68','#9A9189','#C2B89E','#DAD0B0'),'grey':('#201F28','#3C3B45','#5C5B60','#7F7C76','#9C9682'),
 'navy':('#090B16','#141A30','#212B49','#34426A','#4C5B7A'),'jacket':('#0C0A10','#1A161E','#2A2429','#3D3532','#574A3A'),
 'fair':('#3A2430','#74483F','#A06E55','#C49A78','#D9B592'),'tan':('#33202B','#643B34','#90583F','#B5805A','#CC9C72'),'browns':('#2B1A26','#54302C','#7C4933','#9E6A47','#B88659'),
 'shoe':('#050608','#0D0E12','#1A1B21','#2B2C31','#45433F'),'sneak':('#45404A','#7A737A','#ACA496','#CFC5AA','#E0D7B8'),'red':('#2C0A12','#56111A','#8A1B23','#B02C2A','#C9493A'),
 # elenco de apoio e objetos
 'escura':('#1C1018','#3A2022','#5A3429','#7A4C36','#966548'),'rosada':('#40242E','#824B46','#B0745F','#D3A184','#E6C2A0'),
 'azulclaro':('#2B3044','#4E5A74','#7788A0','#A3B2BC','#C6CEC6'),'vinho':('#1C0912','#3A101E','#5C1A2B','#7E2C38','#A04A48'),
 'lilas':('#2A2036','#4B3D5A','#71607E','#978499','#B8A6AC'),'mostarda':('#38201C','#6A4020','#9C6726','#C28F36','#D9B257'),
 'verde':('#0E1A1A','#1B322C','#2E4E3E','#486B4F','#6E8A62'),'oliva':('#16160F','#2C2C1C','#46452A','#64623A','#86824F'),
 'creme':('#4A3C40','#83706A','#B9A48A','#D8C7A2','#E8DDBC'),'terra':('#2A1218','#552423','#83402E','#AB623E','#C98855'),
 'papelao':('#2E1E20','#5A3D2E','#8A6340','#B08856','#CCAA74'),'metal':('#1E212A','#3C424D','#666D76','#979B99','#C6C4B4'),
 'ambar':('#3A1C10','#7A4412','#B87318','#E0A030','#F2CB66'),'azul':('#0C1530','#182B58','#28488A','#3F6CB4','#6E9AD0'),'coral':('#3A0C20','#7A1C38','#B4304C','#DE5262','#EE7E7C')}.items(): rampa(_n,*_c)

class Tela:
    def __init__(s,E=1.):
        s.E=E; s.w=int(round((X1-X0)*E)); s.h=int(round((Y1-Y0)*E))
        s.img=np.zeros((s.h,s.w,3),np.float32); s.m=np.zeros((s.h,s.w),bool); s.t=np.zeros((s.h,s.w),np.float32); s.r=np.full((s.h,s.w),-1,np.int16); s.nomes=[]
        s.xs=(np.arange(s.w)+.5)/E+X0; s.ys=(np.arange(s.h)+.5)/E+Y0
    # auxiliares ------------------------------------------------------------------------------------------------
    def _id(s,r):
        if r not in s.nomes: s.nomes.append(r)
        return s.nomes.index(r)
    def _caixa(s,x0,y0,x1,y1):
        E=s.E; a=max(0,int(np.floor((x0-X0)*E))-2); b=min(s.w,int(np.ceil((x1-X0)*E))+3); c=max(0,int(np.floor((y0-Y0)*E))-2); d=min(s.h,int(np.ceil((y1-Y0)*E))+3)
        return slice(c,max(c,d)),slice(a,max(a,b))
    def _grao(s,cx,anc):
        ix=(np.arange(cx[1].start,cx[1].stop)+int(round((X0-anc[0])*s.E)))%88; iy=(np.arange(cx[0].start,cx[0].stop)+int(round((Y0-anc[1])*s.E)))%136
        return RUIDO[np.ix_(iy,ix)]
    def dentro(s,pts,cx=None):
        P=np.asarray(pts,float); cx=cx or s._caixa(P[:,0].min(),P[:,1].min(),P[:,0].max(),P[:,1].max()); xx=s.xs[cx[1]][None,:]; yy=s.ys[cx[0]][:,None]; ins=np.zeros((yy.shape[0],xx.shape[1]),bool)
        for (x1,y1),(x2,y2) in zip(P,np.roll(P,-1,0)):
            if y1!=y2: ins^=((y1>yy)!=(y2>yy))&(xx<(x2-x1)*(yy-y1)/(y2-y1)+x1)
        return ins,cx
    def _pinta(s,cx,m,ramp,t,sombra=0.):
        if sombra:
            # contato: a parte da frente escurece 1 px à direita e embaixo do que já está desenhado
            q=np.zeros_like(m); q[1:,1:]|=m[:-1,:-1]; q[:,1:]|=m[:,:-1]; q&=~m&s.m[cx]
            if q.any():
                T=s.t[cx]; T[q]-=sombra; s._recolore(cx,q)
        k=s._id(ramp); s.t[cx][m]=t[m]; s.r[cx][m]=k; s.m[cx][m]=True; s.img[cx][m]=RAMPA[ramp][np.digitize(t[m],CORTES)]
    def _recolore(s,cx,q):
        r=s.r[cx][q]; t=s.t[cx][q]; c=s.img[cx][q]
        for k in np.unique(r):
            if k>=0: j=r==k; c[j]=RAMPA[s.nomes[k]][np.digitize(t[j],CORTES)]
        s.img[cx][q]=c
    def _linha(s,b,cx,pts,esp=1):
        E=s.E; oy,ox=cx[0].start,cx[1].start; H,W=b.shape
        for (x1,y1),(x2,y2) in zip(pts,pts[1:]):
            x1,y1,x2,y2=(x1-X0)*E,(y1-Y0)*E,(x2-X0)*E,(y2-Y0)*E; n=int(max(abs(x2-x1),abs(y2-y1))*1.4)+1; i=np.arange(n+1)/n
            c=(x1+(x2-x1)*i).astype(int)-ox; l=(y1+(y2-y1)*i).astype(int)-oy
            for dy in range(esp):
                for dx in range(esp):
                    k=(l+dy>=0)&(l+dy<H)&(c+dx>=0)&(c+dx<W); b[l[k]+dy,c[k]+dx]=True
        return b
    # partes ----------------------------------------------------------------------------------------------------
    def poli(s,pts,ramp,shade=0.,folds=(),lift=0.,anc=(0,0),sombra=0.,queda=.68):
        """Forma plana, clara à esquerda e escura à direita; dobra = risco escuro com um fio claro acima."""
        m,cx=s.dentro(pts)
        if getattr(s,'lima',False) and m.shape[0]>9 and m.shape[1]>9: m=_lima(m)
        elif getattr(s,'lima',False) and m.shape[1]>9: m=_lima(m.T).T
        if not m.any(): return m,cx
        W=m.shape[1]; a=m.any(1); xl=np.where(a,m.argmax(1),0)[:,None]; xr=np.where(a,W-m[:,::-1].argmax(1),1)[:,None]
        u=(np.arange(W)[None]-xl)/np.maximum(xr-xl,1); t=(.86-(.86-.18)*u if queda==.68 else .52+queda*(.5-u))-shade+lift+s._grao(cx,anc)*.045
        s._pinta(cx,m,ramp,s._dobras(t,cx,folds),sombra); return m,cx
    def _dobras(s,t,cx,folds):
        for f in folds:
            b=s._linha(np.zeros(t.shape,bool),cx,f); t=t-.34*b; t=t+.20*(np.roll(b,(-1,-1),(0,1))&~b)
        return t.astype(np.float32)
    def tubo(s,J,larg,ramp,shade=0.,s0=0.,s1=None,reto=(False,False),dobras=(),flex=0.,anc=(0,0),sombra=0.,raio=4.,lift=0.,pontos=(),faixa=()):
        """Membro com 2 ou 3 juntas. s = 0..1 no primeiro osso, 1..2 no segundo; larg = [(s, meia largura)].
        dobras = [(s, u0, u1, inclinação, força)]; flex = quanto a junta do meio dobra (0..1): abre pregas do lado de dentro.
        pontos = [(s, u, cor)] pinta um pixel; faixa = [(sa, sb, cor)] pinta uma volta inteira (punho, relógio)."""
        J=[np.asarray(j,float) for j in J]; n=len(J)-1; s1=n if s1 is None else s1
        P=[];S=[]
        if n==1: P=[J[0],J[1]]; S=[0.,1.]
        else:
            la,lb=np.linalg.norm(J[1]-J[0]),np.linalg.norm(J[2]-J[1]); ra=min(raio,la*.45); rb=min(raio,lb*.45); ka=1-ra/max(la,1e-6); kb=rb/max(lb,1e-6)
            A=J[0]+(J[1]-J[0])*ka; B=J[1]+(J[2]-J[1])*kb; P=[J[0]];S=[0.]
            for i in range(6):
                q=i/5; P.append((1-q)**2*A+2*q*(1-q)*J[1]+q*q*B); S.append(ka+(1+kb-ka)*q)
            P.append(J[2]);S.append(2.)
        P=np.array(P);S=np.array(S)
        # recorta o trecho s0..s1
        def em(v): return np.array([np.interp(v,S,P[:,0]),np.interp(v,S,P[:,1])])
        k=(S>s0+1e-6)&(S<s1-1e-6); P,S=np.vstack([em(s0)[None],P[k],em(s1)[None]]),np.concatenate([[s0],S[k],[s1]])
        lx=np.array([a for a,_ in larg]); lw=np.array([b for _,b in larg]); R=lw.max()+1
        cx=s._caixa(P[:,0].min()-R,P[:,1].min()-R,P[:,0].max()+R,P[:,1].max()+R)
        xx=s.xs[cx[1]][None,:,None]; yy=s.ys[cx[0]][:,None,None]
        A=P[:-1];D=P[1:]-A;L2=np.maximum((D**2).sum(1),1e-9); q=((xx-A[:,0])*D[:,0]+(yy-A[:,1])*D[:,1])/L2; qc=np.clip(q,0,1)
        ex=xx-A[:,0]-qc*D[:,0]; ey=yy-A[:,1]-qc*D[:,1]; d2=ex*ex+ey*ey; i=d2.argmin(-1); I=np.ogrid[:i.shape[0],:i.shape[1]]; g=lambda a:a[I[0],I[1],i]
        d=np.sqrt(g(d2)); q=g(q); sv=S[i]+(S[i+1]-S[i])*np.clip(q,0,1); w=np.interp(sv,lx,lw); m=d<=w
        if reto[0]: m&=~((i==0)&(q<0))
        if reto[1]: m&=~((i==len(A)-1)&(q>1))
        if lw.max()>3.2: m=_lima(m)&_lima(m.T).T
        if not m.any(): return m,cx
        Lz=np.sqrt(L2); nx=-D[i,1]/Lz[i]; ny=D[i,0]/Lz[i]; lado=np.sign(D[i,0]*g(ey)-D[i,1]*g(ex)); lado=np.where(lado==0,1,lado); rel=lado*d/np.maximum(w,.5)
        c=np.clip((nx*-.80+ny*-.60)*1.7,-1,1); u=.5-.5*rel*c
        # perto das pontas arredondadas a luz também vem de cima
        t=.86-.68*u-shade+lift+s._grao(cx,anc)*.045
        comp=np.concatenate([[0],np.cumsum(Lz)]); ds=comp[i]+np.clip(q,0,1)*Lz[i]; px=1/s.E
        U=.5-.5*rel*np.where(c>=0,1,-1)
        def onde(v): return np.interp(v,S,comp)
        def prega(sv0,u0,u1,inc,f):
            nonlocal t
            z=ds-onde(sv0)-inc*(U-.5); f_=(U>=u0)&(U<=u1); t=t-f*(f_&(np.abs(z)<=.5*px)); t=t+.55*f*(f_&(z<-.5*px)&(z>=-1.5*px))
        for dd in dobras: prega(*dd)
        if flex>.25 and n==2:
            # lado de dentro da junta: pregas curtas que apontam para a dobra; lado de fora: pano esticado, mais claro
            v1=J[1]-J[0]; v2=J[2]-J[1]; dentro=np.sign(v1[0]*v2[1]-v1[1]*v2[0]); rin=rel*dentro; f=min(1.,(flex-.25)*1.6)
            for o in (-3.2,-.6,2.2):
                z=ds-onde(1.)-o-(o*.22)*(1-rin)*3; t=t-.30*f*((rin>.05)&(np.abs(z)<=.5*px))
            t=t+.10*f*((rin<-.35)&(np.abs(ds-onde(1.))<4.5))
        s._pinta(cx,m,ramp,t.astype(np.float32),sombra)
        for a,b,cor in faixa:
            z=m&(sv>=a)&(sv<=b); s.img[cx][z]=cor(U[z]) if callable(cor) else cor; s.r[cx][z]=-1
        for a,b,cor in pontos:
            if not s0<=a<=s1: continue
            z=np.where(m,(ds-onde(a))**2+((U-b)*2*w)**2,9e9); k=np.unravel_index(z.argmin(),z.shape); s.img[cx][k]=cor; s.r[cx][k]=-1
        return m,cx
    def casco(s,pts,ramp,shade=0.,sombra=0.,sola=None,anc=(0,0)):
        """Envoltória convexa de pontos projetados (sapato, caixa); sola = cor da última linha."""
        P=sorted(set((round(float(a),3),round(float(b),3)) for a,b in pts))
        def meia(P):
            h=[]
            for p in P:
                while len(h)>1 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0])<=0: h.pop()
                h.append(p)
            return h[:-1]
        m,cx=s.poli(meia(P)+meia(P[::-1]),ramp,shade,anc=anc,sombra=sombra)
        if sola is not None and m.any():
            b=m&~np.vstack([m[1:],np.zeros((1,m.shape[1]),bool)]); s.img[cx][b]=sola; s.r[cx][b]=-1
        return m,cx
    # detalhes --------------------------------------------------------------------------------------------------
    def px(s,pts,cor,fio=None):
        """Pixels soltos do desenho. Fora da escala 1, 'fio' (linha pelos mesmos pontos) evita pontos duplos ou perdidos."""
        if abs(s.E-1)>1e-6 and fio is not None: return s.risca(fio,cor)
        for x,y in pts:
            c=int(np.floor((x+.5-X0)*s.E)); l=int(np.floor((y+.5-Y0)*s.E))
            if s.E>=1.5:
                a,b=int(np.floor((x-X0)*s.E+.5)),int(np.floor((y-Y0)*s.E+.5)); a2,b2=int(np.floor((x+1-X0)*s.E+.5)),int(np.floor((y+1-Y0)*s.E+.5)); s.img[b:b2,a:a2]=cor; s.r[b:b2,a:a2]=-1; s.m[b:b2,a:a2]=True
            elif 0<=l<s.h and 0<=c<s.w: s.img[l,c]=cor; s.r[l,c]=-1; s.m[l,c]=True
    def risca(s,pts,cor,esp=1,so=None,novo=True):
        """Linha de 1 px. so = máscara de tela inteira que limita."""
        b=np.zeros((s.h,s.w),bool); cx=(slice(0,s.h),slice(0,s.w)); s._linha(b,cx,pts,esp)
        if so is not None: b&=so
        if not novo: b&=s.m
        s.img[b]=cor; s.r[b]=-1; s.m[b]=True; return b
    def recorta(s,ancora=(44.5,128)):
        """Devolve (img, m, âncora) no menor retângulo."""
        a=np.where(s.m.any(1))[0]; b=np.where(s.m.any(0))[0]
        if not len(a): return s.img[:1,:1],s.m[:1,:1],(0,0),(0,0)
        y0,y1,x0,x1=a[0],a[-1]+1,b[0],b[-1]+1
        return s.img[y0:y1,x0:x1].copy(),s.m[y0:y1,x0:x1].copy(),((ancora[0]-X0)*s.E-x0,(ancora[1]-Y0)*s.E-y0),(x0,y0)
    def tela(s,x,y): return (x-X0)*s.E,(y-Y0)*s.E
