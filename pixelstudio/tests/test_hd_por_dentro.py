"""As peças que vieram de «Como funciona um HD?»: a forma livre, o HD, o fio, os efeitos de explicar e encaixar, os sons e a trilha da história.
Lugar, efeito e formato são do processo inteiro: a horizontal e a história rodam em processos à parte."""
import os,subprocess,sys
import numpy as np,pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.path[0]!=P: sys.path.insert(0,P)
import estudio,efeitos,formato
from estudio import Sala
from acervo.efeitos import encaixe,explica
from acervo.objetos import hd_aberto as hd
from acervo.sons import hd as sons
from acervo.tecnicas import forma_livre as F
from som import base as B

def _fundo(): return np.zeros((formato.H,formato.W,3),np.float32)+.4
def _roda(codigo,**env):
    r=subprocess.run([sys.executable,'-X','utf8','-c',f'import sys; sys.path.insert(0,{P!r})\n'+codigo],env={**{k:v for k,v in os.environ.items() if k!='PIXELSTUDIO_FORMATO'},**env},stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',timeout=60); assert r.returncode==0,r.stderr[-1500:]

# forma e objetos ---------------------------------------------------------------------------------------------------------------
def test_forma_tem_furo_e_curva():
    """A distância é negativa dentro e positiva fora: no furo não há peça."""
    d=lambda x,z:float(F.menos(F.ret(np.array(x),np.array(z),.5,.5,.1),F.circ(np.array(x),np.array(z),.2)))
    assert d(.35,0)<0<d(0,0) and d(.6,0)>0 and d(.49,.49)>0      # corpo, furo, fora e canto arredondado
    L=F.curva_lisa([(0,0,0),(1,1,0),(2,0,0)]); assert np.allclose(L[0],(0,0,0)) and np.allclose(L[-1],(2,0,0)) and np.abs(np.diff(L,axis=0)).max()<.3
def test_hd_tem_as_pecas_com_nome():
    def grupos(**k): S=Sala(cx=90,horiz=160,limpa=True); hd.cores(); hd.hd_aberto(S,**k); return set(S.grupos)
    inteiro=grupos(); assert {'carcaca','eixo','disco','anel','braco','cabeca','ima_braco','bobina_braco','rampa','tampa','parafusos_tampa'}<=inteiro
    assert not {'tampa','parafusos_tampa'}&grupos(tampa=False) and grupos(corte=True)-inteiro>={'bobinas_meio','anel_ima','meio0','meio8'} and set(hd.SOLTAS)<=inteiro|grupos(corte=True)
def test_a_cabeca_chega_ao_raio_pedido():
    for r in (.4,.66,.88,hd.FORA): x,_,z=hd.ponta(hd.giro_braco(r)); assert abs(np.hypot(x-hd.EIXO[0],z-hd.EIXO[1])-r)<1e-6
def test_cor_e_opcao():
    from motor import PAL,NOMES
    try: hd.cores(destaque=('#04122B','#0A255A','#113E8C','#165BBE','#3A7BD4','#74A5E8')); assert PAL[NOMES.index('hd_viva'),3,2]>.7
    finally: hd.cores()
    assert PAL[NOMES.index('hd_viva'),3,0]>.7
    with pytest.raises(ValueError,match='azulado'): explica.Cores({'azulado':'#0000FF'})

# efeitos -----------------------------------------------------------------------------------------------------------------------
SO_EM_PE=dict(placa_titulo=dict(linhas=['QUEM GIRA?'],numero=1,resposta='O MOTOR'),painel_medida=dict(esquerda='8X LENTO',direita='900 RPM',acesos=8),etiqueta_guia=dict(texto='DISCO',x=12,y=60),selo=dict(texto='2X'))
NOS_DOIS=('vao_setas','encaixe_junta','anel_grande','estilhacos','volta_fita')
def _confere(n,k,t=.0,meio=None):
    a,b=(efeitos.EFEITOS[n](_fundo(),t,1.5,meio or (formato.CX,formato.CY,3),{},**k) for _ in 'ab'); assert a.shape==_fundo().shape and np.isfinite(a).all() and (a==b).all() and (a!=_fundo()).any(),n; return a
@pytest.mark.parametrize('n',[*SO_EM_PE,*NOS_DOIS])
def test_efeito_na_vertical(n):
    for t in (0.,.34 if n=='volta_fita' else .17): _confere(n,SO_EM_PE.get(n,{}),t)      # a seta pisca: em .17 está apagada
    _confere(n,SO_EM_PE.get(n,{}),0.,(2,2,3)); _confere(n,SO_EM_PE.get(n,{}),0.,(formato.W-1,formato.H-1,3))      # o ponto encostado na borda não derruba
def test_encaixe_acaba_e_a_letra_troca_de_cor():
    assert (efeitos.EFEITOS['encaixe_junta'](_fundo(),.5,1.5,(90,160,3),{})==_fundo()).all()      # só três desenhos
    a=_confere('selo',{'texto':'2X'},.5); b=_confere('selo',{'texto':'2X','cores':{'letra':'#00FF00'}},.5); assert (a!=b).any() and (b==np.array([0,1,0],np.float32)).all(-1).any()
def test_na_horizontal():
    _roda("""sys.path.insert(0,sys.path[0]+'/tests'); import test_hd_por_dentro as T,pytest,formato
assert formato.HORIZONTAL
for n in T.NOS_DOIS: T._confere(n,{},.0)
for n,k in T.SO_EM_PE.items():
    with pytest.raises(formato.SemArranjo): T._confere(n,k)""",PIXELSTUDIO_FORMATO='horizontal')

# sons e história ---------------------------------------------------------------------------------------------------------------
def test_o_giro_segue_a_velocidade_e_emenda():
    v=np.concatenate([np.ones(200),np.zeros(200)]); x,_=sons.giro_motor(np.random.default_rng(1),4,(1-v)*8,v); assert x.shape==(2,4*B.SR) and B.forca(x[:,:B.SR])>B.forca(x[:,int(2.5*B.SR):3*B.SR])+20
    e=B.cliques(np.concatenate([x,x],1)); assert not [t for t in e if abs(t-4)<.01]
def test_o_encaixe_aceita_a_nota():
    a,b=(sons.encaixe_seco(np.random.default_rng(1),'medio',n)[0] for n in ('A3','E4')); assert a.shape==b.shape and np.abs(a-b).max()>.05
def test_a_historia_so_usa_preto_branco_e_vermelho_e_cai_no_tempo():
    _roda("""sys.path.insert(0,sys.path[0]+'/historias/shiva-hd-por-dentro'); import numpy as np,trilha,filme_hd
for n in (0,222):
    q=np.asarray(filme_hd.quadro(n)); assert q.shape==(320,180,3) and q.std()>.05; r,g,b=np.moveaxis(q,-1,0); assert (r>=np.minimum(g,b)-.05).all() and (np.abs(g-b)<.08).all()      # cinza ou vermelho
E=trilha.eventos(); t=[a for a,n,*_ in E if n=='encaixe']; assert len(t)==10 and all(a*4==int(a*4) for a in t) and t[-7:]==[18.25+.25*i for i in range(7)] and all(0<=a<28 for a,*_ in E)""")
