"""Vídeo de dez minutos ou mais: som e imagem não se afastam e a mistura em pedaços é a mesma. Nada aqui desenha ou codifica dez minutos."""
import json,os,subprocess,sys,time,types,wave
import numpy as np,pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0]=[q for q in (P,os.path.join(P,'comandos')) if q not in sys.path]
import estudio,formats,formato,render_,voz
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
