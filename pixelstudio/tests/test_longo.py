"""Vídeo de dez minutos ou mais: som e imagem não se afastam, a mistura em pedaços é a mesma, e quem parou no meio só refaz o que faltava. Nada aqui desenha ou codifica dez minutos."""
import json,os,subprocess,sys,time,types,wave
import numpy as np,pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0]=[P,os.path.join(P,'comandos')]      # os dois sempre, nesta ordem: com comandos/ na frente, `import acervo` acha o comando, e não o pacote
import estudio,atuacao_,formats,formato,render_,voz
from estudio import Plano,Video
from som import base as B,pista

def grava(a,x,taxa=48000):
    with wave.open(str(a),'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(taxa); w.writeframes((x*32767).astype('<i2').tobytes())
def longo(pasta,n,dur=4.1):
    """n planos com uma fala cada, que começa junto com o corte."""
    v=Video('lotus',falas=[dict(id=f'l-f{i:03d}',quem='lotus',texto='um dois',dur_s=1.) for i in range(n)],nome='longo',pasta=str(pasta))
    for i in range(n): v.plano(dur=dur,falas=[f'l-f{i:03d}'],antes=0.,entra=('iris',.5) if i%7==3 else None)
    return v

def test_dez_minutos_em_sincronia(tmp_path,monkeypatch):
    """Do começo ao fim, o corte cai no quadro certo do vídeo e a fala cai no corte, com menos de um quadro (1/30 s) de diferença."""
    v=longo(tmp_path,150).monta(); assert v.dur>=600; escrito=[]
    class Cano:
        def __init__(s,argv,**k): open(argv[-1],'wb').close(); s.stdin=types.SimpleNamespace(write=escrito.append,close=lambda:None)
        def wait(s): return 0
    monkeypatch.setattr(render_,'desenhos',lambda v,ns,*_:{n:str(n) for n in ns}); monkeypatch.setattr(render_,'le',lambda a:np.array([int(a)])); monkeypatch.setattr(render_,'subprocess',types.SimpleNamespace(Popen=Cano,PIPE=-1))
    render_.mp4(v,str(tmp_path/'v.mp4'),trancar=False); Q=np.array([int(np.frombuffer(b,int)[0]) for b in escrito]); T=json.loads((tmp_path/'v-tempos.json').read_text('utf-8')); assert len(Q)==round(v.dur*30)
    corte=[int(np.argmax(Q>=round(p.ini*12)))/30 for p in v.planos]; assert max(abs(c-p['ini']) for c,p in zip(corte,T['planos']))<1/30
    R=2400; monkeypatch.setattr(voz,'TAXA',R); a=tmp_path/'a'; a.mkdir(); T['falas']=[T['falas'][i] for i in (0,75,149)]      # som com 2400 amostras por segundo: a mesma conta, vinte vezes menor
    for f in T['falas']: grava(a/(f['id']+'.wav'),np.r_[np.zeros(R//2),.5*np.sin(np.arange(R)*.9),np.zeros(R//2)],R)
    N=len(Q)*R//30; voz._mistura(str(tmp_path),v.dur,N,T,T['falas'],str(a),[],str(tmp_path),{},None,0.,False); x=np.abs(voz.le_som(str(tmp_path/'bruto.wav'))[:,0]); assert len(x)==N
    for i in (0,75,149): k=int(corte[i]*R); ouvido=k+np.argmax(x[k:]>.05); assert abs(ouvido/R-.03-corte[i])<1/30      # voz.util deixa 30 ms de folga antes da fala

def test_indice_acha_o_mesmo_plano(tmp_path):
    v=longo(tmp_path,40,1.3).monta()
    for n in range(-1,v.n+3):
        t=n/12+1e-6; assert v.em(t) is next((p for p in v.planos if t<p.ini+p.dur-1e-9),v.planos[-1])
        perto=lambda L:[q.i for q in L if q.entra and q.i>0 and abs(n/12-q.ini)<=q.entra[1]/2]; assert perto(v.trocas_perto(n/12))==perto(v.planos)
    from motor import acaso
    a,L=0.,[]
    for j in range(300): a+=2.+2.5*acaso('lotus',0,j); L.append(a)
    for t in (*np.arange(0,30,1/12),*np.arange(590,620,1/12)): assert atuacao_._piscada('lotus',t)==next(((1,2,1)[int((t-q)*12)] for q in L if 0<=(t-q)*12<3),0)

def test_limite_so_na_horizontal(tmp_path,monkeypatch):
    v=longo(tmp_path,1,1200.); w=longo(tmp_path,1,1200.1); w.monta()      # na vertical não há limite
    monkeypatch.setattr(formato,'HORIZONTAL',True); monkeypatch.setattr(formato,'FORMATO',formats.get('horizontal')); assert round(v.monta().dur*30)==36000
    w.pronto=False
    with pytest.raises(ValueError,match=r'20 min \(36002 quadros\).*até 20 min \(36000 quadros\).*divida'): w.monta()

VIDEO='''import sys,time; sys.path.insert(0,{p!r})
from estudio import *
def ponto(t): time.sleep(.04); return np.ones((4,4,3),np.float32),np.ones((4,4),bool)
v=Video('lotus',nome='t')
for i in range(3): v.plano(dur=2.,sobre=Sobre(ponto))
if __name__=='__main__': import render_; render_.desenhos(v,list(range(v.monta().n)),1)
'''
def test_interrompido_so_refaz_o_que_faltava(tmp_path):
    """O processo é morto no meio, um desenho perde o fim e outro fica vazio, como depois de uma queda de luz: na volta, os prontos não são tocados."""
    (tmp_path/'video.py').write_text(VIDEO.format(p=P),'utf-8'); c=tmp_path/'cache'/'t'; roda=[sys.executable,'-X','utf8',str(tmp_path/'video.py')]; prontos=lambda:[a for a in c.glob('*.npz') if '.tmp' not in a.name]
    p=subprocess.Popen(roda,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL); fim=time.time()+40
    while len(prontos())<12 and time.time()<fim and p.poll() is None: time.sleep(.02)
    p.kill(); p.wait(); time.sleep(.6); n=len(prontos()); time.sleep(.4); L=sorted(prontos()); assert 12<=len(L)==n<72      # quem desenhava parou junto
    L[0].write_bytes(L[0].read_bytes()[:-30]); L[1].write_bytes(b''); antes={a.name:a.stat().st_mtime_ns for a in L[2:]}
    r=subprocess.run(roda,capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL); assert r.returncode==0,r.stderr[-2000:]
    assert f'faltam {72-n+2} de 72 desenhos ({n-2} já prontos)' in r.stdout and len(prontos())==72 and {a:(c/a).stat().st_mtime_ns for a in antes}==antes
    for a in prontos(): assert np.load(a)['i'].shape==(320,180,3)

def test_som_em_pedacos_e_o_mesmo(tmp_path):
    """O que se lê aos pedaços é igual ao inteiro, amostra por amostra; o volume de música longa, medido aos poucos, fica a menos de um milésimo de dB."""
    R=B.SR; rng=np.random.default_rng(0); x=(rng.standard_normal((2,25*R+777))*np.linspace(.01,.2,25*R+777)).astype(np.float32)
    assert voz._rms(x.T)==voz._rms(x.T[a:b] for a,b in voz._cortes(x.shape[1]))
    assert abs(B.lufs(x)-B.lufs_aos_poucos(lambda i,j:x[:,i:j],x.shape[1],4))<1e-3 and B.lufs_aos_poucos(lambda i,j:x[:,i:j],100)==-99.
    for de,ate in ((-.7,.4),(0,0),(1,-1)): assert np.array_equal(np.concatenate([pista._lado(de,ate,1001,i,min(1001,i+300)) for i in range(0,1001,300)]),np.linspace(de,ate,1001))
    T=pista.Tempos(dict(dur=12.,falas=[],planos=[dict(plano=1,ini=0.,dur=5.),dict(plano=2,ini=5.,dur=7.)])); n=12*R; som=rng.standard_normal((2,R))*.1
    E=pista.acerta([dict(arquivo='a',plano=1,em=.2,fundo=True,ate=dict(plano=2,fim=-1.),lado=[-1,1],cede_db=3),dict(arquivo='a',plano=1,em=4.5,corta=True,cede_db=6),dict(silencio=dict(plano=2),menos=['a']),dict(arquivo='a',plano=2,em=6.5)],T)
    (tmp_path/'a').write_bytes(b''); C=pista.camadas(E,T,n,str(tmp_path),lambda a:som); m=x[:,:n]; V=pista.presencas(C); K=[(0,70001),(70001,239999),(239999,n-100),(n-100,n)]
    assert np.array_equal(pista.soma(C,n),np.concatenate([pista.soma(C,n,i,j) for i,j in K],1)); y=pista.abaixa(m,E,C,T); assert np.array_equal(y,np.concatenate([pista.abaixa(m[:,i:j],E,C,T,i,V) for i,j in K],1)) and not np.array_equal(y,m)

@pytest.mark.parametrize('m,fica',[('cygana_assalto',('baixo',)),('irisac_orquestra',('violinos1',))])
def test_musica_longa_em_janelas_e_a_mesma(m,fica,monkeypatch):
    """O acorde final, em 4 s, composto em janelas de 1 s, como uma música de dez minutos em janelas de 30: o som é o da conta inteira."""
    from comandos import sons
    from som import compor as C,fita as F
    def toca():
        p=json.loads(json.dumps(sons.modulo(m).tema(12.))); g='esqueleto' if 'esqueleto' in p else 'trechos'; u=p[g][-1]; u['de'],u['ate']={'plano':1,'em':0},{'fim_video':0}; p[g]=[u]
        for b in u['blocos'] if g=='trechos' else p['trechos'][u['id']]: b['notas']=[q for q in b['notas'] if q[0] in fica]
        T=pista.Tempos(dict(dur=4.,planos=[dict(plano=1,ini=0,dur=4.)],falas=[]))
        return C.compor(p,T,proc=1)
    a,fa,ia=toca()
    if m=='cygana_assalto': monkeypatch.setattr(F,'INTEIRO',4*F.SR); assert np.array_equal(toca()[0],a)      # no limite certo ainda é a conta inteira, também para a cauda da sala, que passa do fim
    lido=[]; le=F.Fita.le; monkeypatch.setattr(F,'INTEIRO',0); monkeypatch.setattr(F,'PASSO',F.SR); monkeypatch.setattr(F.Fita,'le',lambda s,i,j:(lido.append((s.canais,(j-i)/F.SR)),le(s,i,j))[1]); b,fb,ib=toca(); assert fa.keys()==fb.keys()=={*fica}
    for x,y in [(a,b)]+[(fa[i],fb[i]) for i in fica]: d=np.abs(x-y); assert d[:,F.SR:-F.SR//2].max()<1e-4 and d.max()<.05      # nas pontas, a conta inteira emenda o fim com o começo (som/fita.py)
    assert abs(ia['lufs']-ib['lufs'])<.02 and [t['ini'] for t in ia['trechos']]==[t['ini'] for t in ib['trechos']]
    assert sum(c==2 and q>3.9 for c,q in lido)==len(fica)+1      # só a leitura final deste teste pede inteiras as faixas e a soma
def test_filtro_em_tamanho_rapido_e_a_conta_circular_de_sempre():
    """Um primo de amostras, com as pontas altas: emendado até um tamanho rápido, o filtro dá o mesmo som, também onde o fim encosta no começo."""
    from som import compor as C
    n=100003; x=np.random.default_rng(1).standard_normal((2,n))*.1+np.linspace(-.3,.3,n); assert not B._so_pequenos(n) and B._tamanho(n)%64==0 and n<=B._tamanho(n)<n*1.02
    for y,g in ((B._k(x),B._curva_k(n)),(C.eq(x,3.,2.),C._curva_eq(n,3.,2.)),(B.filtra(x[0],C._harmonicos_do_grave),C._harmonicos_do_grave(n))):
        z=np.fft.irfft(np.fft.rfft(x if y.ndim==2 else x[0],axis=-1)*g,n,axis=-1); assert y.shape==z.shape and np.abs(y-z).max()<10**(-100/20)
def test_limitador_e_cliques_em_pedacos_iguais_bit_a_bit():
    from som import fita as F
    r=np.random.default_rng(3); n=F.SR*3+17; x=.3*r.standard_normal((2,n)); x[:,70000]+=5; le=lambda i,j:x[:,i:j]
    inteiro=B.limiter(x*1.7,.8,release=.09); y=F.Limitador(le,n,19200)(1.7,.8); assert np.array_equal(np.concatenate([y(a,min(n,a+5000)) for a in range(0,n,5000)],1),inteiro)
    z=.1*np.sin(np.arange(n)/50)*np.ones((2,1)); z[:,60000]+=.5; assert B.cliques(z)==B.cliques_aos_poucos(lambda i,j:z[:,i:j],n,48*100)==[1.249,1.25]
    assert abs(F.pico_real(lambda i,j:z[:,i:j],n,n-1)-B.true_peak(z))<1e-3
    from som.instrumentos import amplificador
    w=x[0]; assert np.array_equal(amplificador(w[5000:9000],trem=.4,inicio=2.,pico=np.abs(w).max(),a=5000),amplificador(w,trem=.4,inicio=2.)[5000:9000])      # o tremolo não recomeça em cada janela
