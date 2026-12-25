"""Efeitos, transições, molduras e desenhos de tela na horizontal: cobrem a tela deitada inteira e têm os elementos tão juntos quanto na vertical.
O vertical, pixel a pixel, é de test_vertical.py. Nenhuma sala é desenhada: tudo vai sobre uma cor lisa."""
import json,os,subprocess,sys
import numpy as np
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0]=[q for q in (P,) if q not in sys.path]
import estudio,formato,efeitos

A,B,COR=(.9,.1,.1),(.1,.9,.1),np.array((.1,.1,.9),np.float32)
def tela(cor=(0,0,0)): return np.zeros((formato.H,formato.W,3),np.float32)+np.array(cor,np.float32)
def densidade():
    """A parte da tela que cada efeito de muitos elementos pinta, média de alguns instantes."""
    from acervo.efeitos import extras      # registra o vento
    info=dict(atores=[],cam=None,prof=None,fora=None)
    return {n:float(np.mean([efeitos.EFEITOS[n](tela(),t,2.,None,info).any(-1).mean() for t in (.8,.9,1.)])) for n in ('chuva','confete','particulas','respingo','vento')}

def mede():
    """Roda no processo horizontal."""
    from estudio import Plano,Efeito
    from acervo.efeitos import extras,pisca
    from acervo.objetos import na_tela
    # o que antes era recusado agora monta
    for k in [dict(efeitos=[Efeito(n) for n in ('chuva','respingo','particulas','confete','linhas','vidro_molhado','vento','sol','escuro','sombra_de_cima','facho')]),
              dict(entra='iris'),dict(entra='porta'),dict(entra='pisca'),dict(moldura='faixa'),dict(moldura='faixa_fecha'),
              dict(sobre=[na_tela.aviao(),na_tela.aviao_alto(),na_tela.chamada('ANA'),pisca.palpebras(lambda t:.5)])]: Plano(dur=1,legenda=False,**k).monta({})
    a,b=tela(A),tela(B); sobra=lambda o,q:float((np.abs(o-q).max(-1)<.01).mean())
    T={n:dict(ini=sobra(f(a,b,0.,COR,5),a),fim=sobra(f(a,b,1.,COR,5),b),meio=max(sobra(f(a,b,.5,COR,5),a),sobra(f(a,b,.5,COR,5),b))) for n,f in efeitos.TRANSICOES.items()}
    faixa=efeitos.MOLDURAS['faixa'](tela(A),1.)
    def mascara(o,t): m=(o.fazer(t) if callable(o.fazer) else o.fazer)[1]; l,c=np.where(m); return [m.shape,int(l.min()),int(l.max()),int(c.min()),int(c.max()),float(m.mean())]
    D={n:mascara(o,3.) for n,o in (('aviao',na_tela.aviao()),('aviao_alto',na_tela.aviao_alto()),('chamada',na_tela.chamada('ANA')),('fechado',pisca.palpebras(lambda t:0.)))}
    info=dict(atores=[],cam=None,prof=None,fora=None)
    papel=lambda t:efeitos.EFEITOS['confete'](tela(),t,2.,None,info).any(-1)
    oitavos=[[int(q.sum()) for q in np.split(papel(t),8,1)] for t in (.6,1.6)]
    return dict(d=densidade(),oitavos=oitavos,T=T,D=D,bordas=[float(faixa[0].max()),float(faixa[-1].max())])

def test_horizontal():
    r=subprocess.run([sys.executable,'-X','utf8',os.path.abspath(__file__)],capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL,env={**os.environ,formato.VARIAVEL:'horizontal'},timeout=90)
    assert r.returncode==0,r.stderr[-2000:]; h=json.loads(r.stdout.splitlines()[-1])
    v=densidade()      # este processo é o vertical
    for n in v: assert .75<h['d'][n]/v[n]<1.3,(n,h['d'][n],v[n])      # sem a conta por área, cairia a menos da metade
    # confete solto pela largura, já no começo da queda: com o crc32 em cachos, sobravam oitavos vazios ao lado de um com o triplo
    for q in h['oitavos']: assert .5*np.mean(q)<min(q) and max(q)<1.6*np.mean(q),h['oitavos']
    for n,q in h['T'].items():
        assert q['fim']==1 or n=='pisca',(n,q)
        assert q['ini']==1 or n=='pisca',(n,q)      # a pálpebra já começa nos cantos, nas duas telas
    for n in ('iris','porta','pisca','escurece','clarao'): assert h['T'][n]['meio']==0,(n,h['T'][n])      # fechada, não sobra nem um fio das cenas
    assert max(h['bordas'])<.2      # a moldura vai de lado a lado
    D=h['D']; assert all(q[0]==[270,480] for q in D.values()),D
    for n in ('aviao','aviao_alto'): _,l0,l1,c0,c1,_=D[n]; assert l0>=0 and l1<269 and c0>60 and c1<420 and abs((c0+c1)/2-240)<30,(n,D[n])      # inteiro e no meio
    assert D['chamada'][1:5]==[0,269,0,479] and D['fechado'][5]==1,D

if __name__=='__main__': print(json.dumps(mede()))
