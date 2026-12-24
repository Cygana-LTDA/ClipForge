"""Abre a pasta de uma história, com contexto, roteiro, falas, reuso, lugares, vídeo e relatório prontos para preencher.
  python comandos/novo.py <pasta> --nome <nome> --canal <canal> [--formato horizontal]
Sem --formato a história é vertical (1080x1920). A horizontal (1920x1080) leva um projeto.json; o formato é escolhido aqui e não muda depois.
O exemplo que vem dentro já roda: python <pasta>/video.py planos. Pasta que já tem arquivos é recusada."""
import os,sys,re,json,argparse,datetime
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # o estúdio
if __name__=='__main__' or A not in sys.path: sys.path.insert(0,A)      # rodado direto, comandos/ é a primeira do caminho e `import acervo` acharia o comando
MODELOS=os.path.join(A,'modelos')
ID=re.compile(r'[a-z0-9]+(?:[-_][a-z0-9]+)*')
def _dentro(a,b):
    """a está em b (ou é b)?"""
    a,b=[os.path.normcase(os.path.realpath(x)) for x in (a,b)]; return a==b or a.startswith(b+os.sep)
def cria(pasta,nome,canal,tela=None):
    """Cria os arquivos e devolve os caminhos, na ordem em que se preenchem. tela = o formato: 'vertical' (o mesmo que None) ou 'horizontal'."""
    import estudio,formato
    quer=formato.formats.get(tela).name
    for o,x in (('nome',nome),('canal',canal)):
        if not ID.fullmatch(x): raise ValueError(f'--{o} {x!r}: use letras minúsculas sem acento, números, hífen ou sublinhado')
    pasta=os.path.abspath(pasta)
    if _dentro(pasta,A): raise ValueError('a história não fica dentro do pixelstudio/; use artifacts/historias/<nome>')
    tem=formato.do_projeto(pasta)[0] or 'vertical'
    if tela and tem!=quer and os.path.isfile(os.path.join(pasta,'video.py')): raise ValueError(f'{pasta} já é uma história {tem}, e o formato não muda depois que ela existe; para a versão {quer}, use outra pasta. Nada foi mudado')
    if os.path.exists(pasta) and (not os.path.isdir(pasta) or os.listdir(pasta)): raise ValueError(f'{pasta} já existe e não está vazia; nada foi mudado')
    if quer!=tem and tem!='vertical': raise ValueError(f'{pasta} fica dentro de uma história {tem} e herdaria o formato dela; use outra pasta')
    marca=canal in estudio.MARCA; troca=dict(nome=nome,canal=canal,data=datetime.date.today().strftime('%d/%m/%Y'),titulo=re.sub('[-_]',' ',canal).upper(),estilo='None' if marca else "dict(cor='#E6A53A')",deitada='S.deitada=dict(cx=240,hz=62,f=400); ' if quer=='horizontal' else '')      # a câmera do lugar na tela horizontal
    T={} if quer=='vertical' else {formato.ARQUIVO:json.dumps({'formato':quer})+'\n'}      # o vertical nunca é escrito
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
    p.add_argument('--formato',help='vertical (o padrão) ou horizontal; não muda depois')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try: R=cria(a.pasta,a.nome,a.canal,a.formato)
    except ValueError as e: print(f'erro: {e}',file=sys.stderr); return 2
    import formato
    falta=[q for q in ('legenda','close','cartão final') if a.formato=='horizontal' and q in formato.FALTA]      # o que o exemplo do modelo usa
    print('\n'.join(R)); print(f'\nPreencha nessa ordem. O exemplo do video.py só roda sem {", ".join(falta)}: ainda não há arranjo para a tela horizontal' if falta else f'\nPreencha nessa ordem. O exemplo já roda: python "{os.path.join(os.path.abspath(a.pasta),"video.py")}" planos')
    if not _dentro(a.pasta,os.path.dirname(A)) and not os.environ.get('PIXELSTUDIO'): print(f'Fora do repositório: antes de rodar, diga onde está o estúdio na variável PIXELSTUDIO ({A}).')
    return 0
if __name__=='__main__': sys.exit(main())
