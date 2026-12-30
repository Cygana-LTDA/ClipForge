"""O acervo de som, a porta do módulo e os comandos `python -m audio`."""
import hashlib,json,os,re,subprocess,sys
import pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAIZ=os.path.dirname(P)
if RAIZ not in sys.path: sys.path.insert(0,RAIZ)      # rodado direto, para `grava`
import audio
from audio import __main__ as comandos,acervo
from audio.comandos import acervo as lista,climas,sons,voz
FICHAS=os.path.join(P,'tests','fichas.json')
def _hashes(): return {f"{d['tipo']}/{d['id']}":hashlib.sha1(json.dumps({k:v for k,v in d.items() if k not in ('arquivo','nome')},ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:12] for d in acervo.fichas()}
def _py(*a): return subprocess.run([sys.executable,'-X','utf8',*map(str,a)],cwd=RAIZ,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',timeout=120)

# acervo ------------------------------------------------------------------------------------------------------------------------
def test_acervo_bem_formado():
    I=acervo.fichas(); chaves=[(d['tipo'],d['id']) for d in I]; assert len(chaves)==len(set(chaves))
    for d in I:
        assert d['tipo'] in acervo.TIPOS and re.fullmatch(r'[a-z0-9_]+',d['id']),d
        assert 5<=len(d['resumo'])<=100 and '\n' not in d['resumo'],d
        assert 2<=len(d.get('nome',d['id']))<=40 and d.get('nome')!=d['id'],d      # nome só quando diz mais do que o id
        assert set(lista.donos(d))<={'livre','lotus','pixel','atomx','shiva','irisac','cygana'} and lista.donos(d),d
        assert os.path.isfile(os.path.join(P,d['arquivo'])) and lista.chamada(d),d
        assert callable(getattr(acervo.modulo(d),d['id'] if d['tipo']=='som' else 'partitura')),d
def test_nenhum_item_sumiu_nem_mudou_de_ficha():
    """audio/tests/fichas.json: o hash de cada ficha, sem o arquivo em que ela mora nem o nome escrito para gente. Item novo entra com `python audio/tests/test_acervo_do_som.py grava`, que recusa mudar os antigos."""
    antes=json.load(open(FICHAS,encoding='utf-8')); agora=_hashes(); assert len(antes)>=74
    assert {k:agora.get(k) for k in antes}==antes; assert set(agora)==set(antes),'item novo: rode python audio/tests/test_acervo_do_som.py grava'
def test_quem_recebe_uma_ficha_pode_mudar_a_sua():
    a=acervo.fichas(); a[-1]['descricao']['genero'].append('valsa'); assert 'valsa' not in acervo.fichas()[-1]['descricao']['genero']
def test_listar_exemplo_e_json(tmp_path,capsys):
    assert lista.filtra('musica','canal_que_nao_existe')==[] and {'patinho','fundo_mar'}<={d['id'] for d in lista.filtra('som','pixel')}      # do canal ou livre
    assert lista.filtra(busca='RELÓGIO')==lista.filtra(busca='relogio')!=[] and {d['id'] for d in lista.filtra(busca='vibrafone')}=={'atomx_faroeste','cygana_assalto','lotus_bossa_de_espera','lotus_obrigado'}
    assert comandos.main(['listar','--tipo','som','--busca','telefone'])==0; s=capsys.readouterr().out; assert 'telefone_de_mesa' in s and 'musica' not in s
    assert comandos.main(['exemplo','patinho','hd_por_dentro'])==0; s=capsys.readouterr().out; assert '"som": "patinho:minimo"' in s and 'python -m audio tema hd_por_dentro 20 tema.wav' in s
    assert comandos.main(['exemplo','patino'])==1 and 'Parecidos: patinho' in capsys.readouterr().out
    a=tmp_path/'a.json'; assert comandos.main(['json',str(a)])==0 and json.loads(a.read_text('utf-8'))==dict(versao=1,itens=acervo.fichas())
    antes=a.read_bytes(); assert comandos.main(['json',str(a)])==2 and a.read_bytes()==antes and 'já existe' in capsys.readouterr().err
def test_so_o_que_e_novo(monkeypatch):
    monkeypatch.setattr(lista,'ja_havia',lambda ref:{f"{d['tipo']}/{d['id']}" for d in acervo.fichas()}-{'som/patinho'}); assert [d['id'] for d in lista.filtra(novos='main')]==['patinho']

# porta -------------------------------------------------------------------------------------------------------------------------
def test_a_porta_abre_tudo_o_que_promete_e_so_isso():
    assert all(getattr(audio,n) is not None for n in audio.__all__) and issubclass(audio.Erro,Exception)
    assert not {a.split('.')[0] for a in os.listdir(P)}&set(audio.__all__)      # um nome igual ao de uma pasta mudaria de sentido depois do primeiro import
    with pytest.raises(AttributeError,match='le_som'): audio.nada
def test_importar_a_porta_nao_carrega_nada():
    r=_py('-c',"import sys,audio; assert 'numpy' not in sys.modules and not [m for m in sys.modules if m.startswith('audio.')]"); assert r.returncode==0,r.stderr
def test_cada_comando_tem_um_dono(capsys):
    N=[n for g in (lista,sons,climas,voz) for n in g.NOMES]; assert len(N)==len(set(N)) and comandos.main(['nada'])==2 and 'mixar' in capsys.readouterr().err
    assert comandos.main([])==0; s=capsys.readouterr().out; assert all(f'python -m audio {n} ' in s for n in N)
def test_medir_um_wav_cortado_e_recusado_com_frase(tmp_path,capsys):
    a=tmp_path/'a.wav'; a.write_bytes(b'RIFF'); assert comandos.main(['medir',str(a)])==2 and 'não é um WAV' in capsys.readouterr().err
def test_os_textos_so_citam_comando_e_arquivo_que_existem():
    N={n for g in (lista,sons,climas,voz) for n in g.NOMES}; junta=lambda *p: os.path.join(RAIZ,*p)
    T=[os.path.join(d,a) for r in ('audio','pixelstudio',os.path.join('skills','clipforge-story-animation')) for d,_,L in os.walk(junta(r)) for a in L if a.endswith('.md') and a!='CHANGELOG.md']; vistos=0
    for a in T:
        t=open(a,encoding='utf-8').read(); C=re.findall(r'-m audio (\w+)',t); vistos+=len(C); assert set(C)<=N,(a,set(C)-N)
        for c in re.findall(r'(?<![\w/])audio/[\w/]+\.(?:py|json|md)',t): assert os.path.isfile(junta(c)),(a,c)
    assert vistos>10
    t=open(junta('audio','README.md'),encoding='utf-8').read()
    for c in re.findall(r'`((?:base|analisar|tratar|compor|acervo|editar)/[\w/]*(?:\.py)?)`',t): assert os.path.exists(junta('audio',c)),c
def test_os_processos_do_compositor_acham_o_modulo(tmp_path):
    """No Windows, cada processo novo importa o módulo pelo nome: rodado por `python -m audio`, ele tem de achar o mesmo pacote."""
    a=tmp_path/'t.wav'; r=_py('-m','audio','tema','hd_por_dentro','8',a,'--proc','2'); assert r.returncode==0,r.stderr; assert a.stat().st_size>8*48000*3 and (tmp_path/'t-quebras.json').is_file()

# privacidade -------------------------------------------------------------------------------------------------------------------
def test_sem_caminho_de_usuario():
    A=[os.path.join(d,a) for d,_,L in os.walk(P) for a in L if a.endswith(('.py','.md','.json')) and os.path.basename(d)!='tests']; assert len(A)>30
    for a in A: t=open(a,encoding='utf-8').read(); assert not re.search(r'\b[A-Za-z]:[\\/](?![\\/])|[\\/]Users[\\/]|/home/|OneDrive|artifacts/melhorias',t),a
if __name__=='__main__' and sys.argv[1:]==['grava']:
    a=json.load(open(FICHAS,encoding='utf-8')) if os.path.exists(FICHAS) else {}; b=_hashes(); mudou=[k for k in a if b.get(k)!=a[k]]
    if mudou: raise SystemExit(f'mudou ou sumiu, e não gravo por cima: {mudou}')
    with open(FICHAS,'w',encoding='utf-8',newline='\n') as f: json.dump(b,f,ensure_ascii=False,indent=0,sort_keys=True); f.write('\n')
    print(len(a),'->',len(b))
