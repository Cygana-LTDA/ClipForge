"""Peças prontas, em metros e todas do mesmo jeito: f(S, x, z, giro=0, ...). A frente olha para a câmera (-z) com giro 0;
giro=90 encosta as costas na parede DIREITA (frente para a esquerda), giro=-90 na ESQUERDA, giro=180 de costas para a câmera.
O que fica em cima de algo recebe y (a altura do tampo). Dê nome ao que for mexer: with S.nome('van'): van(S, 1, 6)."""
import sys
from motor import *
import motor, telas, fonte, logo
FIXO={ # rampas usadas aqui; não trocam as que a sala já registrou
 'alvo':['#5A535C','#8A8286','#B3AAA4','#D3C9BA','#E8DFCC','#F6F0E0'],'aco':['#1A1E29','#2A313E','#3F4957','#566270','#75808A','#9AA2A4'],
 'rack':['#07080D','#0F1118','#191C26','#262A36','#3A404C','#59606A'],'led':['#0C2A1E','#1C5A3A','#2E9A58','#5ED07E','#A6F0A8','#E0FFD8'],
 'ambar':['#3A200C','#7A4714','#B87420','#E6A53A','#F8CF72','#FFEFC0'],'compensado':['#241A1C','#46332E','#6E5140','#957052','#B8926A','#D6B68A'],
 'azulao':['#101726','#1B2A44','#29456A','#3D648C','#6189A6','#94B2BE'],'cabo':['#2B2C36','#4A4C57','#70737B','#9A9C9F','#C6C6C0','#ECE9DC'],
 'vidro':['#1B2430','#33424F','#5B7078','#8AA0A2','#B4C6C2','#DCE8E0'],'asfalto':['#17161D','#25242C','#34333B','#45444B','#5A5859','#77736F'],
 'calcada':['#3A3640','#5A545A','#7C7573','#9A918A','#B5AA9E','#CEC3B2'],'tijolo':['#2A1418','#4C2226','#6E332F','#8E4A3C','#AA654F','#C68A6C'],
 'papelao':['#2E1D1A','#573A2B','#80593C','#A87A50','#C69A6A','#DFBD8C'],'reboco':['#3B3540','#625A60','#8B8280','#B0A69C','#CBC0B0','#E3D8C5'],
 'ceu_dia':['#5B86A6','#7BA3B8','#9DBEC8','#BFD5D3','#DCE5DA','#F2EFDF'],'chuva':['#1E2430','#343D4C','#525F6E','#7C8A94','#A9B4B8','#D3DAD8'],
 'rosado':['#33122A','#66203F','#A02F4C','#DA4A61','#EA7580','#F6A9A2'],'creme':['#4A3C40','#83706A','#B9A48A','#D8C7A2','#E8DDBC','#F7F0D8']}
def rampas():
    """Registra as rampas das peças na paleta atual, sem trocar as que já existem. As salas já chamam."""
    for n,c in FIXO.items():
        if n not in NOMES: rampa(n,*c)
rampas()
def fx(q,m,nome,n):
    """Cor fixa: não muda com a luz nem some no filtro."""
    q.pinta(m,soma=.013*(n+1),cor=(nome,n))
def tudo(q): return np.ones(len(q.u),bool)
def _mascara(q,f,m,p,x,y,cor):
    h,w=m.shape; W,H=float(np.max(q.w)),float(np.max(q.h)); x=W/2 if x is None else x; y=H/2 if y is None else y
    c=np.floor((q.u-x)/p+w/2+1e-6).astype(int); l=np.floor((y-q.v)/p+h/2+1e-6).astype(int); k=f&(c>=0)&(c<w)&(l>=0)&(l<h); k[k]=m[l[k],c[k]]; fx(q,k,*cor)
def _mede(q,f,texto,linhas,m,p,x,y):
    """Guarda na face a altura da maiúscula em pixels da letra, quantos pixels da tela cada um deles ganhou, em altura e largura, quanto do texto aparece e a caixa
    dele na tela: é o que `confere` e a legenda automática leem."""
    if getattr(q,'letras',None) is None: return
    h,w=m.shape; W,H=float(np.max(q.w)),float(np.max(q.h)); x=W/2 if x is None else x; y=H/2 if y is None else y; n=len(q.u); fu,fv=(np.broadcast_to(a,n) for a in (q.fu,q.fv))
    k=np.broadcast_to(f,n)&(abs(q.u-x)<=w*p/2)&(abs(q.v-y)<=h*p/2); k=k if q.proj.all() else k&~q.proj
    if k.any(): j=q.tela[k[:len(q.tela)]]; l,c=j//motor.W,j%motor.W; q.letras.append((texto,linhas,p/float(np.median(fv[k])),p/float(np.median(fu[k])),float((fu[k]*fv[k]).sum()/(w*h*p*p)),(c.min(),l.min(),c.max()+1,l.max()+1)))
def letreiro(q,f,texto,cor,alt=.3,x=None,y=None,tam='p'):
    """Escreve numa face: alt = altura da maiúscula em metros; (x, y) = centro do texto (o meio da face se faltar). Lê-se se
    alt*f/z >= 7 pixels (fonte 'p') ou 14 ('g')."""
    k=2 if tam=='g' else 1; m=fonte.escreve(texto,tam); _mede(q,f,texto,7*k,m,alt/(7*k),x,y); _mascara(q,f,m,alt/(7*k),x,(float(np.max(q.h))/2 if y is None else y),cor)
def _nome(marca,nome): return nome or ('LOTUS SQUAD' if marca=='lotus' else marca.upper())
def simbolo_marca(q,f,marca,cor,larg=.5,x=None,y=None,completo=False,px=44,nome=None):
    """Símbolo oficial (ou o logotipo inteiro) numa face, com larg metros. px = pixels do desenho: use larg*f/z arredondado.
    Canal sem logotipo no repositório: sai o nome escrito."""
    if not logo.tem(marca): n=_nome(marca,nome); return letreiro(q,f,n,cor,larg/9 if n=='LOTUS SQUAD' else min(larg*.25,larg*7/fonte.largura(n)),x,y)
    m=logo.completo(marca,px) if completo else logo.simbolo(marca,px); _mascara(q,f,m,larg/px,x,y,cor)
def _escala(S,x,y,z): return S.f/max(.8,(S._pil[-1][1]+S._pil[-1][0]@np.array([x,y,z],float))[2])

# o que já existe pronto; cada arquivo usa o que está acima, por isso entra no fim
from acervo.objetos.rede import bobina,cabo,cabo_marca,caixa_ferramentas,cone,escada,frasco,multimetro,rack,roteador,wifi_teto
from acervo.objetos.informatica import celular,gabinete,hd,impressora,monitor,notebook,teclado,telefone_fixo
from acervo.objetos.mobilia import balcao,banco,cadeira_giratoria,estante_caixas,gaveteiro,mesa_escritorio,mesa_redonda,poltrona,prateleira,sofa
from acervo.objetos.utensilios import ar_condicionado,bebedouro,caixa_papelao,extintor,folha,lixeira,papeis,placa_marca,quadro,relogio
from acervo.objetos.portas_janelas import janela,janela_redonda,porta_parede,porta_vidro
from acervo.objetos.plantas import LEQUE,_redonda,planta_redonda,torno,vaso_redondo
from acervo.objetos.luzes import anel_luz,lampada_pendente,luminaria_pe,luminaria_tubo
from acervo.objetos.rua import antena,arvore,banco_praca,caixa_dagua,exterior,fachada,guarda_corpo,interior,palete,poca,poste,reflexos,toldo
from acervo.objetos.veiculos import _roda,caminhao,carro,van
