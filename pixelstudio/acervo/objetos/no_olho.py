"""O que a Cygana veste, segura e reflete. Importar já registra: from acervo.objetos import no_olho.
    Ator('cygana', acessorio=['pato','oculos'])                          boia de patinho (pato_dir = cabeça para a direita) e óculos de uma lente; vale ao mesmo tempo
    Ator('cygana', acessorio=dict(nome='oculos', dy=[(0,0.),(.6,14.)]))  o deslocamento anda no tempo
    Ator('cygana', maos=[dict(obj='frasco'), ...])                       frasco (colírio de bico para baixo) ou virgula na mão
    Ator('cygana', acessorio='virgula', maos=no_olho.MAOS_VIRGULA)       as duas mãos seguram a vírgula; virgula_media e virgula_pequena, para ela se afastar; bilhete e MAOS_BILHETE, igual
    Ator('cygana', reflexo=('botao_dedo', .8))                           o que aparece dentro do anel: botao_dedo (0 = dedo longe, 1 = apertado) ou patinho (1 = enche)"""
import numpy as np
import fonte,gente
from gente_volume import F,NOME,Junta,material,caixa,hexs,ry
from acervo.objetos.volume import _poe,forma_frasco,forma_oculos,forma_pato,forma_virgula,peca
from acervo.personagens import cygana
FICHAS=[
 {'id':'desenho_olho_boia','nome':'boia no olho','resumo':"boia de patinho vestida na Cygana: acessorio='pato' ou 'pato_dir'",'canal':'cygana','codigo':'olho_boia'},
 {'id':'desenho_olho_oculos','nome':'óculos no olho','resumo':"óculos de lente translúcida: acessorio='oculos'",'canal':'cygana','codigo':'olho_oculos'},
 {'id':'desenho_olho_virgula','nome':'vírgula nas mãos do olho','resumo':"as duas mãos com a vírgula: acessorio='virgula' e MAOS_VIRGULA",'canal':'cygana','codigo':'olho_virgula'},
 {'id':'desenho_olho_bilhete','nome':'bilhete nas mãos do olho','resumo':"as duas mãos com um bilhete de texto livre: bilhete_na_mao()",'canal':'cygana','codigo':'olho_bilhete'},
 {'id':'desenho_olho_colirio','nome':'colírio na mão do olho','resumo':"colírio aberto na mão: maos=[dict(obj='frasco')]",'canal':'cygana','codigo':'olho_colirio'},
 {'id':'desenho_reflexo_botao','nome':'reflexo do botão','resumo':"botão e dedo refletidos no anel: reflexo=('botao_dedo', 0 a 1)",'canal':'cygana','codigo':'olho_reflexo_botao'},
 {'id':'desenho_reflexo_pato','nome':'reflexo do patinho','resumo':"patinho refletido no anel: reflexo=('patinho', 0 a 1)",'canal':'cygana','codigo':'olho_reflexo_pato'},
]
EXEMPLOS={}
# dentro do anel ----------------------------------------------------------------------------------------------------------------------
def _no_furo(im,m,cx,cy,r,i,k,x,y):
    """Põe um desenho dentro do furo do anel, sem encostar na linha."""
    I=np.zeros_like(im); M=np.zeros_like(m); _poe(I,M,i,k,x,y); h,w=m.shape; b,a=np.mgrid[0:h,0:w]; q=M&~m&(np.hypot(a+.5-cx,b+.5-cy)<r-.8); im[q]=I[q]; m|=q
@cygana.reflexo('botao_dedo')
def _r_dedo(im,m,cx,cy,r,forca=1.):
    """O botão no pedestal e um dedo que chega perto dele. forca: 0 = dedo longe, .8 = a um fio, 1 = apertado e aceso."""
    e=max(.35,round(r/17.*40)/40); ac=forca>=.99; i,k,a,_=peca('botao',e,incl=12,aceso=ac,alto=30.); _no_furo(im,m,cx,cy,r,i,k,cx-a[0]-r*.10,cy+r*.62-a[1]+27*e)
    px=lambda *q:[np.array(v,F)*r for v in q]; x0=.02+.62*(1-min(forca,.99)); y0=-.16+.10*ac-.10*(1-forca); h,w=m.shape; J,I2=np.mgrid[0:h,0:w]; q=np.stack([(I2+.5-cx)/r,(J+.5-cy)/r],-1).reshape(-1,2); ponta=np.array([x0,y0]); T2=np.zeros((h,w),bool); C=np.zeros((h,w,3),F); pele=hexs('#7E3F36','#B06C55','#DB9F7F','#F4C9A6')
    for (p0,p1,ra,rb) in ((ponta+(.40,-.40),ponta+(.90,-.70),.23,.30),(ponta,ponta+(.44,-.46),.10,.125)):
        d=p1-p0; u=np.clip(((q-p0)@d)/(d@d),0,1); s_=np.linalg.norm(q-p0-u[:,None]*d,axis=1)-(ra+(rb-ra)*u); lado=((q-p0)@np.array([-d[1],d[0]])/np.linalg.norm(d)/(ra+(rb-ra)*u)); k2=(s_<0).reshape(h,w); n=np.digitize(-lado,(-.45,.1,.6)); n=(3-n) if d[0]>0 else n; C[k2]=pele[np.clip(n.reshape(h,w)[k2],0,3)]; T2|=k2
    q2=T2&(np.hypot(I2+.5-cx,J+.5-cy)<r-.8); y,x=np.nonzero(q2); im[q2]=C[q2]; m|=q2
@cygana.reflexo('patinho')
def _r_pato(im,m,cx,cy,r,forca=1.):
    """O patinho, e só ele. forca = tamanho dentro do furo (1 = enche)."""
    e=round(r*(.72+.28*min(forca,1.))*2/70.*40)/40; i,k,a,_=peca('pato',max(e,.2),giro=-58,incl=14); _no_furo(im,m,cx,cy,r,i,k,cx-k.shape[1]/2,cy-k.shape[0]/2)
# vestido e nas mãos: cygana.py desenha com profundidade, a parte de trás da boia fica atrás do corpo -----------------------------------
BOIA_OLHO=dict(R=25.,r=6.4)
cygana.acessorio('pato',onde=(0.,-17.5,0.),raio=46.,tomba=10.)(lambda P,c=False:forma_pato(P@ry(-62),c,**BOIA_OLHO))
cygana.acessorio('pato_dir',onde=(0.,-17.5,0.),raio=46.,tomba=10.)(lambda P,c=False:forma_pato(P@ry(62),c,**BOIA_OLHO))
cygana.acessorio('oculos',onde=(1.,-.5,7.),raio=37.,gira=1.,armacao='oculos_aro')(forma_oculos)
cygana.acessorio('oculos_aro',onde=(1.,-.5,7.),raio=37.,gira=1.)(lambda P,c=False:forma_oculos(P,c,False))
@cygana.na_mao('frasco')
def _frasco_mao(P,cheio=False):
    """Colírio aberto, de bico para o lado do mínimo: com a mão deitada e o polegar em cima, o bico aponta para baixo."""
    k=1.8; q=(P-np.array([-1.5,9.6,6.6],F))/k; Q=np.stack([q[:,1],-q[:,0]+6.2,q[:,2]],1); r=forma_frasco(Q,cheio,aberto=True); return (r[0]*k,*r[1:]) if cheio else r*k
@cygana.na_mao('virgula')
def _virgula_mao(P,cheio=False): return forma_virgula((P-np.array([1.,3.,5.5],F)),cheio,r=5.6)
cygana.acessorio('virgula',onde=(0.,-8.,20.),raio=28.)(lambda P,c=False:forma_virgula(P,c,r=6.6))
cygana.acessorio('virgula_media',onde=(0.,-3.,20.),raio=28.)(lambda P,c=False:forma_virgula(P,c,r=4.6)); cygana.acessorio('virgula_pequena',onde=(0.,1.,20.),raio=28.)(lambda P,c=False:forma_virgula(P,c,r=2.8))      # indo para longe, na hora do encaixe
material('pato_papel','#23283A #8A7D58 #C4B67C #E8DA98 #F6E9A8 #FFF8D0')
def bilhete_na_mao(nome='bilhete',linhas=('AJUSTE','RÁPIDO')):
    """Registra um bilhete com o seu texto como acessório: bilhete_na_mao('recado', ('VOLTO','LOGO')) e Ator('cygana', acessorio='recado', maos=MAOS_BILHETE). Até duas linhas curtas. Uma célula da letra = 1 px na escala 1 (e 2 na escala 2)."""
    letra=[fonte.escreve(l,'p') for l in linhas]
    @cygana.acessorio(nome,onde=(0.,-3.,15.),raio=30.)
    def f(P,cheio=False):
        d=caixa(P,(0,0,0),(22.5,13.6,.5),.2)
        if not cheio: return d
        x,y,z=P.T; m=np.full(len(P),NOME['pato_papel'],np.int16); tom=np.full(len(P),4.,F); u=1/cygana.PORTE
        for n,g in enumerate(letra):
            c=np.floor(x/u+g.shape[1]//2+.02).astype(int); l=np.floor(12.5-y/u+.0).astype(int)-n*11; k=(c>=0)&(c<g.shape[1])&(l>=0)&(l<12); k[k]=g[l[k],c[k]]; tom[k&(z>0)]=0.
        tom[(np.abs(x)>21.9)|(y<-13.)]=2.; return Junta(len(P)).poe(d,m,1,tom).sai(True)
bilhete_na_mao()
MAOS_VIRGULA=[dict(p=(-18,22,20),ang=60,gira=180,pose='segura'),dict(p=(18,22,20),ang=-60,gira=180,pose='segura')]
MAOS_BILHETE=[dict(p=(-30,30,20),ang=80,gira=180,pose='segura'),dict(p=(30,30,20),ang=-80,gira=180,pose='segura')]
# uma figura de cada um, para a biblioteca
def _olho(**k): d=gente.desenha('cygana',acao='parado',t=.4,escala=1.5,**k); return d['img'],d['m']
def olho_boia(): return _olho(acessorio='pato')
def olho_oculos(): return _olho(acessorio='oculos')
def olho_virgula(): return _olho(acessorio='virgula',maos=MAOS_VIRGULA)
def olho_bilhete(): return _olho(acessorio='bilhete',maos=MAOS_BILHETE)
def olho_colirio(): return _olho(maos=[dict(p=(-34,34,10),ang=90,obj='frasco',pose='segura'),dict()])
def olho_reflexo_botao(): return _olho(reflexo=('botao_dedo',.8))
def olho_reflexo_pato(): return _olho(reflexo=('patinho',1.))
