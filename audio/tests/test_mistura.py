"""Vozes, trilha e efeitos no vídeo, e o toque de robô, pelo que se mede no som que sai."""
import json,os,subprocess,wave
import numpy as np,pytest
from audio.analisar.fala import util
from audio.analisar.volume import volume
from audio.base.erros import Erro
from audio.base.ffmpeg import le_som
from audio.comandos import voz
from audio.editar.mistura import mixar
from audio.tratar.robo import altura,robo
R=48000
def tom(s,f,a=.3): return a*np.sin(2*np.pi*f*np.arange(int(s*R))/R)
def nada(s): return np.zeros(int(s*R))
def grava(a,x):
    with wave.open(str(a),'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes())
def forca(x,f,a,b):
    """Amplitude da frequência f entre a e b segundos."""
    x=x[int(a*R):int(b*R),0]; return 2*abs(np.mean(x*np.exp(-2j*np.pi*f*np.arange(len(x))/R)))
def test_robo(tmp_path):
    """A dose vai do nada ao quase só robô; tamanho e força ficam. A voz sintética sobe e desce, e a do robô fica numa nota só."""
    t=np.arange(R)/R; f=np.cumsum(150+30*np.sin(2*np.pi*1.5*t))/R; x=sum(np.sin(2*np.pi*f*k)/k for k in range(1,9))*.15; r=lambda y:float(np.sqrt((y**2).mean()))
    assert np.array_equal(robo(x,0),x) and 120<altura(x)<185; Y=[robo(x,d) for d in (.25,.45,1.)]
    assert all(len(y)==len(x) and abs(r(y)/r(x)-1)<1e-6 for y in Y) and r(Y[0]-x)<r(Y[1]-x)<r(Y[2]-x)
    grava(tmp_path/'x.wav',x); a=str(tmp_path/'y.wav'); c=['robo',str(tmp_path/'x.wav'),a,'--dose']; assert voz.main(c+['0.25'])==0 and len(le_som(a))==len(x) and voz.main(c+['0.25'])==2
    assert voz.main(c[:2]+[str(tmp_path/'z.wav'),'--dose','2'])==2 and not (tmp_path/'z.wav').exists()
@pytest.fixture
def pronto(tmp_path):
    """Um mp4 mudo de 8 s, os tempos de duas falas e os áudios delas."""
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc=s=108x192:r=30:d=8','-c:v','libx264','-pix_fmt','yuv420p',str(tmp_path/'v.mp4')],check=True,stdin=subprocess.DEVNULL)
    a=tmp_path/'a'; a.mkdir(); grava(a/'c-f01.wav',np.r_[nada(.5),tom(1.5,400),nada(.5)]); grava(a/'c-f02.wav',np.r_[nada(.2),tom(1.,700)]); d=[util(le_som(str(a/f'c-f0{i}.wav'))) for i in (1,2)]
    (tmp_path/'t.json').write_text(json.dumps(dict(video='c',dur=8.,falas=[dict(id=f'c-f0{i+1}',quem='x',texto='x',ini=[1.,5.][i],dur=(q[1]-q[0])/R) for i,q in enumerate(d)],planos=[dict(plano=1,ini=0.,dur=4.),dict(plano=2,ini=4.,dur=4.)]))); grava(tmp_path/'m.wav',tom(3.,150)); grava(tmp_path/'e.wav',tom(.2,2000)); return tmp_path
def _md5(a): return subprocess.run(['ffmpeg','-v','error','-i',str(a),'-map','0:v','-c','copy','-f','md5','-'],capture_output=True,stdin=subprocess.DEVNULL,check=True).stdout
def test_mixar(pronto):
    d=pronto; (d/'l.json').write_text(json.dumps([dict(arquivo='e.wav',plano=2,em=3.5),dict(trilha_some=[3.6,4.4])])); s=d/'s.mp4'
    assert mixar(str(d/'v.mp4'),str(d/'t.json'),str(d/'a'),str(s),str(d/'m.wav'),efeitos=str(d/'l.json'))==['a trilha tem 3,00 s e foi repetida para cobrir o vídeo']
    assert _md5(s)==_md5(d/'v.mp4'); i,p=volume(str(s)); assert abs(i+14)<1 and p<=-1
    x=le_som(str(s),2); assert abs(len(x)/R-8)<.06
    assert forca(x,400,1.2,2.3)>20*forca(x,400,.1,.9) and forca(x,700,5.2,5.9)>20*forca(x,700,3,4.8) and forca(x,2000,7.5,7.7)>20*forca(x,2000,6.5,7.3)
    livre,baixa,some=[forca(x,150,*q) for q in ((3.1,3.3),(1.3,2.3),(3.8,4.2))]; assert 3<livre/baixa<5.5 and some<livre*.03      # 12 dB embaixo da voz
    assert [a.name for a in d.glob('*.parcial*')]==[]
def test_mixar_ajusta_uma_fala_e_nao_mexe_no_sussurro(pronto):
    d=pronto; T=json.loads((d/'t.json').read_text()); f=T['falas']; f[0].update(ini=.5,dur=1.); f[1]['ini']=2.; f.append(dict(f[1],id='c-f03',ini=4.)); f.append(dict(f[1],id='c-f04',ini=6.)); T['falas']=f; (d/'t.json').write_text(json.dumps(T))
    for i,(hz,a) in enumerate(((400,.3),(700,.3),(900,.03),(1100,.15)),1): grava(d/'a'/f'c-f0{i}.wav',tom(1.,hz,a))      # a 3 é o sussurro, 20 dB abaixo
    def mede(nome,*L):
        (d/'l.json').write_text(json.dumps(L)); r=mixar(str(d/'v.mp4'),str(d/'t.json'),str(d/'a'),str(d/nome),efeitos=str(d/'l.json')); x=le_som(str(d/nome),2); return r,[20*np.log10(forca(x,hz,t+.2,t+.8)) for hz,t in ((400,.5),(700,2.),(900,4.),(1100,6.))]
    r,a=mede('a.mp4'); assert abs(a[0]-a[2]-20)<1 and abs(a[0]-a[3]-6)<1      # sai como foi gravado
    s=[x for x in r if 'c-f03' in x]; assert len(s)==1 and 'sussurro' in s[0] and '{"fala": "c-f03", "volume_db": ' in s[0]
    r,b=mede('b.mp4',dict(fala='c-f04',volume_db=6)); assert abs(b[0]-b[3])<1 and abs(b[0]-b[2]-20)<1 and abs(b[0]-b[1])<1      # só a fala pedida sobe
    for ruim in (dict(fala='c-f09',volume_db=1),dict(fala='c-f01'),dict(fala='c-f01',volume_db='alto'),dict(fala='c-f01',volume_db=1,em=2)):
        with pytest.raises(Erro,match='fala'): mede('c.mp4',ruim)
    with pytest.raises(Erro,match='dois ajustes'): mede('c.mp4',dict(fala='c-f01',volume_db=1),dict(fala='c-f01',volume_db=2))
def test_mixar_cama(pronto,capsys):
    """Música e efeitos feitos um para o outro mantêm a relação entre eles; som do acervo entra pelo nome; `-` é vídeo sem voz."""
    d=pronto; grava(d/'m8.wav',tom(8.,150)); grava(d/'e1.wav',tom(.8,2000)); (d/'l.json').write_text(json.dumps([dict(arquivo='e1.wav',plano=1,em=.05,volume_db=-6,cede_db=6),dict(arquivo='e1.wav',plano=2,em=3.,volume_db=-6),dict(som='grilo:1',plano=2,em=2.4),dict(silencio=dict(plano=1),menos=['e1.wav'])]))
    base=lambda voz_,s:['mixar',str(d/'v.mp4'),str(d/'t.json'),voz_,str(d/s),'--trilha',str(d/'m8.wav'),'--efeitos',str(d/'l.json'),'--cama']
    assert voz.main(base(str(d/'a'),'c.mp4'))==0 and voz.main(base('-','n.mp4'))==0; assert '0 falas' in capsys.readouterr().out
    for s in ('c.mp4','n.mp4'):
        x=le_som(str(d/s),2); r=forca(x,2000,7.1,7.7)/forca(x,150,7.1,7.7); assert forca(x,150,.2,.8)<.01*forca(x,150,7.1,7.7)      # o plano 1 calou a música
        if s=='c.mp4': razao=r; baixa=20*np.log10(forca(x,150,7.1,7.7)/forca(x,150,5.3,5.8)); assert abs(baixa-10)<.6
    assert abs(razao/r-1)<.03
    (d/'l.json').write_text('[{"som":"grylo","plano":1,"em":0}]'); assert voz.main(base('-','z.mp4'))==2 and 'grilo' in capsys.readouterr().err and not (d/'z.mp4').exists()
    assert voz.main(['mixar',str(d/'v.mp4'),str(d/'t.json'),'-',str(d/'z.mp4'),'--cama'])==2
def test_mixar_recusa(pronto,capsys):
    d=pronto; base=['mixar',str(d/'v.mp4'),str(d/'t.json'),str(d/'a')]; s=d/'s.mp4'; s.write_bytes(b'meu'); assert voz.main(base+[str(s)])==2 and s.read_bytes()==b'meu'
    (d/'l.json').write_text('[{"arquivo":"../sumiu.wav","em":1}]'); assert voz.main(base+[str(d/'n.mp4'),'--efeitos',str(d/'l.json')])==2
    (d/'a'/'c-f02.wav').unlink(); assert voz.main(base+[str(d/'n.mp4')])==2; assert 'c-f02' in capsys.readouterr().err; assert not (d/'n.mp4').exists()
