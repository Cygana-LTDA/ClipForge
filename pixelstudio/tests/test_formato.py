"""A tela do estúdio é a do formato da história: quem desenha recebe o mesmo formato, e uma história não troca nem mistura. O vertical, pixel a pixel, é de test_vertical.py."""
import json,os,subprocess,sys
import numpy as np,pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0]=[P,os.path.join(P,'comandos')]      # os dois sempre, nesta ordem: com comandos/ na frente, `import acervo` acha o comando, e não o pacote
import estudio,novo,formato

VIDEO='''import sys; sys.path.insert(0,{p!r})
from estudio import *
@ambiente('lugar_teste')
def _():
    S=Sala(cx=90,horiz=150,limpa=True); S.deitada=dict(cx=240,hz=100,f=300); S.comodo(esq=-6,dir=6,fundo=4,teto=4); return S
v=Video('lotus',nome='t')
v.plano('lugar_teste',dur=.25,atores=Ator('zelador',pos=(0,3.3)))
{mais}
if __name__=='__main__': v.main()
'''
def historia(d,tela=None,mais=''):
    os.makedirs(d,exist_ok=True); (d/'video.py').write_text(VIDEO.format(p=P,mais=mais),encoding='utf-8')
    if tela: (d/formato.ARQUIVO).write_text(json.dumps({'formato':tela}),encoding='utf-8')
    return d
def roda(d,*a,codigo=0,**amb):
    e={k:x for k,x in os.environ.items() if k!=formato.VARIAVEL}; r=subprocess.run([sys.executable,'-X','utf8',str(d/'video.py'),*a],capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL,env={**e,**amb},cwd=os.path.dirname(P))
    assert (r.returncode!=0)==bool(codigo),r.stderr[-2000:]; return r.stdout+r.stderr

def test_horizontal_do_processo_filho_ao_mp4(tmp_path):
    """Os desenhos nascem em outros processos: todos em 480x270, com a tela inteira desenhada, e o vídeo sai 1920x1080, 30 fps e com as três etiquetas de cor."""
    d=historia(tmp_path/'h','horizontal'); D=tmp_path/'final.py'
    # trancar=False: não entra na fila da máquina, porque o rodador de testes já tem a vez
    D.write_text(f"import sys,runpy\nif __name__=='__main__': sys.argv=[{str(d/'video.py')!r}]; v=runpy.run_path(sys.argv[0])['v']; import render_; render_.mp4(v,{str(d/'t.mp4')!r},procs=1,trancar=False)",encoding='utf-8')
    e={k:x for k,x in os.environ.items() if k!=formato.VARIAVEL}; r=subprocess.run([sys.executable,'-X','utf8',str(D)],capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL,env=e); assert r.returncode==0,r.stderr[-2000:]
    L=sorted((d/'cache-horizontal'/'t').glob('*.npz')); assert len(L)==3 and not (d/'cache').exists()
    for a in L:
        i=np.load(a)['i']; assert i.shape==(270,480,3)
        for faixa in (i[:,:20],i[:,200:280],i[:,-20:],i[:8],i[-8:]): assert faixa.any(-1).mean()>.99      # nem barra nem canto sem desenho
    q=json.loads(subprocess.run(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(d/'t.mp4')],capture_output=True,text=True,check=True).stdout)['streams'][0]
    assert (q['width'],q['height'],q['r_frame_rate'],q['color_space'],q['color_primaries'],q['color_transfer'])==(1920,1080,'30/1','bt709','bt709','bt709')
    assert json.loads((d/'t-tempos.json').read_text('utf-8'))['formato']=='horizontal'

def test_troca_e_mistura_recusadas(tmp_path):
    d=tmp_path/'v'; c=d/'cache'/'t'; c.mkdir(parents=True); np.savez(c/'a-0000.npz',i=np.zeros((320,180,3),np.uint8)); h=tmp_path/'h'; h.mkdir(); (h/formato.ARQUIVO).write_text('{"formato":"horizontal"}','utf-8')
    formato.confere(d)      # vertical sem arquivo nenhum: segue como sempre
    with pytest.raises(formato.FormatoErrado,match='formatos diferentes'): formato.confere(d,h)
    with pytest.raises(formato.FormatoErrado,match='esta história é horizontal'): formato.confere(h)      # este processo é vertical
    s=historia(d,'horizontal'); assert 'o formato não muda depois que ela existe' in roda(s,'planos',codigo=1)
    (h/formato.ARQUIVO).write_text('{"formato":"quadrado"}','utf-8')
    with pytest.raises(formato.FormatoErrado,match='quadrado.*vertical ou horizontal'): formato.do_projeto(h)
    import render_; np.savez(tmp_path/'errado.npz',i=np.zeros((270,480,3),np.uint8))
    with pytest.raises(formato.FormatoErrado,match='480x270'): render_.le(str(tmp_path/'errado.npz'))

def test_o_que_nao_tem_arranjo_recusa_de_uma_vez(monkeypatch):
    from estudio import Plano,Texto,Efeito
    p=lambda:Plano('x',dur=1.,textos=[Texto('oi')],efeitos=[Efeito('chuva'),Efeito('fumaca')],entra=('iris',.3)); p().monta({})      # na vertical, vale
    monkeypatch.setattr(formato,'HORIZONTAL',True)
    monkeypatch.setattr(formato,'FALTA',{'texto':'tire textos='}); monkeypatch.setattr(formato,'FALTA_EFEITO',{'chuva':''}); monkeypatch.setattr(formato,'FALTA_TRANSICAO',{'iris':'em'})      # a regra, e não a lista de hoje
    with pytest.raises(formato.SemArranjo) as e: p().monta({})
    m=str(e.value); assert all(x in m for x in ('tela horizontal','texto','chuva','iris','diga em=')) and 'fumaca' not in m
    monkeypatch.setattr(formato,'FALTA',{}); monkeypatch.setattr(formato,'FALTA_EFEITO',{}); monkeypatch.setattr(formato,'FALTA_TRANSICAO',{}); p().monta({})      # quem faz o arranjo apaga a linha

def test_novo_escolhe_o_formato(tmp_path,capsys):
    assert novo.main([str(tmp_path/'v'),'--nome','a','--canal','lotus','--formato','vertical'])==0 and not (tmp_path/'v'/formato.ARQUIVO).exists()
    assert novo.main([str(tmp_path/'h'),'--nome','a','--canal','lotus','--formato','horizontal'])==0 and formato.do_projeto(tmp_path/'h'/'sub')[0]=='horizontal'
    antes=sorted((tmp_path/'v').iterdir()); capsys.readouterr()
    assert novo.main([str(tmp_path/'v'),'--nome','a','--canal','lotus','--formato','horizontal'])==2 and 'o formato não muda' in capsys.readouterr().err and sorted((tmp_path/'v').iterdir())==antes
    assert novo.main([str(tmp_path/'x'),'--nome','a','--canal','lotus','--formato','quadrado'])==2 and 'vertical ou horizontal' in capsys.readouterr().err and not (tmp_path/'x').exists()

def test_medidas_e_quem_decide(tmp_path):
    """Pelo projeto.json de quem foi chamado, inclusive pelo atalho folha.py; a variável ganha dele, e é ela que os processos filhos recebem."""
    c="import sys; sys.argv={a!r}; sys.path.insert(0,{m!r}); import formato as f; print(f.NOME,f.W,f.H,f.ZOOM,f.CX,f.CY,*f.TEXTO,*f.LEGENDA)"; m=os.path.join(P,'motor')
    h=historia(tmp_path/'h','horizontal')/'video.py'; v=historia(tmp_path/'v')/'video.py'; limpo={k:x for k,x in os.environ.items() if k!=formato.VARIAVEL}
    def diz(*a,**amb): return subprocess.run([sys.executable,'-c',c.format(a=[str(x) for x in a],m=m)],capture_output=True,text=True,check=True,env={**limpo,**amb}).stdout.strip()
    H='horizontal 480 270 4 240 135 24 14 456 256 84 182 396 232'; V='vertical 180 320 6 90 160 15 26 165 265 10 26 146 265'
    assert diz(h)==diz(os.path.join(P,'comandos','folha.py'),h)==diz(v,PIXELSTUDIO_FORMATO='horizontal')==H and diz(v)==diz('')==V
    antes=os.environ.get(formato.VARIAVEL)
    with formato.para_os_filhos(): assert os.environ[formato.VARIAVEL]==formato.NOME
    assert os.environ.get(formato.VARIAVEL)==antes      # não vaza para a próxima história
