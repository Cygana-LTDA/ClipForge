"""acervo.py, novo.py e voz.py. O que desenha muito ou codifica vídeo inteiro leva a marca `render`."""
import os,sys,re,json,inspect,struct,subprocess,wave
import numpy as np, pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if P not in sys.path: sys.path.insert(0,P)
import estudio,novo,esqueleto,voz,acervo as pacote
from comandos import acervo

FICHAS=os.path.join(P,'tests','fichas.json')
def _hashes(): import hashlib; return {f"{d['tipo']}/{d['id']}":hashlib.sha1(json.dumps({k:v for k,v in d.items() if k not in ('arquivo','nome')},ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:12] for d in acervo.itens()}
# acervo ------------------------------------------------------------------------------------------------------------------------
def _ids(tipo,arquivo=None,pref=''): return {acervo.codigo(d) for d in acervo.itens() if d['tipo']==tipo and (arquivo is None or d['arquivo']==arquivo) and d['id'].startswith(pref)}
def _moveis(m):
    """Funções públicas do módulo cujo primeiro argumento é a sala."""
    return {n for n,f in vars(m).items() if inspect.isfunction(f) and f.__module__==m.__name__ and not n.startswith('_') and next(iter(inspect.signature(f).parameters),None)=='S'}
def test_acervo_bem_formado():
    I=acervo.itens(); chaves=[(d['tipo'],d['id']) for d in I]; assert len(chaves)==len(set(chaves))
    for d in I:
        assert d['tipo'] in acervo.TIPOS and re.fullmatch(r'[a-z0-9_]+',d['id']),d
        assert 5<=len(d['resumo'])<=100 and '\n' not in d['resumo'],d
        assert 2<=len(d.get('nome',d['id']))<=40 and d.get('nome')!=d['id'],d      # nome só quando diz mais do que o id
        assert set(acervo.donos(d))<={'livre','lotus','pixel','atomx','shiva','irisac','cygana'} and acervo.donos(d),d
        assert os.path.isfile(os.path.join(P,d['arquivo'])),d
def test_nenhum_item_sumiu_nem_mudou_de_ficha():
    """tests/fichas.json: o hash de cada ficha, sem o arquivo em que ela mora nem o nome escrito para gente, que não mudam o desenho. Item novo entra com `python tests/test_comandos.py grava`, que recusa mudar os antigos."""
    antes=json.load(open(FICHAS,encoding='utf-8')); agora=_hashes(); assert len(antes)>=328
    assert {k:agora.get(k) for k in antes}==antes; assert set(agora)==set(antes),'item novo: rode python tests/test_comandos.py grava'
def test_acervo_json(tmp_path):
    a=tmp_path/'a.json'; assert acervo.main(['json',str(a)])==0 and json.loads(a.read_text('utf-8'))==dict(versao=1,itens=acervo.para_fora())
    assert [d for d in acervo.itens() if d not in acervo.para_fora()]==[d for d in acervo.itens() if d['tipo']=='tecnica']!=[]      # só a técnica fica fora: a biblioteca não tem tipo para ela
    with pytest.raises(SystemExit): acervo.main(['json',str(a)])
def test_imagens_para_a_biblioteca(tmp_path,capsys,monkeypatch):
    """O carimbo só muda com o que muda o desenho; a imagem sai fora do estúdio e o item sem figura diz o motivo."""
    from comandos import imagens
    d=next(d for d in acervo.itens() if d['id']=='mao_caneta'); c=imagens.carimbo(d)
    assert c==imagens.carimbo({**d,'nome':'outro','resumo':'outro'})!=imagens.carimbo({**d,'codigo':'outro'})
    monkeypatch.setitem(imagens._L,d['arquivo'],imagens._le(d['arquivo'])+'#'); assert imagens.carimbo(d)!=c
    assert imagens.main(['--lista'])==0; L=[json.loads(l) for l in capsys.readouterr().out.splitlines()]; assert len({l['item'] for l in L})==len(acervo.para_fora()) and all(len(l['stamp'])==24 for l in L)
    monkeypatch.setitem(acervo._E,('objeto','mesa'),{'sem_imagem':True})
    assert imagens.main(['--pasta',str(tmp_path/'i'),'--item','objeto/mao_caneta','--item','objeto/mesa'])==0; a,b=[json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert os.path.getsize(a['file'])>100 and b=={'item':'objeto/mesa','why':imagens.SEM}
    for ruim in (['--pasta',os.path.join(P,'x')],['--pasta',str(tmp_path),'--item','objeto/nada']):
        with pytest.raises(SystemExit): imagens.main(ruim)
def test_imagem_de_efeito_que_so_aparece_comparado(monkeypatch):
    """O relâmpago sai ao lado da cena sem ele, e o tremor em mais de uma posição; o exemplo do acervo não muda."""
    from comandos import imagens
    d={x['id']:x for x in acervo.itens() if x['tipo']=='efeito'}; antes={k:dict(acervo.exemplo(d[k])) for k in imagens.COMPARA}
    I=imagens._compara(d['raio_ceu']); m=I.shape[1]//2; assert I[:40,m+4:].mean()-I[:40,:m-4].mean()>.25
    T=imagens._compara(d['tremor']); assert len(np.unique(T.reshape(-1,3),axis=0))>len(np.unique(acervo.desenho(d['tremor'],*imagens.CELAS['efeito']).reshape(-1,3),axis=0))
    assert {k:acervo.exemplo(d[k]) for k in antes}==antes
    c=imagens.carimbo(d['tremor']); fora=imagens.carimbo(d['chuva']); monkeypatch.setitem(imagens.COMPARA,'tremor',99); assert imagens.carimbo(d['tremor'])!=c and imagens.carimbo(d['chuva'])==fora
def test_arquivo_novo_entra_sem_editar_outro(tmp_path):
    """Uma pessoa, um objeto na mão, uma ação e um móvel, cada um num arquivo novo."""
    import shutil; c=tmp_path/'pixelstudio'; shutil.copytree(P,c,ignore=shutil.ignore_patterns('tests','__pycache__'))
    (c/'acervo/personagens/vizinho.py').write_text('''from gente_elenco import registra,ELENCO
from gente_grades import G,META
FICHAS=[{'id':'vizinho','resumo':'vizinho de teste','canal':'livre','vistas':['frente'],'acoes':'todas as pessoas'}]
registra('vizinho',corpo=dict(ELENCO['mae'],top='red'),cabeca={k:v for k,v in G['mae'].items() if k!='3q_costas'},medida=META['mae'])
''',encoding='utf-8')
    (c/'acervo/acoes/teste.py').write_text('''from gente_poses import acao,em_pe
FICHAS=[{'id':'teste','resumo':'ação de teste','canal':'livre'}]
@acao('teste',1.,True,passo=.5)
def teste(t,c,x): return em_pe(t,c,x)
''',encoding='utf-8')
    (c/'acervo/objetos/teste.py').write_text('''from motor import *
from gente_objetos import mao,bloco
from gente_poses import SEGURA,um
FICHAS=[{'id':'tijolo','resumo':'tijolo de teste','canal':'livre'},{'id':'mao_tijolo','resumo':'tijolo de teste, na mão','canal':'livre','codigo':'tijolo'}]
def tijolo(S,x,z): S.caixa(x,0,z,.3,.2,.2,'vermelho')
@mao('tijolo')
def _tijolo(T,E,nome,H,s,ex,f,lado,t,P): bloco(T,E,H,(6,4,4),'red')
SEGURA['tijolo']=(lambda:um('d',10,-17,16),'e')
''',encoding='utf-8')
    r=_py('-c','''import sys; sys.path.insert(0,sys.argv[1]); import estudio,gente; from comandos import acervo; import acervo as p
I=[d for d in acervo.itens() if d['id'] in('vizinho','teste','tijolo','mao_tijolo')]; assert len(I)==4
for d in I: acervo.modulo(d); assert acervo.desenho(d,*acervo.CELAS[d['tipo']]) is not None,d
assert 'vizinho' in gente.QUEM and gente.PASSO['vizinho']['teste'] and gente.PASSO['mae']['teste'] and 'tijolo' in gente.OBJETOS''',c,PIXELSTUDIO=str(c)); assert r.returncode==0,r.stderr
def test_acervo_personagens_e_acoes():
    import gente,gente_elenco; pacote.todas()
    assert _ids('personagem')==set(gente_elenco.ELENCO)|set(gente_elenco.PROPRIOS)=={*gente.QUEM}
    assert _ids('acao')==set(gente.ACOES)
    for q,p in gente_elenco.PROPRIOS.items(): assert set(next(d for d in acervo.itens() if d['id']==q and d['tipo']=='personagem')['acoes'])==set(p['acoes']),q
    gato=next(d for d in acervo.itens() if d['id']=='gato' and d['tipo']=='personagem'); assert set(gato['acoes'])==set(gente.ACOES_GATO)
    assert _ids('objeto',pref='mao_')==set(gente.OBJETOS)
def test_acervo_lugares():
    import salas; pacote.todas(); fora={n for n in salas.AMBIENTES if n.startswith('_') or n in('calcada',)}      # o exemplo e as salas de prova não são acervo
    assert _ids('lugar')==set(salas.AMBIENTES)-fora-{n for n in salas.AMBIENTES if salas.AMBIENTES[n].__module__.split('.')[0] not in('acervo','salas_')}
def test_acervo_objetos():
    M={f'acervo/{n}.py':m for n,m in pacote.todas('lugares','objetos').items() if '/sala_' not in n}; import motor,moveis; M.update({'motor/motor.py':motor,'motor/moveis.py':moveis})      # móvel na base não apareceria na lista; o que as cinco salas aprovadas desenham só para si não é acervo
    for a,m in M.items():
        tem={acervo.codigo(d) for d in acervo.itens() if d['tipo']=='objeto' and d['arquivo']==a and not d['id'].startswith(('mao_','desenho_')) or d['id']=='desenho_em' and d['arquivo']==a}
        assert tem==_moveis(m),a
    for d in acervo.itens():
        if d['tipo']=='objeto' and not d['id'].startswith('mao_'): assert callable(getattr(acervo.modulo(d),acervo.codigo(d))),d
def test_todo_movel_tem_exemplo_que_serve(capsys):
    """O exemplo de cada móvel cabe na função dele, e todo item tem imagem e chamada para copiar."""
    E=pacote.exemplos(); ids={(d['tipo'],d['id']) for d in acervo.itens()}; soltos=[k for t,p in pacote.TIPOS.items() for n in pacote.arquivos(p) for x in pacote._escrito(f'acervo/{p}/{n}.py','EXEMPLOS') for k in [(t,i) for i in x]]
    assert set(soltos)<=ids and len(soltos)==len(set(soltos)); pacote.todas()
    for d in acervo.itens():
        assert acervo.chamada(d),d
        if d['tipo']!='objeto' or d['id'].startswith(('mao_','desenho_')) and d['id']!='desenho_em': continue
        assert (d['tipo'],d['id']) in E,f"{d['id']}: falta o exemplo em EXEMPLOS, ao lado de FICHAS"
        a,k,e=acervo._args(d); inspect.signature(getattr(acervo.modulo(d),acervo.codigo(d))).bind(None,*([None] if e.get('folha') else []),*a,**k)
    assert acervo.main(['exemplo','notebook','quadro'])==0; s=capsys.readouterr().out; assert 'notebook(S, x=0, z=3)' in s and 'cores()' not in s and "quadro(S, x=0, y=1.4, z=4.98, texto='AVISO')" in s
    assert acervo.main(['exemplo','notebook_lista'])==0 and 'from acervo.objetos.casa import cores; cores()' in capsys.readouterr().out
    assert acervo.main(['exemplo','notbook'])==1 and 'Parecidos: notebook' in capsys.readouterr().out
def test_cela_do_que_vai_na_mao_so_tem_o_objeto():
    import gente; f=gente.go.na_mao; d={x['id']:x for x in acervo.itens()}; I=acervo.desenho(d['mao_chave_fenda'],96,90); m=(I!=acervo.CELA).any(-1); l,c=np.where(m)
    assert l.max()-l.min()>60 and c.max()-c.min()<30      # a chave inteira, em pé: com a pessoa junto, a cela enchia
    pele=gente.desenha('zelador','frente','em_pe',0.); assert gente.go.na_mao is f and pele['m'].any()
@pytest.mark.parametrize('formato,tela',[('vertical',(360,560)),('horizontal',(960,540))])
def test_imagem_de_efeito_no_formato_da_pasta(tmp_path,formato,tela):
    """O comando não recebe um video.py: o projeto.json de onde ele roda, ou de uma pasta acima, diz a tela."""
    if formato=='horizontal': (tmp_path/'projeto.json').write_text('{"formato":"horizontal"}')
    d=tmp_path/'provas'; d.mkdir(); r=subprocess.run([sys.executable,'-X','utf8',os.path.join(P,'comandos','imagens.py'),'--pasta',str(tmp_path/'i'),'--item','efeito/moldura_cinema'],cwd=d,env={k:x for k,x in os.environ.items() if k!='PIXELSTUDIO_FORMATO'},capture_output=True,text=True,encoding='utf-8',timeout=60)
    a=json.loads(r.stdout).get('file'); assert a,r.stdout+r.stderr[-1500:]; assert struct.unpack('>II',open(a,'rb').read(24)[16:])==tela
def test_acervo_efeitos():
    import efeitos,cartelas; pacote.todas(); E={acervo.codigo(d) for d in acervo.itens() if d['tipo']=='efeito' and 'codigo' not in d}
    assert E==set(efeitos.EFEITOS); assert _ids('efeito',pref='transicao_')==set(efeitos.TRANSICOES); assert _ids('efeito',pref='moldura_')==set(efeitos.MOLDURAS)
    for n in _ids('efeito',pref='cartela_'): assert callable(getattr(cartelas,n))
def test_acervo_filtros(capsys):
    assert {d['id'] for d in acervo.filtra('personagem','canal_que_nao_existe')}.isdisjoint({'lotus','lotus_b','pixel','atomx','shiva','irisac'})
    assert {'pixel','padeira'}<={d['id'] for d in acervo.filtra('personagem','pixel')} and 'lotus' not in {d['id'] for d in acervo.filtra('personagem','pixel')}
    assert acervo.filtra(busca='PÃO')==acervo.filtra(busca='pao')!=[]
    assert acervo.main(['listar','--tipo','lugar','--busca','padaria'])==0; assert 'padaria_pao' in capsys.readouterr().out
def test_acervo_folha(tmp_path):
    a=tmp_path/'f.png'; assert acervo.main(['folha',str(a),'--tipo','personagem','--canal','livre'])==0 and a.stat().st_size>2000
    with pytest.raises(SystemExit): acervo.main(['folha',str(a),'--tipo','personagem'])                      # não sobrescreve
    with pytest.raises(SystemExit): acervo.folha(os.path.join(P,'folha-de-teste.png'))                       # nem grava no estúdio
    assert not os.path.exists(os.path.join(P,'folha-de-teste.png'))
@pytest.mark.render
def test_acervo_desenha_tudo(tmp_path): assert acervo.folha(str(tmp_path/'tudo.png'))==[]

# novo --------------------------------------------------------------------------------------------------------------------------
def _py(*a,**k): return subprocess.run([sys.executable,'-X','utf8',*map(str,a)],stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',timeout=120,env={**os.environ,'PIXELSTUDIO':P,**k})
@pytest.fixture
def historia(tmp_path): d=tmp_path/'conto'; novo.cria(str(d),'conto','canal-novo'); return d
def test_novo_cria_e_roda(historia):
    assert {a.name for a in historia.iterdir()}=={'contexto.md','roteiro.md','conto.falas.json','reuso.md','ambientes.py','video.py','estudio_perto.py','relatorio.md'}
    for a in historia.iterdir(): assert '{{' not in a.read_text('utf-8')
    r=_py(historia/'video.py','planos'); assert r.returncode==0,r.stderr; assert 'conto-f02' in r.stdout and 'total' in r.stdout
def test_novo_recusa(tmp_path,capsys):
    d=tmp_path/'cheia'; d.mkdir(); (d/'meu.txt').write_text('x'); assert novo.main([str(d),'--nome','a','--canal','b'])==2; assert [a.name for a in d.iterdir()]==['meu.txt']
    for n,c in (('Nome','b'),('a b','b'),('../a','b'),('a','Canal É')): assert novo.main([str(tmp_path/'z'),'--nome',n,'--canal',c])==2
    assert not (tmp_path/'z').exists(); assert novo.main([os.path.join(P,'historia_x'),'--nome','a','--canal','b'])==2 and not os.path.exists(os.path.join(P,'historia_x'))
def test_novo_acha_o_estudio_subindo(tmp_path):
    (tmp_path/'pixelstudio').mkdir(); (tmp_path/'pixelstudio'/'estudio.py').write_text(''); d=tmp_path/'artifacts'/'h'; novo.cria(str(d),'h','c')
    r=_py('-c','import sys; sys.path.insert(0,sys.argv[1]); import estudio_perto; print(estudio_perto.PIXELSTUDIO)',d,PIXELSTUDIO=''); assert os.path.samefile(r.stdout.strip(),tmp_path/'pixelstudio'),r.stderr
def test_modelos_tabelas():
    c=open(os.path.join(P,'modelos','contexto.md'),encoding='utf-8').read(); fim=c[c.index('## Aprovações'):]
    assert '| Portão | Data | Pergunta | Resposta literal do usuário |' in fim and re.findall(r'^\| (roteiro|visual|vídeo mudo|vídeo final) \|',fim,re.M)==['roteiro','visual','vídeo mudo','vídeo final']
    assert '| item | escolha (usar, adaptar, fazer novo) | id no acervo | motivo | trabalho (pequeno, médio, grande) |' in open(os.path.join(P,'modelos','reuso.md'),encoding='utf-8').read()
def test_vistas_de_uma_pessoa(tmp_path):
    a=tmp_path/'zelador.png'; assert acervo.main(['vistas','zelador',str(a)])==0 and a.stat().st_size>5000
    with pytest.raises(SystemExit,match='já existe'): acervo.main(['vistas','zelador',str(a)])
    with pytest.raises(SystemExit,match='--de'): acervo.main(['vistas','ninguem',str(tmp_path/'b.png')])
    (tmp_path/'meus.py').write_text("import gente,rosto\ngente.ELENCO['copia_t']=dict(gente.ELENCO['zelador'],cabeca='zelador')\n",'utf-8')
    try: assert acervo.main(['vistas','copia_t',str(tmp_path/'c.png'),'--de',str(tmp_path/'meus.py')])==0
    finally: import gente; gente.ELENCO.pop('copia_t',None)
@pytest.mark.render
def test_novo_quadros(historia): r=_py(historia/'video.py','quadros','procs=2'); assert r.returncode==0,r.stderr; assert (historia/'conto-quadros.png').stat().st_size>5000

# do roteiro ao rascunho ----------------------------------------------------------------------------------------------------------
def _roteiro(d):
    """Preenche as tabelas do modelo como um roteirista faria: nomes de gente, expressão em palavras, «(segue)» e uma pessoa que ainda não existe."""
    a=d/'roteiro.md'; t=a.read_text('utf-8')
    for x,y in (('| | | canal, apoio ou cliente | silhueta, duas cores, jeito |','| Seu Zeca | `zelador` | apoio | colete |\n| Rosa | `florista` | apoio | avental |\n| Faroleiro | NOVO | apoio | barba |'),
        ('| | | | |\n\n## Planos','| Seu Zeca | dorme na cama | 1 | `deitado` |\n| Rosa | entrega a flor | 3 | NOVA |\n\n## Planos'),
        ('| 1 | 0,0 | | | | | · | | · | | |','| 1 | 0,0 | 3,0 | `conto_sala` | aberto | Seu Zeca dorme | · | cansado | Terça, 6h | vento | iris |\n| 2 | 3,0 | 2 | Cozinha | close em Rosa | | conto-f01 | Rosa: preocupado | · | | corte |\n| 3 | 5,0 | 3 | Cozinha | médio | Rosa e Seu Zeca conversam | f01 (segue), f02 | Rosa: feliz; Seu Zeca: bravo | · | chaleira | |\n| 4 | 8,0 | 2 | Cozinha | aberto | Faroleiro acena | conto-f03 | | · | | |'),
        ('| `conto-f01` | | | | |','| `conto-f01` | Rosa | Você esqueceu a luz acesa de novo. | 2,4 | bronca |\n| `conto-f02` | Seu Zeca | Foi de propósito! | 1,2 | |\n| `conto-f03` | narrador | E o navio voltou. | 1,4 | calma |')):
        assert t.count(x)==1,x; t=t.replace(x,y)
    a.write_text(t,'utf-8')
def test_esqueleto_escreve_um_plano_por_linha_e_ele_roda(historia,capsys):
    _roteiro(historia); antes={a.name:a.read_bytes() for a in historia.iterdir()}
    assert esqueleto.main([str(historia),'--falas'])==0; s=capsys.readouterr().out; assert 'Faroleiro: personagem que ainda não existe' in s and "lugar 'Cozinha' sem id" in s and 'entrega a flor' in s
    c=(historia/'video-do-roteiro.py').read_text('utf-8'); assert c.count('\nv.plano(')==4 and "acao='deitado',vista=" in c and "Close('florista',expressao='preocupado')" in c and "falas=['conto-f01#2/2', 'conto-f02']" in c and "entra='iris'" in c and "Texto('Terça, 6h')" in c
    assert "Ator('zelador',pos=(-0.35,3.4),expressao='bravo')" in c and "Ator('florista',pos=(0.35,3.4),expressao='feliz')" in c
    F=json.loads((historia/'conto.falas-v2.json').read_text('utf-8')); assert [(f['id'],f['quem']) for f in F]==[('conto-f01','florista'),('conto-f02','zelador'),('conto-f03','narrador')]
    assert {k:(historia/k).read_bytes() for k in antes}==antes      # nada que já existia mudou
    r=_py(historia/'video-do-roteiro.py','planos'); assert r.returncode==0,r.stderr; assert 'p4' in r.stdout and 'conto-f03' in r.stdout
    assert esqueleto.main([str(historia)])==2 and 'já existe' in capsys.readouterr().err
def test_esqueleto_importa_quem_so_existe_no_proprio_arquivo(historia,capsys):
    """Personagem sem esqueleto de gente: o rascunho traz o import, sem o qual o vídeo não o conhece."""
    _roteiro(historia); a=historia/'roteiro.md'; a.write_text(a.read_text('utf-8').replace('`florista`','`cygana`'),'utf-8'); assert esqueleto.main([str(historia),'--falas'])==0
    c=(historia/'video-do-roteiro.py').read_text('utf-8'); assert 'cygana' in c.split('v=')[0] and "Close('cygana'" in c and "Ator('cygana'" in c
    r=_py(historia/'video-do-roteiro.py','planos'); assert r.returncode==0,r.stderr
def test_esqueleto_recusa_roteiro_torto(historia,capsys):
    assert esqueleto.main([str(historia)])==2 and 'está vazia' in capsys.readouterr().err; _roteiro(historia); a=historia/'roteiro.md'; t=a.read_text('utf-8')
    a.write_text(t.replace('conto-f03 | | ·','conto-f09 | | ·'),'utf-8'); assert esqueleto.main([str(historia)])==2 and 'conto-f09' in capsys.readouterr().err
    a.write_text(t.replace('Faroleiro acena | conto-f03','Faroleiro acena | conto-f01'),'utf-8'); assert esqueleto.main([str(historia)])==0      # a mesma fala em três planos seguidos
    capsys.readouterr(); a.write_text(t.replace('conversam | f01 (segue), f02','conversam | f02').replace('Faroleiro acena | conto-f03','Faroleiro acena | conto-f01'),'utf-8'); assert esqueleto.main([str(historia),'--saida','b.py'])==2 and 'planos separados' in capsys.readouterr().err
    assert esqueleto.main([str(historia),'--saida','../fora.py'])==2 and not (historia/'b.py').exists()

# voz ---------------------------------------------------------------------------------------------------------------------------
R=48000
def tom(s,f,a=.3): return a*np.sin(2*np.pi*f*np.arange(int(s*R))/R)
def nada(s): return np.zeros(int(s*R))
def grava(a,x):
    with wave.open(str(a),'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes())
def forca(x,f,a,b):
    """Amplitude da frequência f entre a e b segundos."""
    x=x[int(a*R):int(b*R),0]; return 2*abs(np.mean(x*np.exp(-2j*np.pi*f*np.arange(len(x))/R)))
def test_medir_nova_versao(tmp_path,capsys):
    v,a=tmp_path/'v',tmp_path/'a'; v.mkdir(); a.mkdir(); F=[dict(id='c-f01',quem='x',texto='um dois',dur_estimada_s=1.),dict(id='c-f02',quem='x',texto='três',dur_estimada_s=1.)]; velho=json.dumps(F); (v/'c.falas.json').write_text(velho)
    grava(a/'c-f01.wav',np.r_[nada(.5),tom(1.5,220),nada(.8)]); (a/'c-f01.palavras.json').write_text('[[0.5,1.0],[1.1,2.0]]')
    assert voz.main(['medir',str(v),str(a)])==0; s=capsys.readouterr().out; assert 'SEM ÁUDIO' in s and 'c-f02' in s
    assert (v/'c.falas.json').read_text()==velho; N=json.loads((v/'c.falas-v2.json').read_text('utf-8')); assert 1.5<=N[0]['dur_s']<=1.65 and 'dur_s' not in N[1]
    p=N[0]['palavras']; assert abs(p[0][0]-.03)<.03 and p[1][1]<=N[0]['dur_s'] and abs((p[1][0]-p[0][0])-.6)<.01
    voz.medir(str(v),str(a)); assert not (v/'c.falas-v3.json').exists()                                        # nada mudou
    grava(a/'c-f01.wav',tom(2.,220)); (a/'c-f01.palavras.json').unlink(); voz.medir(str(v),str(a)); N=json.loads((v/'c.falas-v3.json').read_text('utf-8')); assert 'palavras' not in N[0]      # tempo velho não vale para áudio novo
    assert voz.falas_atual(str(v),'c').endswith('c.falas-v3.json')
def bloco(tmp_path,W=None):
    """Duas falas de `a` num áudio só, a segunda mais alta, e o que o Whisper teria ouvido; `b` fala no meio do roteiro."""
    (tmp_path/'c.falas.json').write_text(json.dumps([dict(id='c-f01',quem='a',texto='Um, dois!'),dict(id='c-f02',quem='b',texto='nada'),dict(id='c-f03',quem='a',texto='Três')]),encoding='utf-8')
    grava(tmp_path/'a.wav',np.r_[nada(.4),tom(.4,200,.1),nada(.1),tom(.5,200,.1),nada(.6),tom(.6,300,.4),nada(.5)]); (tmp_path/'w.json').write_text(json.dumps(W or [['um',-.1,.8],['Dois,',.9,1.3],['tres.',1.8,2.5]]))
    return ['cortar',str(tmp_path),str(tmp_path/'a.wav'),str(tmp_path/'w.json')]
def test_cortar_um_bloco(tmp_path,capsys):
    c=bloco(tmp_path); s=tmp_path/'s'; assert voz.main(c+['a',str(s)])==0 and sorted(os.listdir(s))==['c-f01.palavras.json','c-f01.wav','c-f03.palavras.json','c-f03.wav']
    x,y=voz.le_som(str(s/'c-f01.wav')),voz.le_som(str(s/'c-f03.wav')); assert 1.<=len(x)/R<=1.2 and .6<=len(y)/R<=.8 and forca(x,300,.1,.9)<.01<forca(x,200,.1,.4)
    assert 3.5<forca(y,300,.2,.5)/forca(x,200,.15,.35)<4.5      # um volume para o bloco: a segunda continua mais alta
    p=json.loads((s/'c-f01.palavras.json').read_text()); assert len(p)==2 and p[0][0]<.08 and abs(p[1][1]-1.05)<.08      # as pontas vão para a borda do som, e não para onde o Whisper disse
    assert voz.main(['medir',str(tmp_path),str(s)])==0 and len(json.loads((tmp_path/'c.falas-v2.json').read_text('utf-8'))[0]['palavras'])==2
    assert voz.main(c+['a',str(s)])==2 and voz.main(c+['z',str(tmp_path/'t')])==2 and 'há a, b' in capsys.readouterr().err
@pytest.mark.parametrize('W,diz',[([['um',.4,.8],['doze',.9,1.3],['tres',1.8,2.5]],'não bate'),([['um',.4,.8],['dois',.9,1.3]],'não bate'),([['um',.4,.8],['dois',.3,1.3],['tres',1.8,2.5]],'fora de ordem'),([['um',.4]],'precisa ser'),([['um',.4,.8],['dois',.9,1.3],['tres',9.,9.5]],'fim do áudio')])
def test_cortar_recusa_o_que_nao_bate(tmp_path,capsys,W,diz): assert voz.main(bloco(tmp_path,W)+['a',str(tmp_path/'s')])==2 and diz in capsys.readouterr().err and not (tmp_path/'s').exists()
def test_robo(tmp_path):
    """A dose vai do nada ao quase só robô; tamanho e força ficam. A voz sintética sobe e desce, e a do robô fica numa nota só."""
    from som.robo import robo,altura
    t=np.arange(R)/R; f=np.cumsum(150+30*np.sin(2*np.pi*1.5*t))/R; x=sum(np.sin(2*np.pi*f*k)/k for k in range(1,9))*.15; r=lambda y:float(np.sqrt((y**2).mean()))
    assert np.array_equal(robo(x,0),x) and 120<altura(x)<185; Y=[robo(x,d) for d in (.25,.45,1.)]
    assert all(len(y)==len(x) and abs(r(y)/r(x)-1)<1e-6 for y in Y) and r(Y[0]-x)<r(Y[1]-x)<r(Y[2]-x)
    grava(tmp_path/'x.wav',x); a=str(tmp_path/'y.wav'); c=['robo',str(tmp_path/'x.wav'),a,'--dose']; assert voz.main(c+['0.25'])==0 and len(voz.le_som(a))==len(x) and voz.main(c+['0.25'])==2
    assert voz.main(c[:2]+[str(tmp_path/'z.wav'),'--dose','2'])==2 and not (tmp_path/'z.wav').exists()
@pytest.mark.parametrize('p',['[[0,1]]','[[0.5,0.2],[1,2]]','[[1,2],[0.1,0.5]]','[["a",1],[1,2]]','[[0,1],[1,99]]','{}'])
def test_medir_recusa_palavras_tortas(tmp_path,p):
    (tmp_path/'c.falas.json').write_text(json.dumps([dict(id='c-f01',texto='um dois')])); grava(tmp_path/'c-f01.wav',tom(2.,220)); (tmp_path/'c-f01.palavras.json').write_text(p)
    assert voz.main(['medir',str(tmp_path),str(tmp_path)])==2 and not (tmp_path/'c.falas-v2.json').exists()
@pytest.mark.parametrize('formato',['vertical','horizontal'])
def test_medir_diz_quanto_cresce(historia,tmp_path,capsys,monkeypatch,formato):
    (historia/'projeto.json').write_text(json.dumps(dict(formato=formato))); monkeypatch.delenv('PIXELSTUDIO_FORMATO',raising=False); monkeypatch.setenv('PIXELSTUDIO',P); a=tmp_path/'a'; a.mkdir(); grava(a/'conto-f01.wav',np.r_[nada(.3),tom(2.2,220)]); assert voz.main(['medir',str(historia),str(a)])==0; s=capsys.readouterr().out; assert re.search(r'o vídeo cresce [01],\d\d s: de 6,\d\d para 7,\d\d s',s),s
@pytest.fixture
def pronto(tmp_path):
    """Um mp4 mudo de 8 s, os tempos de duas falas e os áudios delas."""
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc=s=108x192:r=30:d=8','-c:v','libx264','-pix_fmt','yuv420p',str(tmp_path/'v.mp4')],check=True,stdin=subprocess.DEVNULL)
    a=tmp_path/'a'; a.mkdir(); grava(a/'c-f01.wav',np.r_[nada(.5),tom(1.5,400),nada(.5)]); grava(a/'c-f02.wav',np.r_[nada(.2),tom(1.,700)]); d=[voz.util(voz.le_som(str(a/f'c-f0{i}.wav'))) for i in (1,2)]
    (tmp_path/'t.json').write_text(json.dumps(dict(video='c',dur=8.,falas=[dict(id=f'c-f0{i+1}',quem='x',texto='x',ini=[1.,5.][i],dur=(q[1]-q[0])/R) for i,q in enumerate(d)],planos=[dict(plano=1,ini=0.,dur=4.),dict(plano=2,ini=4.,dur=4.)]))); grava(tmp_path/'m.wav',tom(3.,150)); grava(tmp_path/'e.wav',tom(.2,2000)); return tmp_path
def _md5(a): return subprocess.run(['ffmpeg','-v','error','-i',str(a),'-map','0:v','-c','copy','-f','md5','-'],capture_output=True,stdin=subprocess.DEVNULL,check=True).stdout
def test_mixar(pronto):
    d=pronto; (d/'l.json').write_text(json.dumps([dict(arquivo='e.wav',plano=2,em=3.5),dict(trilha_some=[3.6,4.4])])); s=d/'s.mp4'
    assert voz.mixar(str(d/'v.mp4'),str(d/'t.json'),str(d/'a'),str(s),str(d/'m.wav'),efeitos=str(d/'l.json'))==['a trilha tem 3,00 s e foi repetida para cobrir o vídeo']
    assert _md5(s)==_md5(d/'v.mp4'); i,p=voz.volume(str(s)); assert abs(i+14)<1 and p<=-1
    x=voz.le_som(str(s),2); assert abs(len(x)/R-8)<.06
    assert forca(x,400,1.2,2.3)>20*forca(x,400,.1,.9) and forca(x,700,5.2,5.9)>20*forca(x,700,3,4.8) and forca(x,2000,7.5,7.7)>20*forca(x,2000,6.5,7.3)
    livre,baixa,some=[forca(x,150,*q) for q in ((3.1,3.3),(1.3,2.3),(3.8,4.2))]; assert 3<livre/baixa<5.5 and some<livre*.03      # 12 dB embaixo da voz
    assert [a.name for a in d.glob('*.parcial*')]==[]
def test_mixar_ajusta_uma_fala_e_nao_mexe_no_sussurro(pronto):
    d=pronto; T=json.loads((d/'t.json').read_text()); f=T['falas']; f[0].update(ini=.5,dur=1.); f[1]['ini']=2.; f.append(dict(f[1],id='c-f03',ini=4.)); f.append(dict(f[1],id='c-f04',ini=6.)); T['falas']=f; (d/'t.json').write_text(json.dumps(T))
    for i,(hz,a) in enumerate(((400,.3),(700,.3),(900,.03),(1100,.15)),1): grava(d/'a'/f'c-f0{i}.wav',tom(1.,hz,a))      # a 3 é o sussurro, 20 dB abaixo
    def mede(nome,*L):
        (d/'l.json').write_text(json.dumps(L)); r=voz.mixar(str(d/'v.mp4'),str(d/'t.json'),str(d/'a'),str(d/nome),efeitos=str(d/'l.json')); x=voz.le_som(str(d/nome),2); return r,[20*np.log10(forca(x,hz,t+.2,t+.8)) for hz,t in ((400,.5),(700,2.),(900,4.),(1100,6.))]
    r,a=mede('a.mp4'); assert abs(a[0]-a[2]-20)<1 and abs(a[0]-a[3]-6)<1      # sai como foi gravado
    s=[x for x in r if 'c-f03' in x]; assert len(s)==1 and 'sussurro' in s[0] and '{"fala": "c-f03", "volume_db": ' in s[0]
    r,b=mede('b.mp4',dict(fala='c-f04',volume_db=6)); assert abs(b[0]-b[3])<1 and abs(b[0]-b[2]-20)<1 and abs(b[0]-b[1])<1      # só a fala pedida sobe
    for ruim in (dict(fala='c-f09',volume_db=1),dict(fala='c-f01'),dict(fala='c-f01',volume_db='alto'),dict(fala='c-f01',volume_db=1,em=2)):
        with pytest.raises(voz.Erro,match='fala'): mede('c.mp4',ruim)
    with pytest.raises(voz.Erro,match='dois ajustes'): mede('c.mp4',dict(fala='c-f01',volume_db=1),dict(fala='c-f01',volume_db=2))
def test_mixar_cama(pronto,capsys):
    """Música e efeitos feitos um para o outro mantêm a relação entre eles; som do acervo entra pelo nome; `-` é vídeo sem voz."""
    d=pronto; grava(d/'m8.wav',tom(8.,150)); grava(d/'e1.wav',tom(.8,2000)); (d/'l.json').write_text(json.dumps([dict(arquivo='e1.wav',plano=1,em=.05,volume_db=-6,cede_db=6),dict(arquivo='e1.wav',plano=2,em=3.,volume_db=-6),dict(som='grilo:1',plano=2,em=2.4),dict(silencio=dict(plano=1),menos=['e1.wav'])]))
    base=lambda voz_,s:['mixar',str(d/'v.mp4'),str(d/'t.json'),voz_,str(d/s),'--trilha',str(d/'m8.wav'),'--efeitos',str(d/'l.json'),'--cama']
    assert voz.main(base(str(d/'a'),'c.mp4'))==0 and voz.main(base('-','n.mp4'))==0; assert '0 falas' in capsys.readouterr().out
    for s in ('c.mp4','n.mp4'):
        x=voz.le_som(str(d/s),2); r=forca(x,2000,7.1,7.7)/forca(x,150,7.1,7.7); assert forca(x,150,.2,.8)<.01*forca(x,150,7.1,7.7)      # o plano 1 calou a música
        if s=='c.mp4': razao=r; baixa=20*np.log10(forca(x,150,7.1,7.7)/forca(x,150,5.3,5.8)); assert abs(baixa-10)<.6
    assert abs(razao/r-1)<.03
    (d/'l.json').write_text('[{"som":"grylo","plano":1,"em":0}]'); assert voz.main(base('-','z.mp4'))==2 and 'grilo' in capsys.readouterr().err and not (d/'z.mp4').exists()
    assert voz.main(['mixar',str(d/'v.mp4'),str(d/'t.json'),'-',str(d/'z.mp4'),'--cama'])==2
def test_mixar_recusa(pronto,capsys):
    d=pronto; base=['mixar',str(d/'v.mp4'),str(d/'t.json'),str(d/'a')]; s=d/'s.mp4'; s.write_bytes(b'meu'); assert voz.main(base+[str(s)])==2 and s.read_bytes()==b'meu'
    (d/'l.json').write_text('[{"arquivo":"../sumiu.wav","em":1}]'); assert voz.main(base+[str(d/'n.mp4'),'--efeitos',str(d/'l.json')])==2
    (d/'a'/'c-f02.wav').unlink(); assert voz.main(base+[str(d/'n.mp4')])==2; assert 'c-f02' in capsys.readouterr().err; assert not (d/'n.mp4').exists()

# privacidade ---------------------------------------------------------------------------------------------------------------------
def test_sem_caminho_de_usuario():
    A=[os.path.join(P,x) for x in ('pecas.py','salas.py')]+[os.path.join(d,a) for s in ('comandos','modelos','acervo','som') for d,_,L in os.walk(os.path.join(P,s)) for a in L if a.endswith(('.py','.md','.json'))]
    for a in A: t=open(a,encoding='utf-8').read(); assert not re.search(r'\b[A-Za-z]:[\\/](?![\\/])|[\\/]Users[\\/]|/home/|OneDrive|artifacts/melhorias',t),a
if __name__=='__main__' and sys.argv[1:]==['grava']:
    a=json.load(open(FICHAS,encoding='utf-8')) if os.path.exists(FICHAS) else {}; b=_hashes(); mudou=[k for k in a if b.get(k)!=a[k]]
    if mudou: raise SystemExit(f'mudou ou sumiu, e não gravo por cima: {mudou}')
    with open(FICHAS,'w',encoding='utf-8',newline='\n') as f: json.dump(b,f,ensure_ascii=False,indent=0,sort_keys=True); f.write('\n')
    print(len(a),'->',len(b))
