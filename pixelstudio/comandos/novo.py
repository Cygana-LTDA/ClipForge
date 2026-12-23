"""Abre a pasta de uma história, com contexto, roteiro, falas, reuso, lugares, vídeo e relatório prontos para preencher.
  python comandos/novo.py <pasta> --nome <nome> --canal <canal>
O exemplo que vem dentro já roda: python <pasta>/video.py planos. Pasta que já tem arquivos é recusada."""
import os,sys,re,argparse,datetime
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # o estúdio
if __name__=='__main__' or A not in sys.path: sys.path.insert(0,A)      # rodado direto, comandos/ é a primeira do caminho e `import acervo` acharia o comando
MODELOS=os.path.join(A,'modelos')
ID=re.compile(r'[a-z0-9]+(?:[-_][a-z0-9]+)*')
def _dentro(a,b):
    """a está em b (ou é b)?"""
    a,b=[os.path.normcase(os.path.realpath(x)) for x in (a,b)]; return a==b or a.startswith(b+os.sep)
def cria(pasta,nome,canal):
    """Cria os arquivos e devolve os caminhos, na ordem em que se preenchem."""
    import estudio
    for o,x in (('nome',nome),('canal',canal)):
        if not ID.fullmatch(x): raise ValueError(f'--{o} {x!r}: use letras minúsculas sem acento, números, hífen ou sublinhado')
    pasta=os.path.abspath(pasta)
    if _dentro(pasta,A): raise ValueError('a história não fica dentro do pixelstudio/; use artifacts/historias/<nome>')
    if os.path.exists(pasta) and (not os.path.isdir(pasta) or os.listdir(pasta)): raise ValueError(f'{pasta} já existe e não está vazia; nada foi mudado')
    marca=canal in estudio.MARCA; troca=dict(nome=nome,canal=canal,data=datetime.date.today().strftime('%d/%m/%Y'),titulo=re.sub('[-_]',' ',canal).upper(),estilo='None' if marca else "dict(cor='#E6A53A')")
    T={}
    for m in ('contexto.md','roteiro.md','falas.json','reuso.md','ambientes.py','video.py','estudio_perto.py','relatorio.md'):
        t=open(os.path.join(MODELOS,m),encoding='utf-8').read()
        for k,x in troca.items(): t=t.replace('{{'+k+'}}',x)
        if '{{' in t: raise ValueError(f'modelos/{m}: marcador sem valor')
        T[f'{nome}.falas.json' if m=='falas.json' else m]=t
    os.makedirs(pasta,exist_ok=True); R=[]
    for n,t in T.items():
        with open(os.path.join(pasta,n),'x',encoding='utf-8',newline='\n') as f: f.write(t)      # 'x': nunca por cima
        R.append(os.path.join(pasta,n))
    return R
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')      # o console do Windows não conhece «−» nem todo acento
    p=argparse.ArgumentParser(prog='novo.py',description='Abre a pasta de uma história a partir de modelos/.'); p.add_argument('pasta',help='pasta nova ou vazia, por exemplo artifacts/historias/<nome>'); p.add_argument('--nome',required=True,help='id da história; vira o nome dos arquivos e das falas (<nome>-f01)'); p.add_argument('--canal',required=True,help='id do canal; os que têm cores próprias no estúdio já vêm com elas')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try: R=cria(a.pasta,a.nome,a.canal)
    except ValueError as e: print(f'erro: {e}',file=sys.stderr); return 2
    print('\n'.join(R)); print(f'\nPreencha nessa ordem. O exemplo já roda: python "{os.path.join(os.path.abspath(a.pasta),"video.py")}" planos')
    if not _dentro(a.pasta,os.path.dirname(A)) and not os.environ.get('PIXELSTUDIO'): print(f'Fora do repositório: antes de rodar, diga onde está o estúdio na variável PIXELSTUDIO ({A}).')
    return 0
if __name__=='__main__': sys.exit(main())
