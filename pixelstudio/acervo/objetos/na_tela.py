"""Desenhos que vão por cima da cena, na tela: Sobre(suor, pos=...), Sobre(gota, pos=...), Sobre(respingo_pes, pos=...) e, já prontos como Sobre, sobre=[aviao_alto(linhas=(...))] e sobre=[chamada('Ana')].
Os que recebem t são desenhados a cada instante; Sobre e Solto aceitam a própria função."""
import numpy as np
import fonte,gente,logo,formato
from formato import W,H
from estudio import Sobre
from gente_volume import F,NOME,Tela,Junta,hexs,rx,ry,rz,cone,caixa,elipse,esfera,fio,une
from acervo.efeitos.pisca import palpebras_img
from acervo.objetos.volume import _poe
from acervo.personagens import cygana      # registra a personagem que a chamada mostra
FICHAS=[
 {'id':'desenho_gota_colirio','nome':'gota de colírio','resumo':'a gota que incha no bico, cai e espirra','canal':'livre','codigo':'_gota_parada'},
 {'id':'desenho_suor','nome':'gota de suor','resumo':'gota de suor que incha e escorre uma vez','canal':'livre','codigo':'suor'},
 {'id':'desenho_respingo_pes','nome':'respingo dos pés','resumo':'a água que os pés levantam, em leque, a cada meio segundo','canal':'livre','codigo':'respingo'},
 {'id':'desenho_brilho_botao','nome':'brilho do botão','resumo':'clarão vermelho em anéis pontilhados, para luz de aviso','canal':'livre','codigo':'brilho_botao'},
 {'id':'desenho_palpebras','nome':'pálpebras','resumo':'as pálpebras em volta da imagem: é o olho quem vê','canal':'livre','codigo':'palpebras_img'},
 {'id':'desenho_aviao','nome':'avião de propaganda','resumo':'teco-teco virado para a esquerda, com hélice que gira','canal':'livre','codigo':'aviao_img'},
 {'id':'desenho_faixa_aviao','nome':'faixa de avião','resumo':'faixa puxada por avião, com logotipo e texto livres','canal':'livre','codigo':'faixa_img'},
 {'id':'desenho_chamada','nome':'chamada de vídeo','resumo':'moldura de celular em chamada: hora, quadrinho e botões','canal':'livre','codigo':'_chamada_parada'},
]
EXEMPLOS={
 'desenho_suor':{'chama':[0.5]},
 'desenho_respingo_pes':{'chama':[0.2]},
 'desenho_brilho_botao':{'chama':[0.0]},
 'desenho_palpebras':{'chama':[0.5]},
}
def gota(t,cai=26.,dur=.4):
    """A gota do colírio: incha no bico, cai `cai` pixels e some. (img, m); o bico fica no meio de cima."""
    I=np.zeros((int(cai)+10,9,3),F); M=np.zeros(I.shape[:2],bool); C=hexs('#5E93AC','#A9D6E2','#F2FFFF')
    if t<0 or t>dur+.25: return I,M
    y=1.+min(t/.12,1.)*2 if t<.12 else 3+(cai-4)*min((t-.12)/(dur-.12),1)**2
    if t<=dur: L=['..o..','.oo..','.oxo.','ooxoo','oxooo','.ooo.'] if t>=.10 else ['.o...','.ox..','.oo..']
    else: L=['.....','.....','.....','o...o','..o..','oo.oo']
    for j,l in enumerate(L):
        for i,c in enumerate(l):
            if c!='.' and int(y)+j<len(M): I[int(y)+j,i+2]=C[2 if c=='x' else 1 if i<3 else 0]; M[int(y)+j,i+2]=True
    return I,M
def suor(t):
    """A gota de suor: incha perto da ponta do arco e escorre na parede, uma vez só."""
    I=np.zeros((60,12,3),np.float32); M=np.zeros((60,12),bool); C=dict(zip('oxb',hexs('#5E93AC','#A9D6E2','#F2FFFF'))); L=['....x....','....x....','...xxx...','...xxx...','..xbxxx..','..bxxxo..','.xbxxxxo.','.xbxxxoo.','.xxxxooo.','..xoooo..','...ooo...']; u=max(0.,t-.6); y=int(min(46.,8*u+5.5*u*u)); n=min(len(L),int(t*14))
    for j,l in enumerate(L[len(L)-n:] if n<len(L) else L):
        for i,c in enumerate(l):
            if c in C: I[y+j,i+1]=C[c]; M[y+j,i+1]=True
    return I,M
def respingo(t):
    """A água que os pés levantam: gotas grandes em leque, uma vez a cada meio segundo, com contorno para saltar do mar claro."""
    I=np.zeros((40,64,3),np.float32); M=np.zeros((40,64),bool); u=(t%.5)/.5; C=hexs('#FFFFFF','#2F6E80')
    for j,(a,b) in enumerate(((-28,20),(-20,29),(-10,22),(10,25),(20,31),(28,19))):
        x,y=int(32+a*(.45+.55*u)),int(35-4*b*max(u,.12)*(1-u)); k=3 if j%2 else 2
        if 0<=y<37: I[max(0,y-1):y+k+1,x-1:x+k+1]=C[1]; M[max(0,y-1):y+k+1,x-1:x+k+1]=True; I[y:y+k,x:x+k]=C[0]
    for d in (0,1): a=int(16+14*u)-3*d; I[38+d,32-a:32+a]=C[d]; M[38+d,32-a:32+a]=True
    return I,M
def brilho_botao(t=0.,r=30,forca=1.):
    """O clarão do botão aceso, em anéis pontilhados (sem transparência): (img, m), centro no meio do quadro. Para Sobre ou Solto, atrás ou por cima do botão."""
    p=1+.06*np.sin(2*np.pi*t/.5); j,i=np.mgrid[0:2*r,0:2*r]; d=np.hypot(i-r+.5,(j-r+.5)*1.05)/(r*p); X=(i+j)%2==0; Y=X&(i%2==0); m=((d>=.30)&(d<.42)&X)|((d>=.42)&(d<.70)&Y)|((d>=.70)&(d<.96)&(i%4==0)&(j%4==0)); I=np.zeros((2*r,2*r,3),F); I[d<2]=hexs('#C8242C')[0]; I[d<.42]=hexs('#FF5A4C')[0]; return I,m&(forca>.2)
def aviao_img(t=0.):
    """O teco-teco, virado para a esquerda: (img, m). O gancho do cabo fica no último pixel à direita, na linha 17."""
    I=np.zeros((30,54,3),F); M=np.zeros((30,54),bool); T=Tela(54,30,27.,16.,1.)
    def corpo(P,c=False):
        x,y,z=P.T; d=une(cone(P,(-14,0,0),(4,.6,0),4.8,4.4),cone(P,(4,.6,0),(22,3.,0),4.2,1.4),2.); nariz=elipse(P,(-17.4,-.2,0),(3.2,3.8,3.8)); d=une(d,nariz,1.5); cab=elipse(P,(-3.,5.,0),(5.6,3.8,3.2)); leme=np.maximum(caixa(P,(20.5,8.,0),(3.6,5.6,.7),.6,rz(-14)),-1e3); est=caixa(P,(21.,4.,0),(3.,.7,8.),.4); asa=caixa(P,(-5.,9.6,0),(5.4,1.,22.),.8,rz(2)); m1=fio(P,[(-6,4,5),(-5,9,9)],[.6,.6]); ro=np.minimum(esfera(P,(-9.,-8.4,4.),2.6),esfera(P,(-9.,-8.4,-4.),2.6)); pe=np.minimum(fio(P,[(-7,-3,2),(-9,-8,4)],[.7,.7]),fio(P,[(-7,-3,-2),(-9,-8,-4)],[.7,.7]))
        if not c: return np.minimum.reduce([d,cab,leme,est,asa,m1,ro,pe])
        fx=np.abs(y-(.2+.06*x))<1.; return Junta(len(P)).poe(d,np.where(fx,NOME['palhinha'],NOME['frasco']),1).poe(cab,'lente',2).poe(leme,np.where(y>9.5,NOME['palhinha'],NOME['frasco']),3).poe(est,'frasco',4).poe(asa,np.where(np.abs(x+5.)<1.6,NOME['palhinha'],NOME['frasco']),5).poe(m1,'metal',6).poe(pe,'metal',6).poe(ro,'aro',7).sai(True)
    T.peca(corpo,(0,0,0),32.,rx(-14)@ry(-6)); i,m=T.pinta(); _poe(I,M,i,m,0,0); k=int(t*12+1e-6)%2; c=6; y=16
    for d in range(-8,9):
        if (d+k)%2==0 or abs(d)<2: I[y+d,c-1+(abs(d)<2)]=hexs('#E8EDF2' if k else '#A9B4C4')[0]; M[y+d,c-1+(abs(d)<2)]=True
    return I,M
def faixa_img(t=0.,grande=True,vento=0.,alto=119,marca='cygana',linhas=('CHEGA DE','ADIVINHAÇÕES'),cor='#BE1622'):
    """A faixa: o logotipo oficial da marca, inteiro (motor/logo.py; marca=None: só letra), na `cor`, e uma ou duas linhas de texto. (img, m). grande=True: letra de 14 px, 170 x 119;
    False: logotipo à esquerda e letra de 7 px à direita, 160 x 62. Logotipo e letras não ondulam nunca: o vento só passa como luz no pano e mexe a barra de trás."""
    q=logo.completo(marca,70-(119-alto) if grande else 60) if marca else np.zeros((0,0),bool); L=linhas; W,H=(170,alto) if grande else (160,62)
    I=np.zeros((H+4,W+4,3),F); M=np.zeros(I.shape[:2],bool); P=hexs('#C9BEA6','#EFE8D4','#F7F2E3','#FFFDF6'); j,i=np.mgrid[0:H,0:W]; f=np.sin(i/17.-t*5.+j/40.); n=np.where(f>.86,3,np.where(f<-.90,1,2)); n[j>=H-2]=0; n[j<1]=3; pano=np.ones((H,W),bool); s_=np.round(1.5+1.5*np.sin(np.arange(H)/5.-t*9)*min(vento,1.)).astype(int)
    for l in range(H): pano[l,W-s_[l]:]=False
    I[2:2+H,:W]=P[n]; M[2:2+H,:W]=pano; r,k=hexs(cor,'#23283A'); x0,y0=((W-q.shape[1])//2,(7 if alto>112 else 5) if marca else 1+(H-24*len(L))//2) if grande else (8,2+(H-q.shape[0])//2); _poe(I,M,np.broadcast_to(r,(*q.shape,3)),q,x0,y0)
    for a,l in enumerate(L):
        g=fonte.escreve(l,'g' if grande else 'p',True); x,y=((W-g.shape[1])//2,y0+q.shape[0]-1+a*24) if grande else (x0+q.shape[1]+(W-x0-q.shape[1]-g.shape[1])//2-1,2+H//2-13+a*13); _poe(I,M,np.broadcast_to(k,(*g.shape,3)),g,x,y)
    return I,M
def aviao_alto(y=112,ini=-.2,dur=2.2,y_aviao=36,alto=106,**faixa):
    """Sobre(...): o avião por cima, a faixa pendurada atrás e abaixo dele por dois cabos. Os dois entram pela direita, freiam juntos e ficam INTEIROS na tela
    a partir de ini+dur: a câmera acompanha o avião. y = linha do meio da faixa. **faixa: marca, linhas e cor de faixa_img. Na horizontal param no meio da tela."""
    fw=faixa_img(0,alto=alto,**faixa)[1].shape; x0,x1=formato.escolhe((200,4),(W+20,(W-fw[1])//2))      # de fora, pela direita, até onde a faixa para
    def faz(t):
        I=np.zeros((H,W,3),F); M=np.zeros((H,W),bool); u=np.clip((t-ini)/dur,0,1); s_=1-(1-u)**2.2; x=int(round(x0+(x1-x0)*s_)); bal=int(round(1.4*np.sin(t*3))); ya=y_aviao-16+bal; ve=float(np.clip(1.4*(1-u),0,1)); fi,fm=faixa_img(t,alto=alto,vento=ve,**faixa); yy=y-fw[0]//2; gx,gy=x+4+53,ya+17
        for fx_ in (x+72,x+150):
            for k in range(gx,fx_+1):
                z=int(round(gy+(yy+2-gy)*((k-gx)/(fx_-gx))**1.25))
                if 0<=k<W: I[z:z+1,k]=hexs('#3A4358')[0]; M[z:z+1,k]=True
        ai,am=aviao_img(t); _poe(I,M,ai,am,x+4,ya); _poe(I,M,fi,fm,x,yy); return I,M
    return Sobre(faz,pos=(W//2,H//2))
def aviao(y=70,ini=-.2,dur=2.6,grande=True,cabo=14,**faixa):
    """Sobre(...) do avião puxando a faixa, da direita para a esquerda, em cima da cena. y = linha do meio da faixa. Ela entra, freia e fica inteira no meio da tela a partir de ini+dur;
    o avião segue e some. Na horizontal os dois cabem: o avião continua na tela, puxando, e o conjunto para no meio. **faixa: marca, linhas e cor de faixa_img."""
    fw=faixa_img(0,grande=grande,**faixa)[1].shape; some=formato.escolhe(70,0); x0,x1=formato.escolhe((240,8),(W+60+54+cabo,(W-54-cabo-fw[1])//2+54+cabo))      # a faixa entra em x0 e para em x1
    def faz(t):
        I=np.zeros((H,W,3),F); M=np.zeros((H,W),bool); u=np.clip((t-ini)/dur,0,1); s_=1-(1-u)**2.2; x=x0+(x1-x0)*s_; x=int(round(x)); sai=max(0.,t-ini-dur*.55); xa=x-54-cabo-int(round(some*sai**1.6)); ve=float(np.clip(1.4*(1-u),0,1)); fi,fm=faixa_img(t,grande=grande,vento=ve,**faixa); yy=y-fw[0]//2
        for k in range(max(0,min(W,xa+52)),max(0,min(W,x+1))): z=int(round(yy+fw[0]/2-1+(np.interp(k,[xa+52,x],[-2,0])))); (I.__setitem__((z,k),hexs('#3A4358')[0]),M.__setitem__((z,k),True)) if 0<=z<H else None
        if x<W+2:
            for a in range(fw[0]-4): 
                d=abs(a+2-fw[0]//2); k=x-1-int((1-d/(fw[0]/2))*5) if a%1==0 else x
                if 0<=k<W: I[yy+2+a,k]=hexs('#3A4358')[0]; M[yy+2+a,k]=d>1 or True
        ai,am=aviao_img(t); _poe(I,M,ai,am,xa,y-18+int(round(1.4*np.sin(t*3)))); _poe(I,M,fi,fm,x,yy); return I,M
    return Sobre(faz,pos=(W//2,H//2))
def chamada(nome='',mini=None,ini_relogio=17,y_botoes=None,quem='cygana'):
    """Sobre(...) com o celular em volta da tela: chamada de vídeo. mini = f(t) -> (img, m) no quadrinho de quem assiste (52 x 62, canto de cima à direita); sem ele, `quem`, parado: a Cygana inteira ou o rosto de uma pessoa.
    Na horizontal o celular está deitado: o recorte da câmera fica no lado esquerdo. y_botoes = linha dos botões (sem dizer, rente à borda de baixo)."""
    y_botoes=H-formato.escolhe(28,24) if y_botoes is None else y_botoes      # deitado, o botão fica abaixo da área da legenda
    def olho(t):
        if quem!='cygana': import rosto; d=rosto.busto(quem); i,m,a=d['img'],d['m'],d['ancora']; I=np.zeros((62,52,3),F)+hexs('#1C2030')[0]; o=np.ones((62,52),bool); i,m=i[::2,::2],m[::2,::2]; _poe(I,o,i,m,26-a[0]/2,34-a[1]/2); return I,o
        d=gente.desenha('cygana',acao='parado',t=round(t*12)/12,escala=.65,expressao='neutro',maos=False,pes=False); I=np.zeros((62,52,3),F)+hexs('#1C2030')[0]; m=d['m']; o=np.ones((62,52),bool); _poe(I,o,d['img'],m,26-m.shape[1]/2,31-m.shape[0]/2); return I,o
    mini=mini or olho
    # o aparelho: a margem, o recorte da câmera, a hora e o quadrinho. Deitado, o que ficava em cima vai para a esquerda
    mx,my=formato.escolhe((6,8),(8,6)); xt=formato.escolhe(14,26); yn,yh=formato.escolhe((17,28),(16,27)); mx0,my0=formato.escolhe((114,20),(W-66,18))
    def faz(t):
        I=np.zeros((H,W,3),F); M=np.zeros((H,W),bool); j,i=np.mgrid[0:H,0:W]
        def rr(x0,y0,x1,y1,r): qx=np.maximum(np.maximum(x0+r-i,i-(x1-1-r)),0); qy=np.maximum(np.maximum(y0+r-j,j-(y1-1-r)),0); return (i>=x0)&(i<x1)&(j>=y0)&(j<y1)&(np.hypot(qx,qy)<=r+.3)
        fora=rr(0,0,W,H,14); tela=rr(mx,my,W-mx,H-my,9); q=~tela; I[q]=hexs('#14161F')[0]; M|=q; b=rr(1,1,W-1,H-1,14)&~rr(2,2,W-2,H-2,13); I[b]=hexs('#4A5066')[0]; b=rr(mx-1,my-1,W-mx+1,H-my+1,10)&~tela; I[b]=hexs('#05060A')[0]; I[~fora]=hexs('#07080C')[0]
        if formato.HORIZONTAL: k=rr(8,H//2-20,17,H//2+20,4); I[k]=hexs('#05060A')[0]; M|=k; I[H//2-6:H//2+3,12]=hexs('#2A2F3D')[0]; I[H//2+7:H//2+9,11:13]=hexs('#33506A')[0]
        else: k=rr(70,8,110,17,4); I[k]=hexs('#05060A')[0]; M|=k; I[12,84:93]=hexs('#2A2F3D')[0]; I[11:13,97:99]=hexs('#33506A')[0]
        s0=ini_relogio+int(t); g=fonte.escreve(f'{s0//60:02d}:{s0%60:02d}','p'); 
        def txt(g,x,y): c=fonte.contorna(g); _poe(I,M,np.broadcast_to(hexs('#14161F')[0],(*c.shape,3)),c,x-1,y-1); _poe(I,M,np.broadcast_to(hexs('#F3ECD6')[0],(*g.shape,3)),g,x,y)
        txt(g,xt,yh); [txt(fonte.escreve(nome,'p',True),xt,yn)] if nome else None
        a,o=mini(t); c=rr(mx0,my0,mx0+54,my0+64,5); d=rr(mx0+1,my0+1,mx0+53,my0+63,4); I[c]=hexs('#F3ECD6')[0]; M|=c; k=np.zeros_like(I); k[my0+1:my0+63,mx0+1:mx0+53]=a[:62,:52]; I[d]=k[d]
        for n,cx in enumerate((W//2-36,W//2,W//2+36)):
            cy=y_botoes; e=np.hypot(i-cx+.5,j-cy+.5)<=12.2; I[e]=hexs('#F3ECD6' if n==1 else '#343849')[0]; M|=e; I[e&(np.hypot(i-cx+.5,j-cy+.5)>11.2)]=hexs('#CFC3A6' if n==1 else '#4B5065')[0]
            for l,r in enumerate(ICONES[n]):
                for m_,ch in enumerate(r):
                    if ch=='x': I[cy-len(ICONES[n])//2+l,cx-len(r)//2+m_]=hexs('#14161F' if n==1 else '#F3ECD6')[0]
        return I,M
    return Sobre(faz,pos=(W//2,H//2))
ICONES=(('...xxx...','...xxx...','...xxx...','...xxx...','.x.xxx.x.','.x.xxx.x.','..x...x..','...xxx...','....x....','...xxx...'),('...xxxxxxx...','.xxxxxxxxxxx.','xxxxxxxxxxxxx','xxxx.....xxxx','xxxx.....xxxx','.xx.......xx.'),('xxxxxxxx....','xxxxxxxx..xx','xxxxxxxx.xxx','xxxxxxxxxxxx','xxxxxxxxxxxx','xxxxxxxx.xxx','xxxxxxxx..xx','xxxxxxxx....'))
ICONES=(('...xxx...','...xxx...','...xxx...','...xxx...','.x.xxx.x.','.x.xxx.x.','..x...x..','...xxx...','....x....','...xxx...'),('...xxxxxxx...','.xxxxxxxxxxx.','xxxxxxxxxxxxx','xxxx.....xxxx','xxxx.....xxxx','.xx.......xx.'),('xxxxxxxx....','xxxxxxxx..xx','xxxxxxxx.xxx','xxxxxxxxxxxx','xxxxxxxxxxxx','xxxxxxxx.xxx','xxxxxxxx..xx','xxxxxxxx....'))
def _gota_parada(): return gota(.2)
def _chamada_parada(): return chamada('ANA').fazer
