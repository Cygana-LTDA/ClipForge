"""O formato da tela deste processo e as medidas dela: vertical (180x320, ampliado 6 vezes) ou horizontal (480x270, ampliado 4 vezes). É o único lugar que as sabe;
os números vêm de formats/formats.json, que os outros módulos do ClipForge também usam.

    import formato
    formato.W, formato.H, formato.ZOOM        a grade do desenho e a ampliação do vídeo final
    formato.HORIZONTAL, formato.NOME          True ou False; 'vertical' ou 'horizontal'
    formato.CX, formato.CY                    o centro da tela
    formato.TEXTO, formato.LEGENDA            Area em pixels da grade: x0, y0, x1, y1 (onde acaba), larg, alt, cx, cy
    formato.escolhe(79, 240)                  o primeiro valor na vertical, o segundo na horizontal

Quem diz o formato é o projeto.json da pasta da história: {"formato": "horizontal"}. Sem ele é vertical. Um processo tem um formato só, decidido aqui, na primeira importação,
porque o motor e o acervo copiam W e H quando são importados: os processos que desenham recebem o mesmo pela variável PIXELSTUDIO_FORMATO.

O que ainda não tem arranjo na tela deitada está em FALTA, com o que fazer enquanto isso. Quem fizer o arranjo apaga a linha: o estúdio para de recusar."""
import os,sys,json,contextlib
from collections import namedtuple
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))      # a raiz do repositório, por último: arquivo da história ou do estúdio com o mesmo nome ganha
import formats
VARIAVEL,ARQUIVO='PIXELSTUDIO_FORMATO','projeto.json'
_COMANDOS=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'comandos')
class FormatoErrado(ValueError): pass      # escolha inválida, troca ou mistura de formatos
class SemArranjo(ValueError): pass         # o que ainda não existe na tela deitada

# a escolha -----------------------------------------------------------------------------------------------------------------
def _le(a):
    try:
        with open(a,encoding='utf-8-sig') as f: d=json.load(f)      # o PowerShell grava BOM
    except ValueError as e: raise FormatoErrado(f'{a}: não é um JSON que eu consiga ler ({e})') from None
    if not isinstance(d,dict): raise FormatoErrado(f'{a}: esperava {{"formato": "horizontal"}}')
    try: return formats.get(d.get('formato')).name
    except ValueError as e: raise FormatoErrado(f'{a}: {e}') from None
def do_projeto(pasta):
    """(formato, arquivo) que vale para a pasta: o projeto.json dela ou da mais próxima acima, porque uma história tem subpastas. (None, None) se não há: é vertical."""
    d=os.path.abspath(pasta)
    while True:
        a=os.path.join(d,ARQUIVO)
        if os.path.isfile(a): return _le(a),a
        if os.path.dirname(d)==d: return None,None
        d=os.path.dirname(d)
def _deste_processo():
    n=os.environ.get(VARIAVEL)
    if n:
        try: return formats.get(n)
        except ValueError as e: raise FormatoErrado(f'{VARIAVEL}: {e}') from None
    L=getattr(sys,'argv',None) or ['']; a=L[0]      # e não o módulo principal: num processo filho do Windows ele ainda não foi carregado, mas sys.argv já é o do pai
    if len(L)>1 and L[1].endswith('.py') and os.path.normcase(os.path.dirname(os.path.abspath(a)))==os.path.normcase(_COMANDOS): a=L[1]      # comandos/folha.py historia/video.py
    return formats.get(do_projeto(os.path.dirname(os.path.abspath(a)))[0] if a and os.path.isfile(a) else None)
FORMATO=_deste_processo(); NOME=FORMATO.name; HORIZONTAL=NOME=='horizontal'
@contextlib.contextmanager
def para_os_filhos():
    """Enquanto dura, os processos criados herdam o formato deste. Depois a variável volta ao que era: quem abrir outra história a partir daqui não leva o formato errado."""
    antes=os.environ.get(VARIAVEL); os.environ[VARIAVEL]=NOME
    try: yield
    finally:
        if antes is None: os.environ.pop(VARIAVEL,None)
        else: os.environ[VARIAVEL]=antes

# as medidas ----------------------------------------------------------------------------------------------------------------
class Area(namedtuple('Area','x0 y0 x1 y1')):
    """Um retângulo da grade do desenho; x1 e y1 são onde ele acaba."""
    __slots__=()
    larg=property(lambda s:s.x1-s.x0); alt=property(lambda s:s.y1-s.y0); cx=property(lambda s:(s.x0+s.x1)//2); cy=property(lambda s:(s.y0+s.y1)//2)
W,H,ZOOM=FORMATO.pixel_grid.width,FORMATO.pixel_grid.height,FORMATO.pixel_grid.scale; CX,CY=W//2,H//2
def _area(r,vertical): return Area(*(q//ZOOM for q in (r.left,r.top,r.right,r.bottom))) if r else Area(*vertical)
TEXTO=_area(FORMATO.text_area,(15,26,165,265))         # na vertical formats/ não as traz (cada módulo tem a sua): são as que o estúdio sempre usou
LEGENDA=_area(FORMATO.caption_area,(10,26,146,265))
_g=formats.get().pixel_grid; ORIGINAL=(_g.width,_g.height)      # a tela em que as salas foram desenhadas: as texturas se ancoram no que ela via, também na horizontal
PREVIA=(3,4) if not HORIZONTAL else (2,3)      # menor ampliação da prévia e a de sempre: 720x1280 ou 1440x810
def escolhe(vertical,horizontal): return horizontal if HORIZONTAL else vertical

# o que a tela deitada ainda não tem ----------------------------------------------------------------------------------------
# {o que é: o que fazer até lá}. Em efeito e transição, um valor (parâmetro) diz que só falta o padrão: com o parâmetro dito, vale.
FALTA={
 # letra, close, cartões e tela dividida (estudio.py, motor/efeitos.py, motor/cartelas.py)
 'legenda':'use legenda=False no plano','texto':'tire textos=','balão':'tire baloes=','close':'use Ator com a câmera perto','tela dividida':'faça um plano por quadro','cartão final':'termine num plano comum','Sobre sem pos':'diga pos=(coluna, linha)',
 # câmera (motor/salas_.py e acervo/lugares)
 'mira sem na_tela':'diga na_tela=(coluna, linha) na câmera',
}
# efeitos de tela, transições, molduras e desenhos prontos (acervo/efeitos e acervo/objetos/na_tela.py): os números deles são os da tela em pé
FALTA_EFEITO={'chuva':'','respingo':'','particulas':'','confete':'','linhas':'','vidro_molhado':'','vento':'','sol':'','escuro':'em','sombra_de_cima':'em','facho':'para'}
FALTA_TRANSICAO={'iris':'em','porta':'','pisca':''}
FALTA_MOLDURA={'faixa','faixa_fecha'}
FALTA_DESENHO={('acervo.objetos.na_tela','aviao_alto'),('acervo.objetos.na_tela','aviao'),('acervo.objetos.na_tela','chamada'),('acervo.efeitos.pisca','palpebras')}
def so_vertical(o_que,faca=''):
    """Recusa, na horizontal, o que só existe na vertical."""
    if HORIZONTAL: raise SemArranjo(f'{o_que}: ainda não há arranjo para a tela horizontal ({W}x{H})'+(f'; {faca}' if faca else ''))
def precisa(o_que):
    """Recusa o que ainda está em FALTA."""
    if o_que in FALTA: so_vertical(o_que,FALTA[o_que])
def _falta_no_plano(p):
    R=[]; diz=lambda q,n='':R.append(f'{n or q} ({FALTA[q]})') if q in FALTA else None
    if p.falas and p.legenda is not False: diz('legenda')
    for q,tem in (('texto',p.textos),('balão',p.baloes),('close',p.close),('tela dividida',p.quadros)): tem and diz(q)
    c=p.camera if isinstance(p.camera,dict) else {}
    if c.get('mira') is not None and 'na_tela' not in c: diz('mira sem na_tela')
    for o in p.sobre:
        f=(getattr(o.fazer,'__module__',''),getattr(o.fazer,'__qualname__','').split('.')[0])
        if f in FALTA_DESENHO: R.append(f'desenho {f[1]!r} (tire de sobre=)')
        elif o.pos==(90,140): diz('Sobre sem pos')      # o padrão da tela em pé
    for f in p.efeitos:
        k=FALTA_EFEITO.get(f.tipo)
        if k=='' or k and f.k.get(k) is None and getattr(f,k,None) is None: R.append(f'efeito {f.tipo!r} ('+(f'diga {k}=' if k else 'tire de efeitos=')+')')
    if p.entra:
        k=FALTA_TRANSICAO.get(p.entra[0])
        if k=='' or k and k not in (p.entra[2] if len(p.entra)>2 else {}): R.append(f'transição {p.entra[0]!r} ('+(f'diga {k}=' if k else 'use outra')+')')
    if p.moldura in FALTA_MOLDURA: R.append(f'moldura {p.moldura!r} (tire moldura=)')
    return R
def confere_plano(p):
    """Recusa o plano que usa algo ainda sem arranjo na horizontal, e diz tudo de uma vez."""
    R=_falta_no_plano(p) if HORIZONTAL else []
    if R: raise SemArranjo(f'{"plano %d"%(p.i+1) if getattr(p,"i",None) is not None else "este plano"}: ainda não há arranjo para a tela horizontal ({W}x{H}): {"; ".join(R)}')

# uma história tem um formato só ----------------------------------------------------------------------------------------------
CACHE=escolhe('cache','cache-horizontal')      # separado: desenhos de tamanhos diferentes nunca se misturam
def _ja_feito(pasta):
    """Um arquivo do outro formato que esta história já produziu, ou None."""
    d=os.path.join(pasta,escolhe('cache-horizontal','cache'))
    for r,_,F in os.walk(d) if os.path.isdir(d) else ():
        for f in F:
            if f.endswith('.npz'): return os.path.join(r,f)
    for f in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else ():
        if f.endswith('-tempos.json'):
            try:
                with open(os.path.join(pasta,f),encoding='utf-8') as q: t=json.load(q)
            except (OSError,ValueError): continue      # não é o arquivo de tempos do estúdio
            if isinstance(t,dict) and 'planos' in t and t.get('formato','vertical')!=NOME: return os.path.join(pasta,f)
def confere(*pastas):
    """Recusa a história de outro formato: a que este processo não pode desenhar, a que mistura dois e a que já tem desenhos ou vídeo no outro."""
    L=[(p,*do_projeto(p)) for p in dict.fromkeys(map(os.path.abspath,pastas))]; ditos={n or 'vertical':a or f'{p} (sem {ARQUIVO})' for p,n,a in L}
    if len(ditos)>1: raise FormatoErrado('peças de formatos diferentes no mesmo vídeo: '+' e '.join(f'{a} é {n}' for n,a in ditos.items())+'. Uma história tem um formato só')
    n,a=next(iter(ditos.items()))
    if n!=NOME: raise FormatoErrado(f'esta história é {n}, por {a}, e este processo abriu o estúdio na {NOME}. Uma história por processo: rode python video.py na pasta dela, ou ponha {VARIAVEL}={n} antes de importar o estúdio')
    for p,*_ in L:
        f=_ja_feito(p)
        if f: raise FormatoErrado(f'esta história já foi feita na {escolhe("horizontal","vertical")} ({f}) e o formato não muda depois que ela existe. Devolva o {ARQUIVO} como estava; para a versão {NOME}, abra outra pasta: python comandos/novo.py <pasta> --nome <nome> --canal <canal> --formato {NOME}')
