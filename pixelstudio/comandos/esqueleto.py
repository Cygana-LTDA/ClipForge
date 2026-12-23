"""Do roteiro em texto ao rascunho do video.py: lê as tabelas de roteiro.md e escreve um arquivo novo, com um plano por linha da tabela «Planos».
  python comandos/esqueleto.py <pasta da história> [--saida video-do-roteiro.py] [--falas] [--nome <nome>]
--falas grava também a próxima versão do arquivo de falas, com os textos da tabela «Falas em ordem». Nada é escrito por cima.
O que a tabela diz em palavras (câmera, som, ação sem id) vira comentário; o que não deu para resolver vira `FALTA:`. O rascunho já roda em `planos` e `quadros`."""
import os,sys,re,json,argparse,importlib,unicodedata
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # o estúdio
if __name__=='__main__' or A not in sys.path: sys.path.insert(0,A)
VAZIO={'','·','-','–','—','nenhum','nenhuma','sem fala','nada'}
ID_FALA=re.compile(r'(?<![\w-])((?:[a-z0-9_]+-)*f\d+[a-z]?)(?![\w-])')
def norma(s): return re.sub(r'\s+',' ',''.join(c for c in unicodedata.normalize('NFD',s.lower()) if unicodedata.category(c)!='Mn')).strip()
def _limpa(s): return re.sub(r'[*`]','',s).replace('\\|','|').strip()
def tabela(texto,titulo):
    """As linhas da primeira tabela depois do título que começa com `titulo`: [{coluna: célula crua}], com as colunas sem acento e em minúscula."""
    dentro=False; cab=None; R=[]
    for l in texto.splitlines():
        if l.startswith('#'):
            if cab: break
            dentro=norma(l.lstrip('# ')).startswith(norma(titulo)); continue
        if not dentro: continue
        if not l.lstrip().startswith('|'):
            if cab: break
            continue
        C=[c.strip() for c in re.split(r'(?<!\\)\|',l.strip().strip('|') if not l.strip().endswith('\\|') else l.strip()[1:])]
        if cab is None: cab=[norma(_limpa(c)) for c in C]; continue
        if all(re.fullmatch(r':?-{2,}:?|',c) for c in C): continue
        R.append(dict(zip(cab,C+['']*(len(cab)-len(C)))))
    return R
def coluna(r,*nomes):
    """A célula da primeira coluna cujo título começa com um dos nomes."""
    return next((c for n in nomes for k,c in r.items() if k.startswith(n)),'')
def _tem(nome,texto): return bool(nome) and re.search(r'(?<![\w])'+re.escape(norma(nome).replace('_',' '))+r'(?![\w])',norma(_limpa(texto)).replace('_',' ')) is not None
def _numeros(s):
    """'3', '2, 4' ou '3-5' -> {3}, {2, 4}, {3, 4, 5}."""
    R=set()
    for a,b in re.findall(r'(\d+)(?:\s*(?:-|–|a|até)\s*(\d+))?',s): R|=set(range(int(a),int(b or a)+1))
    return R
def _segundos(s): m=re.search(r'\d+(?:[.,]\d+)?',s); return float(m[0].replace(',','.')) if m else None
def _py(s): return repr(s)
class Erro(ValueError): pass
def le(texto,nome):
    """(planos, falas, elenco, ações) de um roteiro, ainda em palavras."""
    P=[r for r in tabela(texto,'Planos') if any(norma(_limpa(coluna(r,*c))) not in VAZIO for c in (('lugar',),('enquadramento','camera'),('acao',),('fala','narracao','voz'),('texto',)))]
    if not P: raise Erro('a tabela «Planos» do roteiro está vazia ou não foi encontrada: ela precisa de um título «Planos» e de uma linha por plano')
    F=[]
    for r in tabela(texto,'Falas em ordem'):
        i=ID_FALA.search(_limpa(coluna(r,'id'))); t=_limpa(coluna(r,'fala','texto','narracao'))
        if i and t: F.append(dict(id=i[1] if '-' in i[1] else f'{nome}-{i[1]}',quem=_limpa(coluna(r,'quem')),texto=t.strip('«»“”"'),dur=_segundos(coluna(r,'estimativa','dur')),intencao=_limpa(coluna(r,'intencao'))))
    if len({f['id'] for f in F})!=len(F): raise Erro('há id repetido na tabela «Falas em ordem»')
    E={}
    for r in tabela(texto,'Elenco'):
        q=_limpa(coluna(r,'quem')); i=re.search(r'`([a-z0-9_]+)`',coluna(r,'id')) or re.fullmatch(r'([a-z0-9_]+)',_limpa(coluna(r,'id')))
        if q or i: E[q or i[1]]=i[1] if i else None
    return P,F,E,tabela(texto,'Ações por personagem')
def gera(texto,nome,canal,estilo,lugares,arquivos=None,vistas={},pessoas={}):
    """O texto do video.py. lugares = ids que a história pode usar; arquivos = {id: módulo do acervo a importar}; vistas = {ação: vistas em que ela existe}; pessoas = {id: módulo} de quem o vídeo precisa importar. Devolve (código, [o que falta])."""
    import gente,efeitos; P,F,E,AC=le(texto,nome); arquivos=arquivos or {}; falta=[]; usa=set(); mapa={}; quem_fala={f['id']:f['quem'] for f in F}
    def pessoa(n):
        """O id no acervo de quem o roteiro chama de n; None para narrador e para quem ainda não existe."""
        for k,i in E.items():
            if norma(n) in (norma(k),i): n=i or k; break
        n=norma(n).replace(' ','_'); usa.add(pessoas.get(n)); return n if gente.existe(n) else None
    def lugar(c):
        c=c.strip(); m=re.search(r'`([a-z0-9_]+)`',c); k=norma(_limpa(c)).replace(' ','_')
        for i in (m and m[1],k,f'{nome}_{k}'):
            if i in lugares: usa.add(i); return _py(i)
        if norma(_limpa(c)) in VAZIO: return 'None'
        k=norma(_limpa(c)); mapa.setdefault(k,_limpa(c)); return f'LUGAR[{k!r}]'
    ids=[[i if '-' in i else f'{nome}-{i}' for i in ID_FALA.findall(_limpa(coluna(r,'fala','narracao','voz')))] for r in P]
    sem=sorted({i for L in ids for i in L}-set(quem_fala)); 
    if sem: raise Erro(f'planos citam falas que não estão na tabela «Falas em ordem»: {", ".join(sem)}')
    onde={}
    for k,L in enumerate(ids): [onde.setdefault(i,[]).append(k) for i in dict.fromkeys(L)]
    for i,K in onde.items():
        if K!=list(range(K[0],K[-1]+1)): raise Erro(f'a fala {i} aparece em planos separados ({", ".join(str(k+1) for k in K)}): «(segue)» só vale para planos seguidos')
    nao=[i for i in quem_fala if i not in onde]
    if nao: falta.append(f'falas que nenhum plano usa: {", ".join(nao)}')
    L=[]; saida=''
    for k,r in enumerate(P):
        n=int(_segundos(coluna(r,'n')) or k+1); enq,ac,ex,tx,som=(_limpa(coluna(r,*c)) for c in (('enquadramento','camera'),('acao',),('expressao',),('texto',),('som',))); dur=_segundos(coluna(r,'dur')); notas=[]; arg=[]
        fs=[i if len(onde[i])==1 else f'{i}#{onde[i].index(k)+1}/{len(onde[i])}' for i in ids[k]]; vozes=[quem_fala[i] for i in ids[k]]
        if fs: arg.append(f'falas={fs!r}')
        else: arg.append(f'dur={dur or 2.0}')
        if not fs and not dur: notas.append('duração')
        gentes=[]
        for q,i in [(q,i) for q,i in E.items()]+[(v,None) for v in vozes]:
            if any(_tem(x,ac+' '+enq) for x in (q,i or '')) or any(norma(q)==norma(v) or i and norma(v)==i for v in vozes):
                p=pessoa(i or q)
                if p and p not in gentes: gentes.append(p)
                elif not p and (i or q in E) and f'{q} ainda não existe no acervo' not in notas: notas.append(f'{q} ainda não existe no acervo')
        nomes={p:{norma(x) for x in [p,*[q for q,i in E.items() if (i or norma(q).replace(' ','_'))==p]]} for p in gentes}
        def expressao(p):
            t=norma(ex).replace(' ','_') if ex else ''; ha=[e for e in sorted(gente.EXPRESSOES,key=len,reverse=True) if re.search(rf'(?<![a-z]){e}(?![a-z])',t.replace('_o_','_'))]
            for q in nomes[p]:
                m=re.search(re.escape(q.replace(' ','_'))+r'[_:=(–-]*('+'|'.join(sorted(gente.EXPRESSOES,key=len,reverse=True))+')',t)
                if m: return m[1]
            return ha[0] if ha and not any(re.search(re.escape(q.replace(' ','_'))+'[_]*[:=]',t) for S in nomes.values() for q in S) else None
        def acao(p):
            for a in AC:
                if n in _numeros(coluna(a,'plano')) and norma(_limpa(coluna(a,'quem'))) in nomes[p]:
                    m=re.search(r'[a-z][a-z0-9_]*',_limpa(coluna(a,'id')))
                    if m and (m[0] in gente.acoes_de(p) or p not in gente.PROPRIOS and (m[0] in gente.NOMES or m[0] in arquivos)): usa.add(m[0]); return m[0]+(f"',vista='{vistas[m[0]][0]}" if vistas.get(m[0]) else '')
                    notas.append(f'ação de {p}: {_limpa(coluna(a,"acao"))}')
            return None
        close=re.search(r'\b(close|rosto|primeirissimo)\b',norma(enq)) is not None and gentes
        if close:
            alvo=next((p for p in gentes if any(_tem(q,enq) for q in nomes[p])),next((p for v in vozes for p in gentes if norma(v) in nomes[p]),gentes[0])); e=expressao(alvo); arg.append(f'close=Close({alvo!r}'+(f',expressao={e!r}' if e else '')+')')
        elif gentes:
            X=[0.] if len(gentes)==1 else [round(-.35*(len(gentes)-1)+.7*j,2) for j in range(len(gentes))]; T=[]
            for p,x in zip(gentes,X): a,e=acao(p),expressao(p); T.append(f'Ator({p!r},pos=({x},3.4)'+(f",acao='{a}'" if a else '')+(f',expressao={e!r}' if e else '')+')')
            arg.append('atores=['+',\n                '.join(T)+']')
        if norma(tx) not in VAZIO: arg.append(f'textos=Texto({tx.strip("«»“”")!r})')
        if saida:
            t=next((t for t in sorted(efeitos.TRANSICOES,key=len,reverse=True) if re.search(rf'\b{t}\b',saida)),None)
            if t and k and t!='corte': arg.append(f'entra={t!r}')
            elif k and not re.search(r'\bcorte\b',saida): notas.append(f'passagem do plano anterior: {saida}')
        saida=norma(_limpa(coluna(r,'saida','transicao'))); saida='' if saida in VAZIO else saida
        lug=lugar(coluna(r,'lugar')); com=[f'# {n}. '+' · '.join(x for x in ([f'{dur:g} s'] if dur else [])+[enq] if x)]+[f'#    {o}: {x}' for o,x in (('ação',ac),('expressão',ex),('som',som)) if norma(x) not in VAZIO]
        falta+=[f'plano {n}: {x}' for x in notas]; com+=[f'#    FALTA: {x}' for x in notas]; L.append('\n'.join(com)+f'\nv.plano({lug},'+',\n        '.join(arg)+')')
    for q,i in E.items():
        if not pessoa(i or q): falta.append(f'{q}: personagem que ainda não existe no acervo')
    falta+=[f'lugar {x!r} sem id: preencha LUGAR' for x in mapa.values()]
    imp=sorted({arquivos[i] for i in usa if i in arquivos}|usa&set(pessoas.values())); cab=[f'"""{nome} ({canal}): rascunho tirado do roteiro. Cada plano traz a linha dele em comentário; complete câmera, posições e o que diz FALTA.\npython <este arquivo> planos | quadros | folha | quadro 3.2 | previa | confere | final"""','import os,estudio_perto','from estudio import *','from voz import falas_atual','import ambientes                                               # registra os lugares desta história']
    cab+=[f'from {m.rpartition(".")[0]} import {m.rpartition(".")[2]}' for m in imp]+['PASTA=os.path.dirname(os.path.abspath(__file__))',f'v=Video({canal!r},nome={nome!r},falas=falas_atual(PASTA,{nome!r}),estilo={estilo},alvo=None)']
    if mapa: cab.append('# o nome no roteiro -> o id do lugar; None = fundo liso, até ele existir\nLUGAR={'+',\n       '.join(f'{k!r}: None' for k in mapa)+'}')
    return '\n'.join(cab)+'\n\n'+'\n\n'.join(L)+"\n\nif __name__=='__main__': v.main()\n",falta
def _historia(pasta,nome):
    import estudio,voz
    if not os.path.isfile(os.path.join(pasta,'roteiro.md')): raise Erro(f'não há roteiro.md em {pasta}; `novo.py` cria a pasta com os modelos')
    V=voz.versoes(pasta)
    if nome is None:
        if len(V)!=1: raise Erro(f'diga --nome: há falas de {", ".join(sorted(V)) or "ninguém"} na pasta')
        nome=next(iter(V))
    t=''.join(open(os.path.join(pasta,f),encoding='utf-8').read() for f in ('video.py','contexto.md') if os.path.isfile(os.path.join(pasta,f))); m=re.search(r"Video\('([^']+)'",t) or re.search(r'Canal: `([^`]+)`',t)
    if not m: raise Erro('não achei o canal em video.py nem em contexto.md (linha «Canal: `nome`»)')
    e=re.search(r'estilo=(dict\([^()]*\)|None)',t); return nome,m[1],e[1] if e else 'None' if m[1] in estudio.MARCA else "dict(cor='#E6A53A')",V.get(nome,{})
def escreve(pasta,saida='video-do-roteiro.py',nome=None,falas=False):
    """Escreve os arquivos e devolve (caminhos, o que falta). Recusa, sem escrever nada, se a saída já existe."""
    import estudio,gente,acervo,salas; pasta=os.path.abspath(pasta); nome,canal,estilo,V=_historia(pasta,nome); texto=open(os.path.join(pasta,'roteiro.md'),encoding='utf-8').read(); alvo=os.path.join(pasta,saida)
    if os.path.basename(saida)!=saida or not saida.endswith('.py'): raise Erro('--saida é só um nome de arquivo .py, na pasta da história')
    if os.path.exists(alvo): raise Erro(f'{alvo} já existe; nada foi mudado. Use --saida com outro nome')
    amb=os.path.join(pasta,'ambientes.py'); seus=set(re.findall(r"@ambiente\(\s*['\"]([^'\"]+)",open(amb,encoding='utf-8').read())) if os.path.isfile(amb) else set(); prontos=set(salas.AMBIENTES); arq={}; vis={}; pes={}; citados={i for i in le(texto,nome)[2].values() if i}
    for d in acervo.fichas():
        m='.'.join(d['arquivo'][:-3].split('/')); i=d.get('codigo') or d['id']
        if d['tipo']=='acao' and d.get('vistas'): vis[i]=d['vistas']
        if d['tipo'] in ('lugar','acao') and i not in prontos and i not in gente.ACOES: arq[i]=m
        if d['tipo']=='personagem' and i in citados and m.rpartition('.')[2] not in gente.gente_elenco.DE_CASA: importlib.import_module(m); pes[i]=m      # só se registra ao ser importado
    codigo,falta=gera(texto,nome,canal,estilo,seus|prontos|{i for i,m in arq.items() if '.lugares.' in m},arq,vis,pes); compile(codigo,alvo,'exec'); R=[alvo]; _,F,E,_=le(texto,nome); dono=lambda q:next((i for n,i in E.items() if i and norma(n)==norma(q)),None) or norma(q).replace(' ','_')      # a boca só mexe se `quem` for o id do ator
    velhas={f['id']:f['texto'] for f in _falas(V[max(V)])} if V else {}
    if falas and F:
        novo=os.path.join(pasta,f'{nome}.falas-v{max(V,default=1)+1}.json') if V else os.path.join(pasta,f'{nome}.falas.json'); D=[{k:v for k,v in dict(id=f['id'],quem=dono(f['quem']),texto=f['texto'],dur_estimada_s=f['dur'],intencao=f['intencao'] or None).items() if v is not None} for f in F]
        with open(novo,'x',encoding='utf-8',newline='\n') as f: f.write('[\n '+',\n '.join(json.dumps(d,ensure_ascii=False) for d in D)+'\n]\n')
        R.append(novo)
    elif {f['id']:f['texto'] for f in F}!=velhas: falta.insert(0,'as falas do roteiro e as do arquivo são diferentes: corrija um dos dois ou rode com --falas, que grava a próxima versão')
    with open(alvo,'x',encoding='utf-8',newline='\n') as f: f.write(codigo)
    return R,falta
def _falas(a): d=json.load(open(a,encoding='utf-8')); return d.get('falas',[]) if isinstance(d,dict) else d
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')
    p=argparse.ArgumentParser(prog='esqueleto.py',description='Escreve o rascunho do vídeo a partir das tabelas de roteiro.md.'); p.add_argument('pasta'); p.add_argument('--saida',default='video-do-roteiro.py'); p.add_argument('--nome'); p.add_argument('--falas',action='store_true',help='grava também a próxima versão do arquivo de falas'); a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try: R,falta=escreve(a.pasta,a.saida,a.nome,a.falas)
    except (Erro,FileNotFoundError) as e: print(f'erro: {e}',file=sys.stderr); return 2
    print('\n'.join(R))
    if falta: print('\nFica para a mão:'); [print('- '+x) for x in falta]
    print(f'\nO rascunho já roda: python "{R[0]}" planos'); return 0
if __name__=='__main__': sys.exit(main())
