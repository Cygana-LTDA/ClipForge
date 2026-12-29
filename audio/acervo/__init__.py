"""O que já existe de som para reusar: efeitos (sons/) e músicas (musicas/), um arquivo por assunto, com o som e a ficha dele (FICHAS) juntos.
Arquivo novo entra sozinho em `python -m audio listar`, na biblioteca e nos testes: não há índice para editar."""
import os,copy,importlib
TIPOS={'som':'sons','musica':'musicas'}      # tipo do item -> pasta
_A=os.path.dirname(os.path.abspath(__file__))
def fichas():
    """Todas as fichas, por tipo e arquivo, novas a cada chamada: quem recebe pode mudar as suas."""
    R=[]
    for tipo,pasta in TIPOS.items():
        for n in sorted(f[:-3] for f in os.listdir(os.path.join(_A,pasta)) if f.endswith('.py') and f!='__init__.py'):
            R+=[{'id':d['id'],'tipo':tipo,**copy.deepcopy(d),'arquivo':f'acervo/{pasta}/{n}.py'} for d in arquivo(f'{pasta}/{n}').FICHAS]
    return R
def arquivo(nome):
    """O módulo de um arquivo daqui: 'sons/hd', 'musicas/cygana_assalto'."""
    return importlib.import_module('audio.acervo.'+nome.replace('/','.'))
def modulo(d):
    """O módulo em que o item mora. `arquivo`, na ficha, conta da pasta audio/."""
    return arquivo(d['arquivo'][len('acervo/'):-len('.py')])
def incompleta(d):
    """O que falta na ficha de uma música. Quem escolhe não ouve: sem isto ela não entra no acervo. `medido` é conferido contra a partitura em audio/tests/test_sons.py."""
    texto=lambda x:isinstance(x,str) and bool(x.strip()); lista=lambda x:isinstance(x,list) and bool(x) and all(map(texto,x)); q,r,m=[d.get(k) if isinstance(d.get(k),dict) else {} for k in ('descricao','reuso','medido')]; e=q.get('energia') if isinstance(q.get('energia'),dict) else {}; T=q.get('trechos')
    return [n for n,ok in [('direitos',texto(d.get('direitos'))),('descricao.de',texto(q.get('de'))),*((f'descricao.{k}',lista(q.get(k))) for k in ('genero','clima','serve_para','evita')),('descricao.energia',e.get('nivel') in ('baixa','média','alta') and texto(e.get('muda'))),
        ('descricao.trechos',isinstance(T,list) and bool(T) and all(isinstance(t,dict) and set(t)=={'id','ouve','sensacao','cena'} and all(map(texto,t.values())) for t in T)),
        *((f'reuso.{k}',texto(r.get(k))) for k in ('tema','como','ressalva')),('reuso.conferido_s',isinstance(r.get('conferido_s'),list) and len(r['conferido_s'])==2),('reuso.volta',isinstance(r.get('volta'),bool)),
        *((f'medido.{k}',bool(m.get(k))) for k in ('duracao_s','volume_lufs','tom','bpm','instrumentos','trechos','presa_a','tema_de_20s'))] if not ok]
