"""O que já existe de som para reusar: efeitos e músicas, pelas fichas de audio/acervo/.
  python -m audio listar [--tipo som|musica] [--canal C] [--busca PALAVRAS] [--novos [REF]]
  python -m audio ficha ID...              tudo o que se sabe do item; numa música, leia antes de escolher: que música é, para que cena, trecho por trecho
  python -m audio exemplo ID...            uma chamada que funciona, para copiar
  python -m audio json <saida.json>        a lista inteira num arquivo, para outro programa ler
C: o dono (lotus, pixel...) ou livre; --canal mostra o que é dele e o que é livre, e «só livre» é --canal livre.
--novos mostra só o que não estava no acervo da branch main; --novos REF, só o que não estava naquele commit ou branch. Nada é sobrescrito."""
import os,sys,json,argparse,difflib,subprocess,unicodedata
from audio import acervo
from audio.acervo import TIPOS,incompleta
from audio.base.erros import Erro
NOMES=('listar','ficha','exemplo','json')
RAIZ=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def donos(d): return d['canal'] if isinstance(d['canal'],list) else [d['canal']]
def _da_musica(d):
    q=d.get('descricao') or {}; return [*q.get('genero',()),*q.get('clima',()),*q.get('serve_para',()),*(d.get('medido') or {}).get('instrumentos',())]
def _liso(s): return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c)).replace('_',' ')
def ja_havia(ref):
    """Os itens ('tipo/id') que o acervo tinha no commit `ref`, pela lista de audio/tests/fichas.json, onde todo item é registrado."""
    r=subprocess.run(['git','-C',RAIZ,'show',f'{ref}:audio/tests/fichas.json'],stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8')
    if r.returncode: raise Erro(f'--novos {ref}: não consegui ler o acervo desse ponto do repositório. Diga um commit ou uma branch que exista e já tenha audio/: --novos REF ({r.stderr.strip()[:200]})')
    return set(json.loads(r.stdout))
def filtra(tipo=None,canal=None,busca=None,novos=None):
    """Itens por tipo e arquivo. canal: os dele e os livres. busca: todas as palavras, sem ligar para acento nem maiúscula. novos: um commit; só o que ele não tinha."""
    palavras=_liso(busca or '').split(); R=[]; antes=ja_havia(novos) if novos else ()
    for d in acervo.fichas():
        if f"{d['tipo']}/{d['id']}" in antes or tipo and d['tipo']!=tipo or canal and not {canal,'livre'}&set(donos(d)): continue
        t=_liso(' '.join((d['id'],d.get('nome',''),d['resumo'],d.get('cena',''),*d.get('variantes',()),*_da_musica(d),d['arquivo'])))
        if all(p in t for p in palavras): R.append(d)
    return R
def lista(tipo=None,canal=None,busca=None,novos=None):
    R=filtra(tipo,canal,busca,novos)
    if not R: print('nada no acervo com esse filtro'); return
    n=max(len(d['id']) for d in R)
    for tp in TIPOS:
        L=[d for d in R if d['tipo']==tp]
        if L: print(f'\n{tp} ({len(L)})')
        for d in L:
            x=''
            if d.get('variantes'): x+=' · variantes: '+', '.join(d['variantes'])
            if d.get('cena'): x+=' · cena: '+d['cena']
            print(f"  {d['id']:<{n}}  {'/'.join(donos(d)):<7} {d['resumo']} [audio/{d['arquivo']}]{x}")
            if tp=='musica' and not incompleta(d):
                q,m=d['descricao'],d['medido']; [print(f"  {'':<{n}}  {a}: {b}") for a,b in (('gênero',', '.join(q['genero'])),('clima',f"{', '.join(q['clima'])}; energia {q['energia']['nivel']}"),('medido',f"{m['tom']}, {m['bpm'][0]} a {m['bpm'][1]} batidas por minuto, {str(m['duracao_s']).replace('.',',')} s; {', '.join(m['instrumentos'])}"),('serve para','; '.join(q['serve_para'])),('inteira',f"python -m audio ficha {d['id']}"))]
def ficha(d):
    """A ficha inteira, em texto."""
    L=[f"{d['id']} ({d['tipo']}), dono: {'/'.join(donos(d))}",d['resumo'],f"arquivo: audio/{d['arquivo']}"]; s=lambda x:str(x).replace('.',',')
    if d['tipo']!='musica': L+=[f"{k}: {v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)}" for k,v in d.items() if k not in ('id','tipo','canal','resumo','arquivo')]; return '\n'.join(L)
    q,r,m,a=d['descricao'],d['reuso'],d['medido'],d.get('aprovacao'); quem={t['id']:t for t in q['trechos']}
    L+=[f"feita para: {d.get('feita_para','')}",f"direitos: {d['direitos']}",f"aprovação: «{a['palavras']}» ({a['data']}; {a['onde']})" if a else 'aprovação: nenhuma','',
        '# Medido na partitura',f"tom: {m['tom']} · {m['bpm'][0]} a {m['bpm'][1]} batidas por minuto · {s(m['duracao_s'])} s · {s(m['volume_lufs'])} LUFS",f"instrumentos: {', '.join(m['instrumentos'])}",f"presa a {m['presa_a']['planos']} planos e às falas {', '.join(m['presa_a']['falas']) or 'nenhuma'} da história original",'',
        f"# Descrição ({q['de']})",f"gênero: {', '.join(q['genero'])}",f"clima: {', '.join(q['clima'])}",f"energia: {q['energia']['nivel']}; {q['energia']['muda']}",f"serve para (sugestão): {'; '.join(q['serve_para'])}",f"melhor evitar (sugestão): {'; '.join(q['evita'])}",'',
        '# Reuso',f"tema sozinho: {r['tema']}, de {r['conferido_s'][0]} a {r['conferido_s'][1]} s; com 20 s, {m['tema_de_20s']['bpm'][0]} a {m['tema_de_20s']['bpm'][1]} batidas por minuto",f"emenda em volta: {'sim' if r['volta'] else 'não'}",r['como'],f"ressalva: {r['ressalva']}",'','# Trechos, em ordem']
    return '\n'.join(L+[f"{s(x[0])} a {s(x[1])} s  {i}{f' ({x[2]} por minuto)' if x[2] else ''}: {quem[i]['ouve']}. Sensação: {quem[i]['sensacao']}. Cena: {quem[i]['cena']}. Toca: {', '.join(x[3])}" for i,x in m['trechos'].items()])
def chamada(d):
    """O texto de um exemplo: num som, uma linha da lista de efeitos (audio/editar/pista.py)."""
    n=d['id']
    if d['tipo']=='musica': return f'python -m audio tema {n} 20 tema.wav      # a trilha inteira: python -m audio compor {n} <tempos.json> <saida.wav>'
    i=n+''.join(':'+v for v in list(d.get('variantes',()))[:1]); return json.dumps({'som':i,'plano':1,'em':.5,**({'fundo':True,'ate':{'plano':1,'fim':0}} if d.get('fundo') else {})},ensure_ascii=False)+f'      # ouvir: python -m audio ouvir {i}'
def exporta(saida):
    if os.path.exists(saida): raise Erro(f'{saida} já existe; escolha outro nome')
    I=acervo.fichas()
    with open(saida,'x',encoding='utf-8',newline='\n') as f: f.write('{"versao":1,"itens":[\n'+',\n'.join(json.dumps(d,ensure_ascii=False) for d in I)+'\n]}\n')
    print(saida,len(I),'itens')
def _cada(ids,mostra):
    F=acervo.fichas(); ruim=0
    for i in ids:
        L=[d for d in F if d['id']==i]
        if not L: print(f"{i}: não existe no acervo. Parecidos: {', '.join(difflib.get_close_matches(i,[d['id'] for d in F],4,.5)) or 'nenhum'}"); ruim=1
        for d in L: print(mostra(d))
    return ruim
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')      # o console do Windows não conhece «−» nem todo acento
    p=argparse.ArgumentParser(prog='python -m audio',description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); s=p.add_subparsers(dest='comando',required=True)
    q=s.add_parser('listar',help='escreve o que existe'); q.add_argument('--tipo',choices=TIPOS); q.add_argument('--canal',help='dono: mostra os itens dele e os livres; «livre» mostra só os livres'); q.add_argument('--busca',help='palavras no nome, no resumo ou no arquivo; numa música, também no gênero, no clima e nos instrumentos'); q.add_argument('--novos',nargs='?',const='main',metavar='REF',help='só o que não estava no acervo da main, ou do commit REF')
    for n,h in (('ficha','tudo o que se sabe do item'),('exemplo','uma chamada que funciona, para copiar')): q=s.add_parser(n,help=h); q.add_argument('ids',nargs='+',help='nome do item, como em listar')
    q=s.add_parser('json',help='a lista inteira num arquivo'); q.add_argument('saida',help='arquivo a criar (não sobrescreve)')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try:
        if a.comando=='listar': lista(a.tipo,a.canal,a.busca,a.novos)
        elif a.comando=='json': exporta(a.saida)
        else: return _cada(a.ids,(lambda d:ficha(d)+'\n') if a.comando=='ficha' else lambda d:f"# {d['id']} ({d['tipo']}): {d['resumo']}\n{chamada(d)}")
    except Erro as e: print(f'erro: {e}',file=sys.stderr); return 2
    return 0
