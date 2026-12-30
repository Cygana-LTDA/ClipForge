"""Desenhos planos de «Não aconteceu nada»: o boleto no anzol, a onda de envelopes, o café no notebook, a lista de gastos e o parafuso.
    from acervo.objetos import desenhos_da_fabrica as M
    Sobre(M.boleto(),(110,60))      cada função devolve (imagem, máscara)"""
import numpy as np
import fonte,rosto_mao
from gente_tela import RAMPA,hexs
from rosto_traco import preenche,curva
from acervo.personagens import dona_fabrica
FICHAS=[
 {'id': 'desenho_boleto_no_anzol', 'resumo': 'boleto falso preso num anzol, com a linha de pesca', 'canal': 'livre', 'codigo': 'boleto', 'exemplo': {'chama': []}},
 {'id': 'desenho_linha_de_pesca', 'resumo': 'linha de pesca cortada', 'canal': 'livre', 'codigo': 'linha_de_pesca', 'exemplo': {'chama': []}},
 {'id': 'desenho_monte_de_envelopes', 'resumo': 'onda de envelopes de mensagem, alta à esquerda; plano=True enche a sala', 'canal': 'livre', 'codigo': 'monte_de_envelopes', 'exemplo': {'chama': []}},
 {'id': 'desenho_um_envelope', 'resumo': 'um envelope de mensagem, girado', 'canal': 'livre', 'codigo': 'um_envelope', 'exemplo': {'chama': [12]}},
 {'id': 'desenho_mao_com_envelope', 'resumo': 'mão do IRISAC para fora do monte, com o último envelope', 'canal': 'livre', 'codigo': 'mao_com_envelope', 'exemplo': {'chama': []}},
 {'id': 'desenho_placa_loja_aberta', 'resumo': 'placa de «LOJA ABERTA» num cabo', 'canal': 'livre', 'codigo': 'placa_loja', 'exemplo': {'chama': []}},
 {'id': 'desenho_notebook_molhado', 'resumo': 'notebook de frente para a câmera; molhado=True traz o café no teclado', 'canal': 'livre', 'codigo': 'notebook', 'exemplo': {'chama': [[0, 0], True]}},
 {'id': 'desenho_xicara_tombada', 'resumo': 'xícara tombada, com o café que sai', 'canal': 'livre', 'codigo': 'xicara', 'exemplo': {'chama': []}},
 {'id': 'desenho_xicara_em_pe', 'resumo': 'xícara de café em pé', 'canal': 'livre', 'codigo': 'xicara_em_pe', 'exemplo': {'chama': []}},
 {'id': 'desenho_braco_da_dona', 'resumo': 'braço da dona da fábrica que gesticula e esbarra', 'canal': 'livre', 'codigo': 'braco_da_dona', 'exemplo': {'chama': []}},
 {'id': 'desenho_mao_que_devolve', 'resumo': 'mão do Shiva que devolve a xícara', 'canal': 'livre', 'codigo': 'mao_que_devolve', 'exemplo': {'chama': []}},
 {'id': 'desenho_tampo_de_mesa', 'resumo': 'tampo de madeira visto pela câmera do celular', 'canal': 'livre', 'codigo': 'tampo', 'exemplo': {'chama': []}},
 {'id': 'desenho_dedos_na_borda', 'resumo': 'pontas dos dedos das duas mãos por cima de uma borda', 'canal': 'livre', 'codigo': 'dedos', 'exemplo': {'chama': []}},
 {'id': 'desenho_lista_de_gastos', 'resumo': 'página de caderno com a lista de gastos do ano', 'canal': 'livre', 'codigo': 'lista_de_gastos', 'exemplo': {'chama': []}},
 {'id': 'desenho_mao_da_caneta', 'resumo': 'mão da dona da fábrica com a caneta vermelha, em close', 'canal': 'livre', 'codigo': 'mao_da_caneta', 'exemplo': {'chama': []}},
 {'id': 'desenho_parafuso', 'resumo': 'parafuso que gira', 'canal': 'livre', 'codigo': 'parafuso', 'exemplo': {'chama': [45]}},
]
_S=np.random.default_rng(11).random((3,600,8))
def sorte(s,i,k): return float(_S[s%3,i%600,k])      # sorteio fixo: o desenho é sempre o mesmo
class Folha:
    """Uma folha de pixels: poli, linha, ret, texto e bola, em coordenadas de pixel."""
    def __init__(s,w,h): s.w,s.h=w,h; s.img=np.zeros((h,w,3),np.float32); s.m=np.zeros((h,w),bool)
    def _c(s,c): return hexs(c)[0] if isinstance(c,str) else np.array(c,np.float32)
    def poli(s,p,cor,suave=False,dentro=None):
        p=np.array(p,float); m=preenche(curva(p) if suave else p,s.w,s.h); m=m if dentro is None else m&dentro; s.img[m]=s._c(cor); s.m|=m; return m
    def ret(s,x0,y0,x1,y1,cor): return s.poli([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],cor)
    def linha(s,p,cor,l=1.,dentro=None):
        p=np.array(p,float); yy,xx=np.mgrid[0:s.h,0:s.w]+.5; m=np.zeros((s.h,s.w),bool)
        for a,b in zip(p,p[1:]): d=b-a; u=np.clip(((xx-a[0])*d[0]+(yy-a[1])*d[1])/max(d@d,1e-6),0,1); m|=np.hypot(xx-a[0]-u*d[0],yy-a[1]-u*d[1])<=max(l/2,.55)
        m=m if dentro is None else m&dentro; s.img[m]=s._c(cor); s.m|=m; return m
    def bola(s,x,y,r,cor,ry=None): a=np.linspace(0,2*np.pi,20,False); return s.poli(np.stack([x+r*np.cos(a),y+(ry or r)*np.sin(a)],1),cor)
    def texto(s,t,x,y,cor,tam='p'):
        """(x, y) = centro."""
        m=fonte.escreve(t,tam); h,w=m.shape; a,b=int(round(y-h/2)),int(round(x-w/2)); q=np.zeros_like(s.m); q[a:a+h,b:b+w]=m; s.img[q]=s._c(cor); s.m|=q
    def contorno(s,cor='#1A1420'):
        v=np.zeros_like(s.m)
        v[1:]|=s.m[:-1]; v[:-1]|=s.m[1:]; v[:,1:]|=s.m[:,:-1]; v[:,:-1]|=s.m[:,1:]
        v&=~s.m; s.img[v]=s._c(cor); s.m|=v; return s
    def pronto(s): return s.img,s.m
def boleto(linha=170,larg=58):
    """O boleto falso no anzol, com a linha de pesca que sobe."""
    F=Folha(larg,linha+66); c=larg/2; F.linha([(c+7,0),(c+7,linha-20)],'#F2F6F4',1.2)
    y=linha; F.bola(c+7,y-20,2.6,'#C8D2D6'); F.linha([(c+7,y-18),(c+7,y+6),(c+4,y+12),(c-3,y+13),(c-8,y+8),(c-8,y+1)],'#4C5A66',5.); F.linha([(c+6,y-18),(c+6,y+6),(c+3,y+11),(c-3,y+12),(c-7,y+7),(c-7,y+1)],'#9FB0BA',2.6); F.poli([(c-13,y+4),(c-8,y-5),(c-4,y+4)],'#4C5A66')
    F.poli([(3,y+14),(larg-6,y+10),(larg-3,y+58),(6,y+63)],'#F6F0E0'); F.poli([(3,y+14),(larg-6,y+10),(larg-5,y+25),(4,y+29)],'#E0C268'); F.texto('BOLETO',c-1,y+20,'#2A1A12')
    for i,k in enumerate((2,1,3,1,1,2,3,1,2,1,2)): x=10+i*3.4; F.poli([(x,y+36-.08*x),(x+k*.8,y+36-.08*x),(x+k*.8+.4,y+48-.08*x),(x+.4,y+48-.08*x)],'#2A2632')
    F.linha([(10,y+55),(32,y+53)],'#A79C94',1.2); F.texto('?!',46,y+51,'#BE1622'); F.linha([(c+7,y-18),(c+7,y+12)],'#9FB0BA',2.); return F.contorno().pronto()
def linha_de_pesca(h=120): F=Folha(7,h); F.linha([(3,0),(3,h-1)],'#F2F6F4',1.2); return F.contorno().pronto()
def envelope(F,x,y,a=0.,k=1.,cor=0,selo=False):
    """Um envelope de mensagem, girado a graus."""
    C=(('#F6F0E0','#D8CCBC','#A3968E'),('#F0D4CC','#D8A8A0','#A06A68'),('#D2E0EC','#9CB6D0','#5E7CA0'),('#D8ECDE','#9CC8B0','#5C9080'))[cor]; r=np.radians(a); R=np.array([[np.cos(r),-np.sin(r)],[np.sin(r),np.cos(r)]]); q=lambda *v:[tuple(np.array([x,y])+R@(np.array(p)*k)) for p in v]
    F.poli(q((-9.6,-6.6),(9.6,-6.6),(9.6,6.6),(-9.6,6.6)),'#3E3440'); F.poli(q((-8.6,-5.6),(8.6,-5.6),(8.6,5.6),(-8.6,5.6)),C[0]); F.poli(q((-8.6,-5.6),(8.6,-5.6),(0,1.6)),C[1]); F.linha(q((-8.6,-5.6),(0,1.4),(8.6,-5.6)),C[2],1.)
    if selo: p=q((8.6,-5.6))[0]; F.bola(p[0],p[1],3.6*k,'#3E0810'); F.bola(p[0],p[1],2.8*k,'#E02A30')
def monte_de_envelopes(w=140,h=92,cheio=1.,semente=1,plano=False):
    """A avalanche de mensagens: uma onda de envelopes, alta à esquerda e caindo para a direita. Fileiras de baixo na frente, para cada envelope se ler inteiro. plano=True: a sala cheia até em cima."""
    F=Folha(w,h); L=[]; n=0
    for y in np.arange(4,h+8,8.):
        for x in np.arange(-4+(n%2)*8,w+8,16.):
            n+=1; a,b,c,d,e,f=[sorte(semente,n,k) for k in range(6)]; x_=x+(a-.5)*8; topo=h*(1-cheio*(.88-.80*(np.clip((x_-22)/(w-22),0,1))**1.25)) if not plano else 10+5*np.sin(x_*.07)+4*np.sin(x_*.19)
            if y+4>topo: L.append((y+(b-.5)*4,x_,(c-.5)*46,int(d*3.99) if e>.45 else 0,f>.78))
        n+=1
    for y,x,a,c,q in L: envelope(F,x,y,a,1.18,c,q)
    return F.pronto()
def um_envelope(a=0.,cor=0,selo=True): F=Folha(26,26); envelope(F,12,14,a,.95,cor,selo); return F.pronto()
def mao_com_envelope():
    """Só a mão do IRISAC para fora, com o último envelope."""
    import rosto_mao
    @rosto_mao.objeto('envelope')
    def _e(M): r=RAMPA['white']; T=M.T; m=T.mask([(-24,-52),(20,-52),(20,-24),(-24,-24)],False); M.peca(m,r,4); T.traco([(-23,-51),(-2,-36),(19,-51)],hexs('#A3968E')[0],1.8,m); M.peca(M.bola(20,-52,6.5),RAMPA['red'],3)
    return rosto_mao.mao_solta('irisac','pinca',0,1.,'dir','envelope',braco=24)
def placa_loja():
    F=Folha(50,68); F.linha([(25,30),(25,67)],'#6A4430',3.4); F.linha([(24.4,30),(24.4,67)],'#A97A50',1.4); F.poli([(1,3),(49,3),(49,33),(1,33)],'#BE1622'); F.poli([(3,5),(47,5),(47,31),(3,31)],'#FAF4E6'); F.texto('LOJA',25,12,'#BE1622'); F.texto('ABERTA',25,23,'#1C1A24'); return F.contorno().pronto()
def notebook(aberto=(0,0),molhado=False,w=92,h=84):
    """Notebook aberto, de frente para a câmera do celular; molhado = com o café escorrendo no teclado."""
    F=Folha(w,h); F.poli([(16,2),(w-10,2),(w-7,47),(13,47)],'#1C2028'); F.poli([(19,5),(w-13,5),(w-10,43),(16,43)],'#D2E0EC')
    F.poli([(21,8),(w-15,8),(w-14.6,14),(20.6,14)],'#34685E')
    for i in range(4): y=18+i*6; F.linha([(21,y),(34+i*5,y)],'#5470A0',1.6); F.linha([(56,y),(w-18-i*3,y)],'#7E9CC4',1.6)
    F.poli([(12,47),(w-6,47),(w,72),(2,72)],'#9AA0A2'); F.poli([(2,72),(w,72),(w-1,77),(3,77)],'#4C545C')
    for j in range(4):
        y=50+j*4.2; a=13-j*1.8; b=w-8+j*1.2
        for k in range(12): u=a+3+(b-a-6)*k/12.; F.poli([(u,y),(u+4.4,y),(u+4.2,y+2.8),(u-.2,y+2.8)],'#30363F')
    F.poli([(38,68),(58,68),(59,71.4),(37,71.4)],'#C4D8D2')
    if molhado:
        F.poli([(30,48),(48,46.6),(66,50),(74,56),(70,63),(60,64),(55,71),(46,73),(43,66),(30,66),(22,59)],'#3A1E14',True); F.poli([(33,50),(47,49),(62,52),(69,57),(60,60),(50,62),(40,61),(28,58)],'#6A3A22',True); F.linha([(36,52),(46,51)],'#C89868',1.4); F.linha([(60,74),(60,82)],'#3A1E14',2.4); F.linha([(46,74),(46,79)],'#3A1E14',2.)
    return F.contorno().pronto()
def xicara():
    """A xícara tombada, com o café que ainda sai."""
    F=Folha(44,34); F.poli([(28,20),(20,24),(10,33),(3,33),(12,22),(26,15)],'#4A2618',True); F.poli([(24,16),(10,28),(8,28),(20,15)],'#7A4428',True); F.linha([(33,5),(38,1),(42,5),(39,10)],'#D8CCBC',2.6); F.poli([(22,10),(34,4),(42,16),(31,25),(25,23)],'#F6F0E0',True); F.poli([(37,8),(42,16),(31,25),(28,24)],'#D0C2B4',True); F.bola(25,17,4.2,'#A3968E',7.); F.bola(25.4,17.4,3.,'#4A2618',5.4); return F.contorno().pronto()
def xicara_em_pe():
    F=Folha(30,28); F.linha([(20,8),(26,8),(27,14),(20,18)],'#D8CCBC',2.8); F.poli([(4,4),(21,4),(19,24),(6,24)],'#F6F0E0'); F.poli([(16,4),(21,4),(19,24),(15,24)],'#D0C2B4'); F.bola(12.5,5,8.4,'#FFFDF4',2.6); F.bola(12.5,5.4,6.8,'#4A2618',1.7); return F.contorno().pronto()
def braco_da_dona():
    """A mão dela que gesticula e esbarra na xícara."""
    return rosto_mao.mao_solta('dona_fabrica','plana',-62,1.15,'esq',braco=90)
def mao_que_devolve():
    """A mão de Shiva que surge de baixo com a xícara."""
    i,m=rosto_mao.mao_solta('shiva','segura',0,.95,'esq',braco=70); return i,m
def tampo(h=84):
    """O tampo da mesa da dona, visto pela câmera do celular."""
    F=Folha(180,h); F.ret(0,0,180,h,'#CCAA74'); F.ret(0,0,180,2,'#E4CA9A'); F.ret(0,2,180,3,'#B08856')
    for y,a,b in ((14,0,60),(22,96,180),(41,20,120),(58,70,180),(71,0,90)): F.linha([(a,y),(b,y+1)],'#BA9460',1.)
    return F.pronto()
def dedos():
    """As duas mãos de Shiva por cima da tampa do notebook seco: só os dedos aparecem."""
    from gente_elenco import ELENCO
    F=Folha(84,24); r=RAMPA[ELENCO['shiva']['skin']]
    for x0 in (8,56):
        for i in range(4): x=x0+i*5.4; F.linha([(x,2),(x+.4,14-abs(i-1.5))],r[1],6.); F.linha([(x-.3,2),(x+.1,13-abs(i-1.5))],r[3],4.); F.linha([(x-.8,3),(x-.6,9)],r[4],1.); F.poli([(x-1.4,11-abs(i-1.5)),(x+1.8,11-abs(i-1.5)),(x+1.6,14-abs(i-1.5)),(x-1.2,14-abs(i-1.5))],'#F0D2BC')
    return F.contorno().pronto()
@rosto_mao.objeto('caneta')
def _caneta(M):
    r=RAMPA['red']; T=M.T; M.peca(T.fita([(4,14),(-3,-22)],5.2,False),r,3); M.peca(T.fita([(-3,-22),(-4.4,-29)],4.,False),r,2); M.peca(T.fita([(-4.4,-29),(-5.4,-34)],2.,False),RAMPA['metal'],2,luz=False)
def lista_de_gastos():
    """A página do caderno com a lista do ano, em close, e a caneta vermelha encostando em «T.I.»."""
    F=Folha(180,320); F.ret(0,0,180,320,'#B08856')
    for i in range(18): F.linha([(0,i*19+6),(180,i*19+2)],'#A27A4A',1.)
    F.poli([(16,16),(176,8),(180,320),(8,320)],'#8A6340'); F.poli([(12,10),(170,4),(176,320),(4,320)],'#FAF4E6')
    for i in range(12): F.linha([(12-i*.6,66+i*24),(171+i*.4,63+i*24)],'#C2D2DE',1.)
    F.linha([(33,10),(27,320)],'#E8A0A0',1.)
    for i in range(9): x=24+i*17; F.bola(x,11-.03*x,3,'#8A6340'); F.linha([(x,14),(x,1)],'#6E767C',2.)
    F.texto('GASTOS 2026',98,43,'#BE1622','g'); L=('ALUGUEL','ESPUMA','TECIDO','LUZ')
    for i,n in enumerate(L):
        y=82+i*27; F.texto(n,72,y,'#2A2A3A','g'); F.linha([(140,y),(145,y+6),(156,y-8)],'#34885E',2.6)
    F.texto('T.I.',64,190,'#2A2A3A','g')
    return F.pronto()
def mao_da_caneta(): return rosto_mao.mao_solta('dona_fabrica','pinca',-34,2.1,'dir','caneta',braco=170)
def parafuso(a=0.):
    """O parafuso que escapa da prateleira: gira em passos de 45 graus."""
    F=Folha(20,20); r=np.radians(a); R=np.array([[np.cos(r),-np.sin(r)],[np.sin(r),np.cos(r)]]); q=lambda *v:[tuple(np.array([10.,10.])+R@np.array(p)) for p in v]
    F.poli(q((-1.6,-3),(1.6,-3),(1.2,7),(-1.2,7)),'#9FB0BA'); F.poli(q((-4.4,-6.4),(4.4,-6.4),(4.4,-2.6),(-4.4,-2.6)),'#E4EAEC'); F.linha(q((-3,-4.5),(3,-4.5)),'#4C5A66',1.); return F.contorno().pronto()
