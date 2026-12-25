"""As peças que vieram dos seis vídeos aprovados: cada desenho solto, efeito, ação e pessoa sai na vertical e na horizontal, sem erro e sem sair vazio.
O que ocupa a tela de lado a lado tem a largura do formato. As salas são conferidas em test_lugares_deitados.py; a horizontal roda em processo à parte."""
import os,subprocess,sys
AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.dirname(AQUI))
ARQUIVOS=('maos','pao_de_perto','papel_de_perto','consultorio_de_perto','flores_de_perto','conversas','marcas')
DE_LADO_A_LADO=('gergelim','boca_forno','folha_na_lente','planta','tres_dedos','bancada','troca_de_cartoes','cartoes_certos','convergem')

def confere():
    import importlib,numpy as np,estudio,formato,gente,efeitos
    from comandos import acervo as A
    itens=[d for d in A.itens() if d['tipo']=='objeto' and os.path.basename(d['arquivo'])[:-3] in ARQUIVOS]; assert {os.path.basename(d['arquivo'])[:-3] for d in itens}==set(ARQUIVOS)
    for d in itens:
        if 'codigo' not in d:
            I=A.desenho(d,96,90); assert I is not None and float(I.std())>.01,d['id']; continue
        f=getattr(A.modulo(d),d['codigo']); r=f(*A._tupla(A.exemplo(d).get('chama',[])))
        for t in ((0.,1.1,3.) if callable(r) else (0.,)):
            q=r(t) if callable(r) else r; i,m=q[:2] if isinstance(q,tuple) else (q,np.ones(q.shape[:2],bool))
            assert i.shape[:2]==m.shape and np.isfinite(i).all(),(d['id'],t)
            if t: assert m.any(),(d['id'],t)
            if d['codigo'] in DE_LADO_A_LADO: assert i.shape[1]==formato.W,(d['id'],i.shape)
    m=importlib.import_module('acervo.efeitos.de_perto'); importlib.import_module('acervo.acoes.consultorio'); importlib.import_module('acervo.personagens.crianca_casa')
    fundo=np.zeros((formato.H,formato.W,3),np.float32)+.4; meio=(formato.CX,formato.H//2)
    for n,k in (('petalas',{}),('confete_canhoes',{}),('dino',{}),('pinca',{}),('pinca',{'leva':'bolacha'}),('pinca',{'leva':'dino'})):
        a,b=(efeitos.EFEITOS[n](fundo.copy(),.6,1.5,meio,{},**k) for _ in range(2)); assert (a==b).all() and (a!=fundo).any(),(n,k)
    lado=efeitos.EFEITOS['pinca'](fundo.copy(),.6,1.5,meio,{}); assert (lado[:,-1]!=fundo[:,-1]).any(),'o braço da pinça acaba antes da borda'
    for quem,acao in (('shiva','lupa_mao'),('crianca_casa','abraca_mesa'),('crianca_casa','engatinhar')): assert gente.desenha(quem,'frente' if acao!='engatinhar' else 'lado',acao,.3)['m'].any()

def test_na_vertical(): confere()
def test_na_horizontal():
    r=subprocess.run([sys.executable,'-X','utf8',os.path.abspath(__file__)],env={**os.environ,'PIXELSTUDIO_FORMATO':'horizontal'},capture_output=True,text=True,encoding='utf-8'); assert r.returncode==0,r.stderr[-1500:]
if __name__=='__main__': confere()
