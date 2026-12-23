"""Lotus Squad: sala de reunião ao fim do dia."""
import sys
from motor import *
FICHAS=[
 {'id': 'lotus', 'nome': 'Lotus', 'resumo': 'sala de reunião com mesa redonda e estante', 'canal': 'lotus'},
]
rampa('ceu','#2E2744','#5A3E5C','#8E5562','#C07A66','#E2A877','#F2D09A'); rampa('predio','#17162A','#241F35','#352B42','#4C3B50','#6A4F5E','#8E6A6C')
S=Sala(cx=112); JAN=(3.85,.95,5.65,2.55)
FIO=2.78
def relevo(q,a,facetas):
    """Facetas do losango da marca, em baixo relevo; a = coordenada ao longo da parede."""
    for pts,t in facetas:
        d=np.zeros(len(a),bool)
        for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
            if y1!=y2: d^=((y1>q.y)!=(y2>q.y))&(a<(x2-x1)*(q.y-y1)/(y2-y1)+x1)
        q.pinta(d,*(('parede2',) if t>0 else ()),soma=0 if t>0 else t)
        for (x1,y1),(x2,y2) in zip(pts,pts[1:]):      # quina do relevo: 1 px claro
            k=q.risco(x1,y1,x2,y2,a,q.y)
            q.pinta(k,'parede2',soma=.13)
def fio(q,f,n=4): q.pinta(f&q._fio(q.y,q.fv,FIO,.03),cor=('vermelho',n)); q.pinta(f&q._fio(q.y,q.fv,FIO-.035,.01),soma=-.16); q.pinta(f&(q.y<.11),'preto',soma=.05); q.pinta(f&q._fio(q.y,q.fv,.12,.01),soma=.14)
def fundo(q):
    f=q.face=='frente'
    relevo(q,q.x,[([(-1.8,2.2),(-.35,4.3),(1.1,2.2),(-.35,.1)],.05),([(1.1,2.2),(2.55,4.3),(4,2.2),(2.55,.1)],.05)]); fio(q,f)
def esq(q):
    f=q.face=='dir'; relevo(q,q.z,[([(3.0,4.3),(4.6,2.75),(6.2,4.3)],.05)]); q.pinta(f,soma=-.05); fio(q,f,2); q.pinta(~f&(q.face=='frente'),cor=('papel',3)); q.pinta(~f&(q.face=='topo'),cor=('papel',2)); q.pinta(~f&(q.face=='base'),cor=('papel',1))
def piso(q):
    f=q.face=='topo'; l=.19; i=np.floor(q.x/l).astype(int); q.pinta(f,soma=np.array([-.18,-.09,-.09,-.07,-.05,.07])[(acaso_v(i,np.floor((q.z+acaso_v(i)*2)/1.5).astype(int))*6).astype(int)])
    q.pinta(f&q.grade(q.x,q.fu,l),soma=-.13); q.pinta(f&(np.mod(q.z+acaso_v(i)*2,1.5)<q.fv),soma=-.16)
def teto(q): v=q.grade(q.z,q.fv,1.3,.16,.6); q.pinta(~v,cor=('teto',1)); q.pinta(v,cor=('teto',2)); q.pinta(q.grade(q.z,q.fv,1.3,0,.6+.16),cor=('teto',0))
S.comodo(esq=-1.55,fundo=6.6,teto=4.2,vaos_esq=[JAN],tex_fundo=fundo,tex_esq=esq,tex_piso=piso,tex_teto=teto)
S.sol=dict(dir=(-1,1.12,-.50),panos=janela_esq(S,JAN,2,2),forca=.36)
S.ceu=cidade(S.cx,176,[(-99,('ceu',4)),(8,('ceu',4)),(20,('ceu',3)),(36,('ceu',2)),(54,('ceu',1)),(80,('ceu',0))],[('predio',4,30,7),('predio',2,20,6),('predio',1,9,9)])
with S.nome('tapete'):
    tapete(S,.55,4.55,3.1,3.0,'cinza',tom=.02)
def quadro(q):
    f=q.face=='frente'; q.pinta(f&q.ret(.04,.04,q.w-.04,q.h-.04),cor=('preto',2))
    for i in range(4):
        y=q.h-.24-i*.235; feito=i<2; q.pinta(f&q.ret(.12,y-.06,.26,y+.08),cor=('vermelho',3) if feito else ('metal',2))
        if feito: q.carimbo(.12,y+.08,'.....\n....p\np..p.\n.pp..\n.....',{'p':('papel',5)})
        if not feito: q.pinta(f&q.ret(.12+.03,y-.03,.26-.03,y+.05),cor=('preto',2))
        q.pinta(f&q.ret(.36,y+.02,.36+(.62,.48,.66,.40)[i],y+.02+.03),cor=('papel',3)); q.pinta(f&q.ret(.36,y-.05,.36+(.44,.60,.36,.55)[i],y-.05+.028),cor=('metal',2))
with S.nome('quadro'):
    painel(S,1.02,1.18,1.18,1.1,'preto',tex=quadro)
with S.nome('estante'):
    estante(S,-1.15,6.41,.68,2.08,itens=[
     [(.28,.26,'cinza',0,'caixa'),(.30,.22,'preto',.12,'caixa')],
     [(.085,.3,'vermelho',0,'pasta')]*2+[(.085,.3,'preto',.1,'pasta')]*2+[(.085,.3,'cinza',.05,'pasta')]*2,
     [(.05,.24,'azul',.1,'livro'),(.06,.27,'papel',-.1,'livro'),(.05,.22,'vermelho',0,'livro'),(.07,.26,'cinza',0,'livro'),(.10,.1,'vao',0,'vao'),(.2,.16,'papel',-.15,'caixa')],
     [(.085,.3,'preto',.1,'pasta')]*2+[(.085,.3,'vermelho',0,'pasta')]+[(.085,.3,'papel',-.1,'pasta')]+[(.1,.1,'vao',0,'vao'),(.085,.3,'preto',.1,'pasta')],
     [(.06,.25,'cinza',.1,'livro'),(.05,.22,'vermelho',0,'livro'),(.06,.26,'papel',-.1,'livro'),(.14,.1,'x',0,'vao'),(.22,.18,'preto',.15,'caixa')]])
with S.nome('mesa'):
    mesa(S,1.06,4.45,1.12,2.5)
with S.nome('cadeira'): cadeira(S,.50,3.60,66,mat='preto',tom=.10)
with S.nome('cadeira2'): cadeira(S,1.12,5.93,180,mat='preto',tom=.10)
with S.nome('pasta'),S.em(.715,3.62,.75,0):
    S.caixa(0,0,0,.35,.03,.30,'vermelho',tex=lambda q:(q.pinta((q.face=='topo')&q.ret(.08,.09,.27,.20),'papel',soma=.1),q.pinta((q.face!='topo')&(q.v>q.h*.4),'papel')))
with S.nome('caneca'): caneca(S,.88,.75,4.4)
with S.nome('luminaria'): luminaria(S,.80,4.3,2.50)
with S.nome('planta'): planta(S,-1.12,3.35,1.42,pote='cinza')
S.lampada(-.1,2.2,5.6,.20,2.3)
with S.nome('enfeite'):
    S.recorte(*desenho('''
...ab...
..aabb..
.aaabcb.
aaabbccc
.aabbcc.
..abcc..
...bc...
''',dict(a=('vermelho',4),b=('vermelho',3),c=('vermelho',2))),-1.2,2.06,6.35,(4,7))
S.personagem('lotus',-.15,4.0)
if __name__=='__main__': salva(sys.argv[1],S.render(sem=('pessoa',) if 'vazia' in sys.argv else ()))      # python -m acervo.lugares.sala_lotus saida.png [vazia]
