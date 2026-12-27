"""O lugar da voz na mistura: o eco passa do fim da fala, e nem os tempos, nem a música, nem os avisos mudam. Quase tudo aqui é só a soma, antes do volume final."""
import contextlib,json,os,subprocess,sys,types,wave
import numpy as np,pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0]=[P,os.path.join(P,'comandos')]      # os dois sempre, nesta ordem: com comandos/ na frente, `import acervo` acha o comando, e não o pacote
import voz
from som import pista
R=voz.TAXA
def grava(a,x):
    with wave.open(str(a),'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((x*32767).astype('<i2').tobytes())
@pytest.fixture
def cena(tmp_path):
    """Quatro falas de 1 s em 9 s, de duas pessoas, com um segundo entre elas; a última acaba meio segundo antes do vídeo."""
    r=np.random.default_rng(4); F=[]; a=tmp_path/'a'; a.mkdir()
    for i in range(4): grava(a/f'c-f0{i+1}.wav',np.r_[np.zeros(R//5),np.convolve(r.standard_normal(R),np.ones(12)/12,'same')*.4,np.zeros(R//5)]); u=voz.util(voz.le_som(str(a/f'c-f0{i+1}.wav'))); F.append(dict(id=f'c-f0{i+1}',quem='grilo' if i%2 else 'ana',ini=.5+2.3*i,dur=(u[1]-u[0])/R))
    grava(tmp_path/'m.wav',.2*np.sin(np.arange(9*R)*.02)); return tmp_path,dict(dur=9.,falas=F,planos=[dict(plano=1,ini=0.,dur=9.)])
def mistura(cena,E=(),trilha=False,cama=False,sem=False):
    d,T=cena; t=d/'t'; t.mkdir(exist_ok=True); E=list(E); n=9*R; todas=T['falas']; T=dict(T,falas=[] if sem else todas)
    lugar=voz._lugares(E,T['falas'],todas); av=voz._mistura(str(t),9.,n,T,todas,'-' if sem else str(d/'a'),E,str(d),{},str(d/'m.wav') if trilha else None,0.,cama,lugar); x=voz.le_som(str(t/'bruto.wav'),2); assert len(x)==n and not any(q.suffix=='.f32' for q in t.iterdir()); return x,av
def test_o_eco_passa_do_fim_e_o_resto_fica_igual(cena):
    seco,_=mistura(cena); x,av=mistura(cena,[dict(fala='c-f02',voz=dict(lugar='estação',distancia='longe'))]); F=cena[1]['falas']; a=int(round(F[1]['ini']*R)); z=a+int(round(F[1]['dur']*R)); assert av==[]
    assert np.array_equal(x[:a],seco[:a]) and not seco[z:z+R//2].any() and np.abs(x[z+100:z+R//5]).max()>1e-3      # as falas de antes não mudam; a cauda está lá
    b=int(round(F[2]['ini']*R)); k=b+int(round(F[2]['dur']*R)); assert np.abs(x[b:k]-seco[b:k]).max()<.02*np.abs(seco[b:k]).max()      # a seguinte começa na mesma amostra: só ganha o resto do eco
def test_o_eco_acaba_com_o_video_sem_estalo(cena):
    x,av=mistura(cena,[dict(personagem='grilo',voz=dict(lugar='estacao',distancia='perto'))]); assert av==[] and np.abs(x[-R//4:-R//5]).max()>1e-3 and np.abs(x[-3:]).max()<1e-4
@pytest.mark.parametrize('cama',[False,True])
def test_musica_e_avisos_seguem_a_gravacao(cena,cama):
    """Todas as falas longe: a música fica no mesmo nível e abaixa nos mesmos lugares, e ninguém é acusado de estar baixo."""
    f=lambda E:mistura(cena,E,True,cama); longe=[dict(personagem=q,voz=dict(lugar='rua',distancia='longe')) for q in ('ana','grilo')]; (a,x),(b,y)=f([]),f(longe); assert x==[] and not any('meio das falas' in q for q in y)
    so=lambda s,E:s-mistura(cena,E)[0]; assert np.abs(so(a,[])-so(b,longe)).max()<1e-5
def test_avisa_a_palavra_que_some_na_musica(cena):
    """A música não abaixa por causa da distância: quem fica fraco demais embaixo dela vira aviso, e só ele."""
    L=lambda d:[dict(fala='c-f03',voz=dict(lugar='rua',distancia=d))]; _,perto=mistura(cena,L('perto'),True,True); _,longe=mistura(cena,L('longe'),True,True); assert perto==[] and len(longe)==1 and 'c-f03' in longe[0] and 'volume_db' in longe[0]
def test_sem_voz_na_lista_o_caminho_e_o_de_sempre(cena,monkeypatch):
    """Nem a conta do lugar é chamada, e a soma é a gravação, amostra por amostra."""
    monkeypatch.setitem(sys.modules,'som.espaco',None); x=voz._mistura; d,T=cena; t=d/'t'; t.mkdir(); assert x(str(t),9.,9*R,T,T['falas'],str(d/'a'),[],str(d),{},None,0.,False)==[]
    y=voz.le_som(str(t/'bruto.wav'),2); g=voz.le_som(str(d/'a'/'c-f01.wav')); i,j=voz.util(g); a=int(round(.5*R)); assert np.array_equal(y[a+240:a+j-i-240],np.repeat(g[i+240:j-240],2,1))
def test_a_fala_vence_o_personagem(cena):
    F=cena[1]['falas']; L=lambda *E:voz._lugares(list(E),F,F); g=dict(personagem='grilo',voz=dict(lugar='rua',distancia='longe',lado=-.4))
    assert L(g)=={i:dict(lugar='rua',metros=10.,lado=-.4) for i in ('c-f02','c-f04')}
    assert L(dict(fala='c-f02',voz=dict(lugar='ouvido')),g)['c-f02']['lugar']=='ouvido' and L(g,dict(fala='c-f04',voz=dict(distancia='perto')))['c-f04']==dict(lugar='rua',metros=1.,lado=-.4)
    assert list(L(g,dict(fala='c-f04',voz=dict(lugar='nenhum'))))==['c-f02'] and voz._lugares([g],[],F)=={}
@pytest.mark.parametrize('e,diz',[(dict(personagem='gato',voz=dict(lugar='rua')),'ana, grilo'),(dict(personagem='grilo'),'use'),(dict(personagem='grilo',voz=dict(lugar='rua'),volume_db=2),'use'),(dict(personagem='grilo',voz=dict(lugar='lua')),'estacao'),
    (dict(fala='c-f01',voz=dict(distancia='longe')),'falta «lugar»'),(dict(fala='c-f01',voz=None),'c-f01'),(dict(som='grilo:1',plano=1,em=0,voz=dict(lugar='rua')),'«personagem»')])
def test_recusa_dizendo_o_que_ha(cena,e,diz):
    F=cena[1]['falas']
    with pytest.raises(voz.Erro,match=diz): voz._lugares([e],F,F)
def test_a_lista_com_voz_ainda_monta_so_os_efeitos(cena):
    """comandos/sons.py pista lê a mesma lista."""
    T=pista.Tempos(cena[1]); E=[dict(personagem='grilo',voz=dict(lugar='rua')),dict(fala='c-f01',voz=dict(lugar='ouvido'))]; assert pista.acerta(E,T)==E and not pista.monta(E,T).any()
def test_do_comando_ao_mp4(cena,monkeypatch):
    """A lista chega ao vídeo com o eco depois da fala, no volume de sempre. Vídeo longo espera a vez da máquina; curto, não."""
    d,T=cena; subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=64x64:r=10:d=9','-c:v','libx264','-preset','ultrafast',str(d/'v.mp4')],check=True,stdin=subprocess.DEVNULL); (d/'t.json').write_text(json.dumps(T)); (d/'l.json').write_text(json.dumps([dict(personagem='grilo',voz=dict(lugar='estacao',distancia='longe'))])); vezes=[]
    monkeypatch.setitem(sys.modules,'scheduler',types.SimpleNamespace(machine_turn=lambda *a,memory_label:(vezes.append((a[0],memory_label)),contextlib.nullcontext())[1])); base=['mixar',str(d/'v.mp4'),str(d/'t.json'),str(d/'a')]
    assert voz.main(base+[str(d/'s.mp4'),'--efeitos',str(d/'l.json')])==0 and vezes==[]; x=voz.le_som(str(d/'s.mp4'),2); f=T['falas'][1]; z=int((f['ini']+f['dur'])*R); i,p=voz.volume(str(d/'s.mp4'))
    assert np.abs(x[z+R//10:z+R//4]).max()>2e-3 and abs(i+14)<1 and p<=-1 and abs(len(x)/R-9)<.06
    monkeypatch.setattr(voz,'CURTO',R); (d/'l.json').write_text('[{"personagem":"grilo","voz":{"lugar":"lua"}}]'); assert voz.main(base+[str(d/'n.mp4'),'--efeitos',str(d/'l.json')])==2 and vezes==[]
    assert isinstance(voz._vez(9*R,'x'),contextlib.nullcontext) and vezes==[('pixelstudio-final','som')]
