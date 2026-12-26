"""Móveis e peças de uma casa muito clara e arredondada: branco, menta e pêssego. Os cômodos prontos estão em acervo/lugares/casa_clara.py. Chame cores() uma vez, dentro do lugar."""
import numpy as np
from salas import *
from acervo.objetos.letras import letra_tela
FICHAS=[
 {'id':'painel_de_porta','nome':'painel ao lado da porta','resumo':'painel claro de parede; o texto muda pelo estado do plano, em uma ou duas linhas','canal':'livre','cores':'casa_clara.cores'},
 {'id':'porta_que_gira','nome':'porta que gira','resumo':'folha de porta branca com puxador, que abre para dentro pelo estado do plano','canal':'livre','cores':'casa_clara.cores'},
 {'id':'capacho','resumo':'capacho cor de pêssego para a soleira','canal':'livre','cores':'casa_clara.cores'},
 {'id':'cama_feita','nome':'cama feita','resumo':'cama de solteiro de lado, feita, com a dobra do lençol e travesseiro','canal':'livre','cores':'casa_clara.cores'},
 {'id':'mesinha_abajur','nome':'mesinha com abajur','resumo':'mesinha de cabeceira de duas gavetas com um abajur claro','canal':'livre','cores':'casa_clara.cores'},
 {'id':'tapete_debruado','nome':'tapete debruado','resumo':'tapete baixo verde-menta com a borda marcada','canal':'livre','cores':'casa_clara.cores'},
 {'id':'par_de_chinelos','nome':'par de chinelos fechados','resumo':'par de chinelos de casa azuis, alinhados, com o bico para quem olha','canal':'livre','cores':'casa_clara.cores'},
 {'id':'quadro_claro','nome':'quadro claro','resumo':'quadro de moldura menta com um círculo claro sobre pêssego','canal':'livre','cores':'casa_clara.cores'},
]
EXEMPLOS={
 'painel_de_porta':{'args':[0,1.2,3],'kw':{'texto':'BOM DIA'}},
 'porta_que_gira':{'args':[0,3]},
 'capacho':{'args':[0,3]},
 'cama_feita':{'args':[0,3.4]},
 'mesinha_abajur':{'args':[0,3]},
 'tapete_debruado':{'args':[0,3]},
 'par_de_chinelos':{'args':[0,3]},
 'quadro_claro':{'args':[0,1.4,4.97],'kw':{'meio':0.62}},
}
def cores():
    rampa('casa_parede','#4A4656','#B0B1BA','#CDD0D0','#E2E4DE','#F0EFE7','#FBF9F2'); rampa('casa_piso','#5A4C50','#B09C8A','#CDBBA4','#E0D1B8','#EDE1CB','#F7EFDF')
    rampa('casa_menta','#3A4A50','#789890','#9DB8AC','#BDD1C3','#D8E5D9','#EDF4EA'); rampa('casa_luz','#5A5662','#DAD9D2','#E9E8E0','#F6F5EC','#FDFCF4','#FFFFFA'); rampa('casa_pessego','#94685C','#BC8A78','#D9AC96','#EAC6B0','#F5DECB','#FBEEE1')
    rampa('casa_tinta','#22333A','#243840','#263C44','#284048','#2A444C','#2C4850'); rampa('casa_chinelo','#1E2636','#2A3850','#3A4E6C','#4E6688','#6C86A6','#90A8C2')
# superfícies: para tex= de paredes, pisos e portas ----------------------------------------------------------------------------
def rodape(q): q.pinta((q.face!='topo')&(q.y<.10),'casa_luz'); q.pinta((q.face!='topo')&(np.abs(q.y-.10)<q.fv*.6),nivel=-1)
def tabuas(q): f=q.face=='topo'; q.pinta(f&(q.grade(q.x+.2,q.fu,.45)),nivel=-1)
def placas(q): f=q.face=='base'; q.pinta(f,'casa_luz',soma=.2); q.pinta(f&(q.grade(q.x+.6,q.fu,1.2)|q.grade(q.z,q.fv,1.2)),nivel=-1)
def almofada(q): f=(q.face=='frente')|(q.face=='tras'); b=.09; q.pinta(f&((np.abs(q.u-b)<q.fu*.6)|(np.abs(q.u-(q.w-b))<q.fu*.6)|(np.abs(q.v-b)<q.fv*.6)|(np.abs(q.v-(q.h-b))<q.fv*.6)),nivel=-1)      # o risco em volta da folha da porta
# peças ------------------------------------------------------------------------------------------------------------------------
def painel_de_porta(S,x,y,z,texto='',nome='painel'):
    """y = o pé dele. estado={nome: dict(texto='BOM DIA|VIZINHANÇA')}: '|' quebra a linha, '' apaga, e o texto pode mudar no tempo."""
    def tela(q):
        f=q.face=='frente'; q.pinta(f,'casa_menta',nivel=2); q.pinta(f&q.ret(.035,.035,q.w-.035,q.h-.035),'casa_luz',nivel=5); a=q.est.get('texto',texto)
        if a: letra_tela(q,f,a.split('|'),('casa_tinta',2),1.0,.50)
    with S.nome(nome): S.caixa(x,y,z,1.12,.62,.05,'casa_menta',tex=tela)
def porta_que_gira(S,x,z,nome='folha'):
    """x = o meio da folha fechada, de 0,98 m. estado={nome: dict(giro=0..-84)}: a dobradiça fica à direita e ela abre para o fundo."""
    r=lambda v:round(v,6)
    with S.nome(nome,pivo=(r(x+.48),0,r(z-.02))): S.caixa(x,.01,z,.98,2.12,.05,'casa_luz',tex=almofada); S.caixa(r(x-.40),.95,r(z-.04),.03,.24,.03,'casa_menta',-.2)
def capacho(S,x,z,sombra=True): S.caixa(x,-.005,z,1.3,.035,.55,'casa_pessego',.02,sombra=sombra)
def cama_feita(S,x,z):
    """De lado para quem olha, com a cabeceira à direita; 2,2 m por 1,1 m. (x, z) = o meio."""
    S.caixa(x+1.14,0,z,.07,.95,1.12,'casa_menta',.02); S.caixa(x,.10,z,2.2,.20,1.06,'casa_menta',-.04); [S.caixa(x+a*1.0,0,z-.46,.07,.10,.07,'casa_menta',-.1) for a in(-1,1)]
    S.caixa(x,.30,z,2.18,.20,1.04,'casa_luz',.02); S.caixa(x-.32,.27,z,1.62,.26,1.10,'casa_pessego',.03,tex=lambda q:q.pinta((q.face!='topo')&(q.v<.03),nivel=-1)); S.caixa(x+.56,.33,z,.26,.215,1.11,'casa_luz',.06); S.caixa(x+.88,.50,z,.36,.13,.66,'casa_luz',.08,tomba=8)
def mesinha_abajur(S,x,z):
    S.caixa(x,0,z,.46,.48,.42,'casa_luz',tex=lambda q:q.pinta((q.face=='frente')&q.fioh(q.h*.5),nivel=-1)); S.cilindro(x,.48,z,.055,.03,'casa_menta'); S.cilindro(x,.51,z,.016,.16,'casa_menta'); S.cilindro(x,.64,z,.14,.18,'casa_luz',.1,r2=.09)
def tapete_debruado(S,x,z,larg=1.15,fundo=.72): S.caixa(x,0,z,larg,.012,fundo,'casa_menta',.04,sombra=False,tex=lambda q:q.pinta((q.face=='topo')&~q.ret(.05,.05,q.w-.05,q.h-.05),nivel=-1))
def par_de_chinelos(S,x,z,nome='chinelos'):
    """Num grupo com nome: estado={nome: dict(visivel=False)} tira os dois."""
    with S.nome(nome):
        for a in(-1,1):
            c=x+a*.085; S.caixa(c,.014,z,.115,.028,.29,'casa_luz',-.12); S.caixa(c,.042,z,.10,.008,.27,'casa_chinelo',.0)
            with S.junto(): S.cilindro(c,.045-.06,z-.055,.058,.15,'casa_chinelo',.05,incl=90); S.caixa(c,.03,z-.125,.105,.04,.03,'casa_chinelo',.05)
def quadro_claro(S,x,y,z,meio=.5):
    """meio = onde fica o círculo, de 0 a 1 na largura."""
    S.caixa(x,y,z,.62,.46,.03,'casa_menta',.02,tex=lambda q:(q.pinta((q.face=='frente')&q.ret(.04,.04,q.w-.04,q.h-.04),'casa_pessego'),q.pinta((q.face=='frente')&(np.hypot(q.u-q.w*meio,q.v-q.h*.5)<.09),'casa_luz')))
