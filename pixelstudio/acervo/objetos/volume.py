"""Peças de volume: desenhadas em três dimensões, giram e são refeitas na distância da câmera, sem esticar pixel. Três jeitos de usar:
    boia_pato(S, x, z, giro=30)                        dentro de um @ambiente; movel(S, 'pato', x, z, ...) faz o mesmo com qualquer forma de FORMAS
    solto('coco', pos=(x, y, z), tomba=lambda t: 90*t)  um Solto(...) do plano; cada parâmetro pode ser função de t
    solto_de_perto('virgula', pos, e=4.)               o mesmo, de pixel fino, para o que passa a 1 m da câmera
    peca('coco', escala, giro=, incl=, tomba=)         só o desenho: (img, m, ancora, z)
Forma nova: uma função f(P, cheio) como as daqui (gente_volume.py) e FORMAS['nome']=(f, (meia largura, quanto sobe, quanto desce)).
Unidade = 1 px na escala 1 (1/63 m); origem no chão, embaixo do meio da peça; x direita, y altura, z para quem olha."""
import functools
import numpy as np
from estudio import Solto
from gente_volume import F,NOME,Tela,Junta,material,rx,ry,rz,cone,caixa,elipse,fio,une
FICHAS=[
 {'id':'boia_pato','nome':'boia de patinho','resumo':'boia de patinho amarela, com asa e bico','canal':'livre'},
 {'id':'coco','nome':'coco verde','resumo':'coco verde; cortado=True mostra a polpa, canudo=True põe o canudo','canal':'livre'},
 {'id':'colirio','nome':'frasco de colírio','resumo':'colírio sem marca; aberto=True tira a tampa, vazio=True amassa','canal':'livre'},
 {'id':'virgula','nome':'vírgula','resumo':'vírgula gordinha, em volume; cabe na mão','canal':'livre'},
 {'id':'chiclete','nome':'vírgula de chiclete','resumo':'a vírgula grudada na sola, com fios de chiclete até o chão: h= é a altura do pé','canal':'livre'},
 {'id':'botao_pedestal','nome':'botão no pedestal','resumo':'botão vermelho num pedestal zebrado; aceso=True afunda e acende','canal':'livre'},
 {'id':'chinelos','resumo':'par de chinelos no chão','canal':'livre'},
 {'id':'bolsa_praia','nome':'bolsa de praia','resumo':'bolsa listrada com alça de corda e toalha saindo','canal':'livre'},
 {'id':'oculos_uma_lente','nome':'óculos de uma lente','resumo':'óculos escuros de uma lente só, do tamanho do olho da Cygana','canal':'cygana'},
]
EXEMPLOS={
 'boia_pato':{'args':[0,3],'kw':{'y':0.2,'giro':-35.0}},
 'coco':{'args':[0,3],'kw':{'giro':20.0,'canudo':True}},
 'colirio':{'args':[0,3]},
 'virgula':{'args':[0,3]},
 'chiclete':{'args':[0,3],'kw':{'h':20.0}},
 'botao_pedestal':{'args':[0,3],'kw':{'giro':20.0}},
 'chinelos':{'args':[0,3],'kw':{'y':0.2,'giro':-14.0,'incl':48.0}},
 'bolsa_praia':{'args':[0,3],'kw':{'giro':20.0}},
 'oculos_uma_lente':{'args':[0,3],'kw':{'y':0.3,'giro':-20.0}},
}
# tintas: seis tons da sombra à luz ----------------------------------------------------------------------------------------------------------
material('pato','#8A5A14 #C48A1C #E8B428 #F8D43C #FCE670 #FFF8C4',.965,1.05,.06)
material('asa','#7C4E12 #B47A18 #D89E22 #ECC034 #F8DA5C #FFF0A4',2.,1.05,.03)
material('bico','#7A300E #B0500F #DC7618 #F2962E #FBBB5C #FFE2A4',.975,1.05,.05)
material('coco','#12341F #1D532B #337A36 #58A046 #8AC663 #D2EC9E',.985,1.1,.0)
material('polpa','#8C9A78 #B9C4A0 #DDE2C6 #F0F1DE #FAFAEE #FFFFFF',2.,1.,.12)
material('palhinha','#17606A #1F8A92 #36B0B2 #6ED0CA #B0EAE0 #F0FFFA',2.,1.,.1)
material('frasco','#68738A #98A3B6 #C2CAD6 #E2E7EC #F4F6F6 #FFFFFF',.965,.95,.08)
material('tampa','#123A52 #1B5A78 #2A80A0 #46A6C2 #84CCDC #DDF6FA',.97,1.,.02)
material('rotulo','#4E6A80 #7492A6 #9AB6C6 #BCD2DC #D8E6EA #F0F6F6',2.,1.,.04)
material('tinta','#07080C #10121A #1A1D28 #2A2F3D #4A5268 #C6D0E4',.955,1.1,-.04)
material('aro','#0A0B11 #15171F #232631 #3A3F50 #687088 #C2CADC',.965,1.1,.02)
material('virgula','#06070B #0B0C12 #12141B #191C25 #232733 #343A4A',2.,1.05,.0)      # preto fosco: sem brilho de metal, para ler como sinal de pontuação
material('goma','#4A3440 #5E4350 #7A5A68 #96707F #AE8794 #C4A0AA',2.,1.,.05)
material('lente','#0C1F2A #123344 #1B4A5E #2A6A7E #58A2AE #C4EEEA',2.,1.,.0)
material('metal','#12141C #20242F #343A49 #4F586C #7C879E #C6D0E0',.975,1.1,.0)
material('zebra','#6E4A0C #A8740F #DCA41C #F4C534 #FBDF70 #FFF6BC',2.,1.,.04)
material('vermelho','#4E0A12 #80101A #AE1620 #D42430 #F05A56 #FFC8BC',.955,1.1,.0)
material('acesa','#A80E1A #DA1620 #F8261E #FF3E2C #FF7048 #FFE0A8',.95,.8,-.02)
material('palha','#5E3E16 #8E6424 #BE8E38 #DDB45A #F0D488 #FFF2C4',2.,1.,.04)
material('tecido','#1E4C52 #2C7074 #449694 #6CBAB0 #A2D8C8 #E0F6E8',2.,1.05,.04)
material('sola_chinelo','#23405E #32608A #4C86B0 #78AECC #AED2E2 #E4F4F6',2.,1.,.04)
# formas ------------------------------------------------------------------------------------------------------------------
def forma_pato(P,cheio=False,R=25.,r=6.6):
    """Boia de patinho deitada. Origem no meio dela; a cabeça olha para +z."""
    x,y,z=P.T; q=np.hypot(x,z); d=np.hypot(q-R,(y)*1.0)-r; ax=np.abs(x); A=np.stack([ax,y,z],1)
    pesc=cone(P,(0,1.5,R-.5),(0,13.5,R+2.),5.4,4.9); cab=elipse(P,(0,18.5,R+2.6),(7.6,7.,8.)); topete=cone(P,(0,24.5,R+2.),(0,27.6,R-1.6),1.6,.7); corpo=une(une(une(d,pesc,4.),cab,2.5),topete,1.5)
    rabo=cone(P,(0,2.,-R-1.),(0,10.,-R-7.),4.6,1.6); corpo=une(corpo,rabo,4.); asa=elipse(A,(R+r-2.2,1.4,-3.),(3.6,4.4,10.)); asa=une(asa,elipse(A,(R+r-2.8,3.4,-11.),(3.,2.8,4.6)),1.5)
    b1=elipse(P,(0,17.6,R+11.2),(4.9,1.7,5.2)); b2=elipse(P,(0,15.4,R+10.2),(3.9,1.3,4.)); ol=elipse(A,(5.5,20.,R+6.6),(1.9,2.4,2.2))
    if not cheio: return np.minimum.reduce([corpo,asa,b1,b2,ol])
    brilho=(np.abs(ax-5.6)<1.3)&(y>20.9)&(z>R+7.)
    return Junta(len(P)).poe(corpo,'pato',0).poe(asa,'asa',3).poe(b2,'bico',5).poe(b1,'bico',4).poe(ol,'tinta',0,np.where(brilho,5.,0.)).sai(True)
def forma_coco(P,cheio=False,cortado=False,canudo=False,r=7.4):
    """Coco verde. cortado: a tampa sai e aparece a polpa com o furo; canudo: com o canudo dentro."""
    x,y,z=P.T; a=np.arctan2(z,x); g=1-.035*np.cos(3*a+.6)*np.clip(1-np.abs(y-r)/r,0,1); C=np.stack([x/g,y,z/g],1); d=elipse(C,(0,r*1.04,0),(r,r*1.08,r)); q=np.hypot(x,z); alto=r*1.84
    if cortado or canudo: d=np.maximum(d,y-alto)
    cal=np.minimum(elipse(P,(0,r*2.08,0),(2.6,1.,2.6)),cone(P,(0,r*2.08,0),(.8,r*2.08+1.8,0),.9,.6)) if not(cortado or canudo) else np.full(len(P),1e3,F)
    fi=fio(P,[(.6,alto-3,.8),(1.6,alto+6,1.2),(4.6,alto+9.,1.6)],[.85,.85,.85]) if canudo else np.full(len(P),1e3,F)
    if not cheio: return np.minimum.reduce([d,cal,fi])
    topo=(y>alto-.12) if (cortado or canudo) else np.zeros(len(P),bool); furo=topo&(q<1.7); casca=topo&(q>2.9+r*.22); m=np.where(topo&~casca,NOME['polpa'],NOME['coco']); t=np.where(furo,0.,np.where(topo&~casca,4.,np.where(casca,4.,np.nan)))
    ris=(np.mod(y*1.0+x*.8,3.)<1.1)
    return Junta(len(P)).poe(d,m,np.where(topo,2,1),t).poe(cal,'palha',3).poe(fi,np.where(ris,NOME['polpa'],NOME['palhinha']),4).sai(True)
def forma_frasco(P,cheio=False,vazio=False,aberto=False):
    """Colírio branco sem marca: corpo macio, rótulo liso, bico e tampa azul. aberto: sem a tampa. vazio: amassado."""
    x,y,z=P.T; k=1-(.24*np.exp(-((y-5.5)/2.6)**2) if vazio else 0.); C=np.stack([x/k,y,z/k],1); q=np.hypot(x,z); c=np.maximum(np.hypot(C[:,0],C[:,2])-3.7,np.abs(y-4.6)-4.6)*.8; omb=cone(P,(0,8.8,0),(0,10.4,0),3.2,1.6); c=une(c,omb,1.2)
    bico=cone(P,(0,10.5,0),(0,13.2,0),1.3,.65); tp=np.maximum(np.hypot(x,z)-(2.5-.09*(y-10)),np.abs(y-12.6)-2.5)*.85
    if not cheio: return np.minimum(c,bico if aberto else tp)
    rot=(np.abs(y-4.9)<2.2)&(q>2.2); lin=rot&(np.abs(y-4.9)<.45); J=Junta(len(P)).poe(c,np.where(lin,NOME['tampa'],np.where(rot,NOME['rotulo'],NOME['frasco'])),1,None)
    return (J.poe(bico,'frasco',2) if aberto else J.poe(tp,'tampa',3)).sai(True)
def forma_virgula(P,cheio=False,r=5.):
    """A vírgula: bola e rabo, gordinha. Origem na ponta do rabo; em pé, cabe em 3 r de altura."""
    k=r/5.; d=une(elipse(P,(.6*k,10.*k,0),(5.1*k,4.9*k,3.9*k)),fio(P,[(1.9*k,9.6*k,0),(2.9*k,6.4*k,0),(1.7*k,3.5*k,0),(-.9*k,1.4*k,0),(-3.*k,.5*k,0)],[3.6*k,3.*k,2.1*k,1.2*k,.35*k]),.8*k)      # cabeça redonda e rabo gordo que afina: lê como sinal, não como balão
    return Junta(len(P)).poe(d,'virgula',1).sai(True) if cheio else d
def forma_chiclete(P,cheio=False,h=20.,r=6.2,dx=5.):
    """A vírgula grudada na sola, a h do chão: ela inteira, cabeça redonda e rabo curvo, pendurada embaixo do pé, e DELA saem os fios de chiclete até a poça.
    Com o pé do olho em p=(x, y, z), h=1.2*y encosta na sola. h pequeno = só a vírgula amassada no chão."""
    x,y,z=P.T; k=min(1.,max(.30,h/(2.9*r))); q=np.stack([x,(y-h)/k,z],1); b=-r*.92; cab=elipse(q,(0,b,0),(r*1.04,r,r*.7))      # k: perto do chão ela amassa
    rabo=fio(q,[(r*.28,b-.1*r,0),(r*.44,b-r*.72,0),(r*.20,b-r*1.34,0),(-r*.34,b-r*1.78,0),(-r*.80,b-r*1.98,0)],[r*.74,r*.60,r*.43,r*.24,r*.06]); d=une(cab,rabo,.8)*k; g=float(np.clip(.95-h/80.,.45,.9)); F_=np.full(len(P),1e3,F)
    if h>8.:
        for s_,py in ((-1,.62),(1,.45)):      # dois fios, um de cada lado da cabeça: fecham em V na poça e não cruzam o rabo
            a=np.array([s_*r*.93,h+(b-r*(1-py)*.5)*k]); c=np.array([s_*r*1.55-r*.1,.6]); m=(a+c)/2+np.array([s_*r*(-.02+.35*min(1.,9./h)),-h*.04]); F_=np.minimum(F_,fio(P,[(a[0],a[1],-1.5),(m[0],m[1],-1.5),(c[0],c[1],-1.5)],[g*1.5,g*.6,g*1.5]))
    poca=elipse(P,(-r*.1,.4,-1.),(r*2.0,.8,r*1.0)); f=une(F_,poca,1.6)
    if not cheio: return np.minimum(d,f)
    return Junta(len(P)).poe(f,'goma',2).poe(d,'virgula',1).sai(True)
def _cil(P,x0,y0,z0,r,h): x,y,z=P.T; return np.maximum(np.hypot(x-x0,z-z0)-r,np.abs(y-y0-h/2)-h/2)
def forma_botao(P,cheio=False,aceso=False,alto=57.):
    """O botão vermelho no pedestal. aceso: afundado e com luz."""
    x,y,z=P.T; base=np.maximum(_cil(P,0,0,0,13.,3.2),0-1e3); col=np.maximum(np.hypot(x,z)-(8.2-1.6*np.clip(y/alto,0,1)),np.abs(y-alto*.5+3)-alto*.5+3); col=col*.95; mesa=caixa(P,(0,alto-4.,0),(12.5,4.6,12.5),1.2)*.95; ar=np.maximum(np.hypot(x,z)-9.8,np.abs(y-alto-1.3)-1.2)
    h=2.6 if aceso else 5.8; dom=np.maximum(elipse(P,(0,alto+h-3.,0),(8.2,6.2,8.2)),alto-y); saia=np.maximum(np.hypot(x,z)-8.2,np.abs(y-alto-(h-3.)*.5-1.)-max((h-3.)*.5+1.,.6)); dom=np.minimum(dom,saia)
    if not cheio: return np.minimum.reduce([base,col,mesa,ar,dom])
    fr=(np.abs(y-alto+4.)<3.4)&((np.abs(z)>12.2)|(np.abs(x)>12.2)); u=np.where(np.abs(z)>np.abs(x),x,z); ze=fr&(np.mod(u+y+100,7.)<3.5); friso=(np.abs(y-14.)<.8)|(np.abs(y-17.)<.8)
    return Junta(len(P)).poe(base,'metal',1).poe(col,'metal',np.where(friso,3,2)).poe(mesa,np.where(ze,NOME['zebra'],NOME['metal']),4).poe(ar,'aro',5).poe(dom,'acesa' if aceso else 'vermelho',6).sai(True)
def forma_chinelo(P,cheio=False):
    """Um pé de chinelo, bico para +z."""
    x,y,z=P.T; w=4.3+.9*np.clip((z+4)/9,-.4,1); d=np.maximum(np.hypot(np.abs(x)*5./w,np.maximum(np.abs(z)-6.2,0))-5.,np.abs(y-1.)-1.)*.75
    t=np.minimum(fio(P,[(0,2.,7.4),(-3.4,4.2,2.2),(-4.4,2.,-2.6)],[.8,.95,.8]),fio(P,[(0,2.,7.4),(3.4,4.2,2.2),(4.4,2.,-2.6)],[.8,.95,.8]))
    if not cheio: return np.minimum(d,t)
    return Junta(len(P)).poe(d,np.where(y>1.5,NOME['sola_chinelo'],NOME['frasco']),1).poe(t,'pato',2).sai(True)
def forma_chinelos(P,cheio=False):
    a=lambda c:forma_chinelo((P-np.array([-8.,0,0],F))@ry(4),c); b=lambda c:forma_chinelo((P-np.array([8.6,0,2.],F))@ry(-34),c)
    if not cheio: return np.minimum(a(False),b(False))
    A,B=a(True),b(True); k=A[0]<B[0]; return tuple(np.where(k,u,v+(10 if i==2 else 0)) for i,(u,v) in enumerate(zip(A,B)))
def forma_bolsa(P,cheio=False):
    """Bolsa de praia listrada, com alças de corda e a toalha saindo."""
    x,y,z=P.T; w=1-.10*np.clip(1-y/26.,0,1); C=np.stack([x/w,y,z],1); d=caixa(C,(0,12.5,0),(16.,12.5,6.8),4.)*.9; d=np.maximum(d,y-24.); d=np.maximum(d,-(caixa(P,(0,24.,0),(13.6,5.,5.),2.)))
    al=np.minimum(*[fio(P,[(-8.5,21.,s*6.6),(-6.5,31.,s*5.),(0,35.,s*4.),(6.5,31.,s*5.),(8.5,21.,s*6.6)],[1.1]*5) for s in (1,-1)]); to=np.minimum(cone(P,(-7,22.,-1),(6,25.5,-1),4.,4.4),cone(P,(6,25.,-1),(13.5,20.,1.5),4.2,3.4))
    if not cheio: return np.minimum.reduce([d,al,to])
    lis=np.mod(y+1.,8.)<4.; a2=np.mod(x+y*.0,4.)<1.6
    return Junta(len(P)).poe(d,np.where(lis,NOME['tecido'],NOME['polpa']),1).poe(to,np.where(a2,NOME['pato'],NOME['polpa']),2).poe(al,'palha',3).sai(True)
def forma_oculos(P,cheio=False,lente=True):
    """Óculos escuros de uma lente só, para o olho da Cygana. Origem no meio da lente. lente=False: só a armação, para a lente translúcida saber o que há atrás dela."""
    x,y,z=P.T; u=np.abs(x); f=lambda a,b,e:(np.maximum(np.power(np.power(u/a,2.7)+np.power(np.abs(np.where(y>0,y/b,y/(b*1.12))),2.7),1/2.7)-1,-1)*min(a,b)); zz=z+.004*x*x; ar=np.maximum(f(15.8,11.,0),np.abs(zz)-1.3)*.7; le=np.maximum(f(13.5,8.7,0),np.abs(zz-.3)-1.4)*.7
    h=np.minimum(fio(P,[(-15.,4.6,-1.),(-25.,5.,-1.5),(-32.,2.6,-3.)],[1.3,1.1,.95]),fio(P,[(15.,4.6,-1.),(25.,5.,-1.5),(32.,2.6,-3.)],[1.3,1.1,.95])); so=np.maximum(np.maximum(np.abs(y-9.8+.012*x*x)-1.5,u-13.6),np.abs(zz-.2)-1.8)*.7
    if not lente: ar=np.maximum(ar,-f(13.5,8.7,0)*.7); le=np.full(len(P),1e3,F)
    if not cheio: return np.minimum.reduce([ar,le,h,so])
    v=x+y*.9; g=((v>-11)&(v<-6.6))|((v>-4.8)&(v<-3.2)); gr=np.where(y>3.5,1.,np.where(y>-3.,2.,3.)); return Junta(len(P)).poe(ar,'aro',1).poe(h,'aro',2).poe(le,'lente',3,np.where(g,4.,gr)).poe(so,'aro',1).sai(True)
FORMAS=dict(pato=(forma_pato,(46,34,7)),coco=(forma_coco,(14,26,2)),frasco=(forma_frasco,(12,17,2)),virgula=(forma_virgula,(14,20,3)),chiclete=(forma_chiclete,(20,52,4)),botao=(forma_botao,(20,68,4)),chinelos=(forma_chinelos,(28,12,3)),bolsa=(forma_bolsa,(24,40,3)),oculos=(forma_oculos,(36,18,16)))
@functools.lru_cache(maxsize=600)
def _peca(nome,e,giro,incl,tomba,k):
    f,(lx,cima,baixo)=FORMAS[nome]; k=dict(k); tam=k.pop('tam',1.); contra=k.pop('contra',None); luz=k.pop('luz',(1,1,1)); g=(lambda P,c=False:f(P,c,**k)) if tam==1 else (lambda P,c=False:(lambda r:(r[0]*tam,*r[1:]) if c else r*tam)(f(P/tam,c,**k)))
    R=rx(incl)@rz(-tomba)@ry(giro); al=(lx**2+max(cima,baixo)**2)**.5*tam; s=int(np.ceil(al*e))+3; T=Tela(2*s,2*s,float(s),float(s),e); T.peca(g,(0,0,0),al,R,grupo=1); i,m=T.pinta(luz=luz,contra=contra)
    if nome=='pato' and e>=2:      # de perto, a emenda entre a asa, o pescoço e o anel deixava furos de um ponto
        for d in (1,0): f0,f1=np.roll(m,1,d),np.roll(m,-1,d); b=~m&f0&f1; i[b]=np.roll(i,1,d)[b]; m=m|b
    l,c=np.nonzero(m)
    y0,y1,x0,x1=l.min(),l.max()+1,c.min(),c.max()+1; i,m,z=i[y0:y1,x0:x1],m[y0:y1,x0:x1],T.z[y0:y1,x0:x1]; [a.setflags(write=False) for a in (i,m,z)]; return i,m,(s-x0,s-y0),z
def peca(nome,escala=1.,giro=0.,incl=10.,tomba=0.,**k):
    """(img, m, ancora, z) de uma peça de volume. giro = volta em torno da vertical; incl = quanto se vê por cima; tomba = deita para a direita. ancora = a origem dela na imagem.
    tam = tamanho; luz=(r, g, b) escurece ou tinge; contra='#RRGGBB' = fio de luz por trás. O resto é da forma (aceso=, canudo=, h=...). Só leitura: vem de cache."""
    return _peca(nome,round(float(escala)*40)/40,round(float(giro),1),round(float(incl),1),round(float(tomba),1),tuple(sorted((a,round(b,3) if isinstance(b,float) else b) for a,b in k.items())))

# como entram em cena ---------------------------------------------------------------------------------------------------------
def movel(sala,nome,x,z,y=0.,giro=0.,incl=8.,tomba=0.,sombra=True,rotulo=None,**k):
    """Peça de volume num @ambiente ou num móvel. É redesenhada na distância da câmera, sem esticar pixel. rotulo = nome para o plano mover com estado={rotulo: dict(...)}."""
    S=sala
    def refaz(e): i,m,a,_=peca(nome,e,giro,incl,tomba,**k); return i,m,a
    e0=S.f/(S._pil[-1][1]+S._pil[-1][0]@np.array([x,y,z],float))[2]/63.; e0=float(np.clip(e0,.3,4.)); i,m,a=refaz(e0); R=lambda:S.recorte(i,m,x,y,z,a,sombra=sombra,refaz=lambda q:refaz(q*e0))
    if rotulo:
        with S.nome(rotulo): return R()
    return R()
def _fixo(i,m,a,L):
    """O desenho num quadro de tamanho fixo, com a origem sempre no mesmo pixel: a âncora do Solto não pode mudar de um desenho para o outro."""
    I=np.zeros((2*L,2*L,3),F); M=np.zeros((2*L,2*L),bool); y,x=int(round(L-a[1])),int(round(L-a[0])); h,w=m.shape; I[y:y+h,x:x+w]=i; M[y:y+h,x:x+w]=m; return I,M
def solto(nome,pos,sombra=True,visivel=True,apoiado=False,rotulo=None,**k):
    """Solto(...) de uma peça. Qualquer parâmetro pode ser uma função de t: solto('coco',pos=..., tomba=lambda t: 360*t)."""
    f,al=FORMAS[nome][0],FORMAS[nome][1]; L=int(np.ceil((al[0]**2+max(al[1:])**2)**.5*k.get('tam',1. ) if not callable(k.get('tam')) else 90))+4
    def faz(t):
        q={a:(b(t) if callable(b) else b) for a,b in k.items()}
        if 'tomba' in q: q['tomba']=round(q['tomba']/15.)*15.
        i,m,a,_=peca(nome,1.,**q); return _fixo(i,m,a,L)
    return Solto(faz,pos=pos,ancora=(L,L),sombra=sombra,visivel=visivel,apoiado=apoiado,nome=rotulo or nome)
def solto_de_perto(nome,pos,e=4.,escala=None,sombra=False,visivel=True,rotulo=None,**k):
    """Como solto(), desenhado já na escala e (pixel fino) para a peça que passa perto da câmera. O plano tem de estar a 4/e m da câmera, ou diga escala."""
    f,al=FORMAS[nome][0],FORMAS[nome][1]; L=int(np.ceil((al[0]**2+max(al[1:])**2)**.5*e*(k.get('tam',1.) if not callable(k.get('tam')) else 1.6)))+4
    def faz(t):
        q={a:(b(t) if callable(b) else b) for a,b in k.items()}; i,m,a,_=peca(nome,e,**q); return _fixo(i,m,a,L)
    return Solto(faz,pos=pos,escala=escala or 1./e,ancora=(L,L),sombra=sombra,visivel=visivel,nome=rotulo or nome)
def _poe(I,M,i,m,x,y):
    x,y=int(round(x)),int(round(y)); h,w=m.shape; H,W=M.shape; a,b,c,d=max(y,0),min(y+h,H),max(x,0),min(x+w,W)
    if a<b and c<d: k=m[a-y:b-y,c-x:d-x]; I[a:b,c:d][k]=i[a-y:b-y,c-x:d-x][k]; M[a:b,c:d]|=k
# uma função por peça, para achar e pedir pelo nome. **k: y, giro, incl, tomba, tam, luz, contra, sombra, rotulo e o que é da forma
def boia_pato(S,x,z,**k): return movel(S,'pato',x,z,**k)
def coco(S,x,z,**k): return movel(S,'coco',x,z,**k)
def colirio(S,x,z,**k): return movel(S,'frasco',x,z,**k)
def virgula(S,x,z,**k): return movel(S,'virgula',x,z,**k)
def chiclete(S,x,z,**k): return movel(S,'chiclete',x,z,**k)
def botao_pedestal(S,x,z,**k): return movel(S,'botao',x,z,**k)
def chinelos(S,x,z,**k): return movel(S,'chinelos',x,z,**k)
def bolsa_praia(S,x,z,**k): return movel(S,'bolsa',x,z,**k)
def oculos_uma_lente(S,x,z,**k): return movel(S,'oculos',x,z,**k)
