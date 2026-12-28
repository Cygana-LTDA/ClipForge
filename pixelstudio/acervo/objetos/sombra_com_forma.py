"""Sombra com forma própria: uma silhueta qualquer projetada na parede, na porta e nos móveis.

O estúdio só faz a sombra do próprio desenho do ator, com uma luz igual para a sala toda. Aqui cada sombra diz a sua forma, a sua luz e a sua força, e pode não ser a de quem está ali:

    from acervo.objetos.sombra_com_forma import SalaSombra,Projeta,corpo,busto
    @ambiente('meu_lugar')
    def _(): S=SalaSombra(cx=90,horiz=150,limpa=True); ...; return S          # o lugar precisa ser uma SalaSombra (os de acervo/lugares/casa_clara.py e despensa.py são)
    v.plano('meu_lugar',soltos=[Projeta('vulto',lambda t:corpo('zelador','lado','andar',t,escala=2.,tam=1.4),pos=(x,0.,z),luz=(x,2.6,z-4.),alvo=.05,lugar='meu_lugar')])

forma(t) devolve dict(m=máscara, ancora=(coluna, linha), k=pixels por metro). pos = onde a origem da silhueta fica no mundo, num plano de z constante; luz = de onde a sombra nasce;
tons = quantos níveis da rampa ela desce; ou alvo = o tom em que ela para, igual em toda parte, que é o que uma lanterna sozinha faz: onde a luz dela não chega sobra o escuro do lugar.
A conta é de projeção de verdade: do ponto da parede até a luz, passando pelo plano da silhueta. Por isso ela dobra em móveis e prateleiras. Duas sombras juntas não somam: vale a mais escura.
A sombra de quem está em cena o estúdio já faz em qualquer lugar, com Plano(sombras=dict(de='nome',luz=...)) (motor/sombra_.py); isto aqui é para os lugares que já nasceram SalaSombra.
Quem tem a sombra assim leva sombra=False no Ator, senão ficam duas. Nada aqui troca função do estúdio: SalaSombra é uma sala, e sem Projeta ela desenha como as outras."""
import numpy as np
from estudio import *
from motor import H,W,Sala
import gente
FICHAS=[
 {'id':'desenho_sombra_projetada','nome':'sombra com forma própria','resumo':'silhueta de corpo projetada numa parede com prateleiras, onde ela dobra','canal':'livre','codigo':'na_estante','exemplo':{'chama':['florista']}},
 {'id':'desenho_sombra_de_corpo','nome':'silhueta de corpo','resumo':'silhueta de corpo inteiro para projetar; pode sair com a barra desfiada','canal':'livre','codigo':'mostra_corpo','exemplo':{'chama':['florista','frente','em_pe',7.0]}},
 {'id':'desenho_sombra_de_busto','nome':'silhueta de busto','resumo':'silhueta de cabeça e ombros tirada do close, para projetar atrás dele','canal':'livre','codigo':'mostra_busto','exemplo':{'chama':['florista']}},
]
PASSO=.17                                             # um nível da rampa, em tom
class SalaSombra(Sala):
    """Sala que aceita Projeta. O resto (caixas, luzes, estados, câmera) é igual."""
    _sil=()
    def _base(s,g,focos):
        """O tom de cada ponto antes da sombra: a mesma conta de motor.compoe, sem o reflexo e o sol, que não entram na conta."""
        P=g['P']; t=g['tom']+s.amb+s.forca*g['nl']*np.where(g['som'],.3,1)-g['ao']
        for (c,fo,ra),w,l in zip(s.pontos,g['pontos'],g['luzes']): t=t+fo*w*l
        for q in focos:
            o=np.asarray(q['p'],float); e=np.asarray(q['alvo'],float)-o; e/=np.linalg.norm(e); u=P-o; d=np.maximum(np.linalg.norm(u,axis=-1),.05); co=(u@e)/d; a=np.radians(q['ang']); w=np.where(co>np.cos(a),1.,np.where(co>np.cos(a*1.35),.45,0.)); t=t+q['forca']*w*np.clip(-(g['nor']*u).sum(-1)/d*.8+.35,0,1)*np.clip(1-(d/q['raio'])**2,0,1)
        return t
    def compoe(s,g,atores=(),sem=(),focos=(),sombras=()):
        sil,s._sil=s._sil,[]
        if not sil: return Sala.compoe(s,g,atores,sem,focos,sombras)
        P,ok=g['P'],g['ok']; tom=g['tom'].copy(); fixo=g['fixo'].ravel().copy(); des=np.zeros(H*W); base=s._base(g,focos)
        for q in sil:
            L,o=np.asarray(q['luz'],float),np.asarray(q['pos'],float); dz=P[:,2]-L[2]
            with np.errstate(divide='ignore',invalid='ignore'): t=(o[2]-L[2])/dz
            k=np.where(ok&(np.abs(dz)>1e-6)&(t>0)&(t<1))[0]; X=L+(P[k]-L)*t[k][:,None]; e=-1 if q['espelho'] else 1
            c=np.floor(q['ancora'][0]+e*(X[:,0]-o[0])*q['k']).astype(int); l=np.floor(q['ancora'][1]-(X[:,1]-o[1])*q['k']).astype(int); h,w=q['m'].shape
            d=(c>=0)&(c<w)&(l>=0)&(l<h); k,c,l=k[d],c[d],l[d]; k=k[q['m'][l,c]]; des[k]=np.maximum(des[k],q['tons']*PASSO if q['alvo'] is None else base[k]-q['alvo'])      # duas sombras juntas não somam: vale a mais escura
        tom-=des; f=~np.isnan(fixo)&(des>0); fixo[f]=np.maximum(fixo[f]-des[f],.05)
        G=dict(g,tom=tom,fixo=fixo.reshape(H,W)); img=Sala.compoe(s,G,atores,sem,focos,sombras); g.update({n:G[n] for n in ('prof','tons','tons_sem_sombra')}); return img      # estudio.py lê g['prof'] depois
_NADA=(np.zeros((1,1,3),np.float32),np.zeros((1,1),bool))
class Projeta(Solto):
    """Uma sombra. forma(t) -> dict(m, ancora=(coluna, linha), k=pixels por metro). pos, luz e tons podem mudar no tempo."""
    def __init__(s,nome,forma,pos,luz,tons=2.,alvo=None,lugar=None,espelho=False,visivel=True):
        def fazer(t):
            f=forma(t); v=lambda q:valor(q,t,None); S=sala(lugar); S._sil=[*S._sil,dict(m=f['m'],ancora=f['ancora'],k=f['k'],pos=v(pos),luz=v(luz),tons=v(tons),alvo=v(alvo),espelho=espelho)]; return _NADA
        Solto.__init__(s,fazer,(0.,0.,1.),sombra=False,visivel=visivel,nome='projeta_'+nome)
# formas do corpo ------------------------------------------------------------------------------------------------------------
def sem_furos(m,lim=5):
    """Fecha os furos de até `lim` pixels (frestas do cabelo com a gola): numa sombra eles viram chuvisco."""
    h,w=m.shape; o=m.copy(); g=np.pad(m,1); perto=~m&(g[2:,1:-1]|g[:-2,1:-1]|g[1:-1,2:]|g[1:-1,:-2]); visto=set()
    for p in map(tuple,np.argwhere(perto)):      # todo furo pequeno tem um pixel encostado na silhueta: parte dele e desiste ao passar do limite
        if p in visto: continue
        furo={p}; fila=[p]; aberto=False
        while fila and len(furo)<=lim:
            y,x=fila.pop()
            for q in((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
                if not(0<=q[0]<h and 0<=q[1]<w): aberto=True      # dá para fora do desenho: não é furo
                elif not m[q] and q not in furo: furo.add(q); fila.append(q)
        if not aberto and len(furo)<=lim:
            visto|=furo
            for q in furo: o[q]=True
    return o
def rasga(m,t,amp=3.,passo=5,sem=3):
    """Desfia a borda: cada faixa de `passo` pixels anda um pouco para dentro ou para fora, e a conta muda duas vezes por segundo."""
    h,w=m.shape; q=int(t*2.4); g=np.random.default_rng(sem); a=g.random((400,)); b=g.random((400,)); f=lambda n,v:(v[(np.arange(n)//passo+7*(q%5))%400]*.55+v[(np.arange(n)//passo)%400]*.45)
    yy,xx=np.mgrid[0:h,0:w]; dente=(np.arange(w)%passo)/passo; dl=(f(w,a)*amp*(.6+.8*dente)).round().astype(int); dentc=(np.arange(h)%passo)/passo; dc=((f(h,b)-.5)*amp*(.6+.8*dentc)).round().astype(int)
    m2=m[np.clip(yy+0*dl[None],0,h-1),np.clip(xx+dc[:,None],0,w-1)]; return m2&m2[np.clip(yy+dl[None],0,h-1),xx]&m2[np.clip(yy-dl[None],0,h-1),xx]
def corpo(quem,vista,acao,t=0.,rasgada=0.,espelho=False,tam=1.,limpo=None,**x):
    """Corpo inteiro; ancora no chão entre os pés. tam = quantas vezes o tamanho do corpo; escala=2 desenha a silhueta em resolução maior; o resto é de gente.desenha.
    rasgada = pixels que a borda se desfia, só daí para baixo: limpo = metros do chão em que começa a parte lisa (0,62 em pé, 0,30 agachado)."""
    d=gente.desenha(quem,vista,acao,t,espelho=espelho,**x); m=np.pad(sem_furos(d['m']),8); a=(d['ancora'][0]+8,d['ancora'][1]+8); k=63.*x.get('escala',1.)
    if rasgada:      # a cabeça e a gola ficam limpas, senão o cabelo vira coroa ou chifre
        limpo=(.30 if acao.startswith('agach') else .62) if limpo is None else limpo; r=rasga(m,t,rasgada,7); l=int(a[1]-limpo*k); m=m.copy(); m[l:]=r[l:]
    return dict(m=m,ancora=a,k=k/tam)
BPX=3.7               # pixels do close por 1/63 m do corpo
_BUSTO={}
def perfil(quem,vista='frente',espelho=False):
    """A máscara do close, guardada."""
    if (quem,vista) not in _BUSTO: import rosto; _BUSTO[quem,vista]=rosto.busto(quem,vista=vista,expressao='neutro')['m']
    m=_BUSTO[quem,vista]; return m[:,::-1] if espelho else m
def busto(quem,vista='frente',t=0.,rasgada=0.,espelho=False,tam=1.,ate=272,desce=0):
    """A silhueta da cabeça e dos ombros tirada do close: é onde o cabelo e a gola se reconhecem. Ancora na base do pescoço; mede como `corpo`. desce = linhas a mais embaixo."""
    m=perfil(quem,vista,espelho)[:ate]; m=np.pad(np.vstack([m,np.repeat(m[-1:],desce,0)]) if desce else m,10); return dict(m=m,ancora=((89 if espelho else 90)+10,160),k=63.*BPX/tam)
# para olhar -------------------------------------------------------------------------------------------------------------------
def _tinta(f): m=f['m']; return np.zeros((*m.shape,3),np.float32)+np.array((.10,.08,.12),np.float32),m
def mostra_corpo(quem,vista='frente',acao='em_pe',rasgada=0.): return _tinta(corpo(quem,vista,acao,.4,rasgada,escala=2.))
def mostra_busto(quem,vista='frente'): return _tinta(busto(quem,vista))
def na_estante(quem='florista',acao='em_pe',tam=1.25):
    """A silhueta de uma pessoa projetada na estante da despensa, sem ninguém na frente."""
    from acervo.lugares import despensa
    S=sala('despensa'); f=corpo(quem,'frente',acao,.4,escala=2.,tam=tam); some=dict(visivel=False); S._sil=[dict(f,pos=(0.,0.,.10),luz=(0.,1.2,40.),tons=2.,alvo=.05,espelho=False)]
    return S.render(cam=S.abertura.com(**despensa.PARA_A_ESTANTE),estado=dict(porta=some,batente=some,parede_fundo=some,corredor=some,lanterna=some,lata=some,rebatida=dict(luz=.9)),estavel=True)
