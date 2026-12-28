"""Efeitos e música por código, sem amostra e sem download. O que existe: python comandos/acervo.py listar --tipo som (ou musica).
  python comandos/sons.py ouvir patinho:triste gaivota                     toca na hora
  python comandos/sons.py gerar <pasta> patinho:triste gaivota             um WAV por som; sem nome, todos
  python comandos/sons.py pista <lista.json> <tempos.json> <saida.wav> [--musica trilha.wav]
  python comandos/sons.py compor <música> <tempos.json> <saida.wav> [--faixas PASTA]
  python comandos/sons.py tema <música> <segundos> <saida.wav>             só o tema dela, para outro vídeo da mesma marca
  python comandos/sons.py provar <música> <tempos.json>                    encaixe com falas mais curtas e mais longas, sem gerar som
  python comandos/sons.py medir <arquivo.wav>...
  python comandos/sons.py medido <música> <tempos.json>                    o bloco `medido` da ficha: tom, andamento, instrumentos e trechos, tirados da partitura
A lista de efeitos está explicada em som/pista.py. <música> é um id do acervo ou um .py com a função partitura(). `compor` grava também
<saida>-quebras.json, com o pulso e as paradas de cada trecho: é por ele que o relógio da lista segue a música.
Quem junta vozes, música e efeitos no vídeo é comandos/voz.py. Nada é sobrescrito."""
import os,sys,re,json,shutil,argparse,contextlib,dataclasses,importlib,importlib.util
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __name__=='__main__' or A not in sys.path: sys.path.insert(0,A)      # rodado direto, comandos/ é a primeira do caminho e `import acervo` acharia o comando
import numpy as np
from som import base as B, pista as P, compor as C, fita as F
def _novo(a,fim):
    a=os.path.abspath(a)
    if not a.lower().endswith(fim): raise P.Erro(f'a saída precisa terminar em {fim}')
    if os.path.exists(a): raise P.Erro(f'{a} já existe; escolha outro nome')
    os.makedirs(os.path.dirname(a),exist_ok=True); return a
def _s(x,n=1): return f'{x:.{n}f}'.replace('.',',').replace('-','−')
def refs(ids):
    """Os nomes completos: um som com variantes, sem dizer qual, são todas elas."""
    if not ids:
        import acervo; ids=[d['id'] for d in acervo.fichas() if d['tipo']=='som']
    return [f'{i}:{v}' if v else i for i in ids for v in (P.ficha(i)[0].get('variantes') or [''] if ':' not in i else [''])]
def gerar(pasta,ids):
    """Um WAV por som, com o segundo do ataque e o volume com que foi aprovado."""
    pasta=os.path.abspath(pasta); L=[(r,_novo(os.path.join(pasta,r.replace(':','-')+'.wav'),'.wav')) for r in refs(ids)]
    for r,a in L:
        x,at=P.gera(r); B.grava(a,x); print(f'{a}  {_s(x.shape[1]/B.SR,2)} s, ataque em {_s(at,3)} s, aprovado em {_s(P.ficha(r)[1]["volume_db"])} dB, onde soa {P.ficha(r)[1]["soa"]}')
def ouvir(ids):
    if os.name!='nt': raise P.Erro('ouvir só funciona no Windows; use gerar e abra o WAV')
    import io,wave,winsound
    for r in refs(ids):
        x,_=P.gera(r); f=io.BytesIO()
        with wave.open(f,'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(B.SR); w.writeframes(B.inteiros(x).tobytes())
        print(r,flush=True); winsound.PlaySound(f.getvalue(),winsound.SND_MEMORY)
def pista(lista,tempos,saida,musica=None):
    """A lista de efeitos montada no tempo do vídeo."""
    saida=_novo(saida,'.wav'); q=P.pulsos_de(musica) if musica else None
    if musica and q is None: raise P.Erro(f'não achei o -quebras.json de {musica}; gere a música com «sons.py compor»')
    y=P.monta(P.abre_json(lista),P.tempos(tempos),os.path.dirname(os.path.abspath(lista)),q); B.grava(saida,y); medir([saida])
def modulo(musica):
    """O arquivo da música: um id do acervo ou um .py do vídeo."""
    if musica.lower().endswith('.py'):
        if not os.path.isfile(musica): raise P.Erro(f'não achei {musica}')
        s=importlib.util.spec_from_file_location('_partitura',os.path.abspath(musica)); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
    import acervo; from comandos.acervo import incompleta; F={d['id']:d for d in acervo.fichas() if d['tipo']=='musica'}
    if musica not in F: raise P.Erro(f'não há a música {musica!r} no acervo; há {", ".join(F)}')
    if incompleta(F[musica]): raise P.Erro(f'a ficha de {musica} está incompleta: falta '+', '.join(incompleta(F[musica])))
    return importlib.import_module(F[musica]['arquivo'][:-3].replace('/','.'))
def solto(musica,s):
    """(partitura, tempos) do tema sozinho, com s segundos."""
    return modulo(musica).tema(s),P.Tempos(dict(dur=s,planos=[dict(plano=1,ini=0,dur=s)],falas=[]))
def medido(musica,T):
    """O bloco `medido` da ficha: tirado da partitura, no tempo do vídeo para que ela foi feita, e do tema com 20 s."""
    t=C.retrato(*solto(musica,20.)); return {**C.retrato(modulo(musica).partitura(),T),'tema_de_20s':{k:t[k] for k in ('bpm','instrumentos')}}
def intensidade(ref):
    """Como o som soa no volume aprovado, ao lado da música em -16 LUFS: fraco, médio ou forte, pelos 50 ms mais altos dele."""
    d=10*np.log10(np.convolve((P.som(ref)**2).mean(0),np.ones(2400)/2400,'same').max())+P.ficha(ref)[1]['volume_db']; return 'fraco' if d<-30 else 'forte' if d>=-20 else 'médio'
def _vez(part,T,proc,nome):
    """A vez da máquina (scheduler/) para compor uma música longa, com o corte entre curta e longa da mistura (comandos/voz.py). Dentro de uma vez já pedida, vale a de fora.
    Medido em 28/12/2026 com 10 min do tema de cada marca: com dois processos, 433 s com 13 instrumentos, 292 s com 11 e até 383 MiB; com quatro, 585 MiB. A conta
    fica um pouco acima. Cada processo ocupa um núcleo. memory_label é o começo da conta: o que a fila aprendeu é uma fração dela, e a de antes (800) não serve a esta."""
    from comandos.voz import CURTO
    if round(T.dur*B.SR)<=CURTO: return contextlib.nullcontext()
    pasta=os.path.join(os.path.dirname(A),'scheduler'); sys.path.insert(0,pasta)
    try: import scheduler as S
    finally: sys.path.remove(pasta)
    proc=max(1,proc); pede=S.resolve_need('pixelstudio-final',S.load_profile(),declare=dict(ramMiB=420+110*max(0,proc-2)))
    return S.machine_turn('pixelstudio-final',f'{nome}: música do pixel art',stage='musica',memory_label='420',need=dataclasses.replace(pede,cpu_percent=min(100.,100*proc/(os.cpu_count() or 1))),estimate_s=.06*len(part['mesa'])*T.dur)
def compor(part,T,saida,faixas=None,proc=2):
    saida=_novo(saida,'.wav'); q=_novo(saida[:-4]+'-quebras.json','.json'); faixas=faixas and os.path.abspath(faixas)
    if faixas and os.path.exists(faixas): raise P.Erro(f'{faixas} já existe; escolha outra pasta')
    parcial=f'{saida[:-4]}.{os.getpid()}.parcial.wav'; minha=False      # o nome final só aparece com a música inteira
    with _vez(part,T,proc,os.path.basename(saida)):
        try:
            with C.composta(part,T,proc=proc) as (mix,n,L,info):
                B.grava_aos_poucos(parcial,mix,n)
                if faixas: os.makedirs(faixas); minha=True; [B.grava_aos_poucos(os.path.join(faixas,k+'.wav'),v,n) for k,v in L.items()]
            os.rename(parcial,saida)
        except BaseException:      # cancelada ou com erro: não sobra nada pela metade
            if os.path.exists(parcial): os.remove(parcial)
            if minha: shutil.rmtree(faixas,ignore_errors=True)
            raise
        with open(q,'x',encoding='utf-8',newline='\n') as f: json.dump(C.plano_da_musica(part,T),f,ensure_ascii=False,indent=1); f.write('\n')
        _conta(info,saida,q)
def _conta(info,saida,q):
    for t in info['trechos']: print(f"  {_s(t['ini'],2):>6} a {_s(t['fim'],2):>6} s  {t['id']}")
    for a in info['avisos']: print('- andamento fora da faixa: '+a)
    medir([saida]); print(q)
def provar(musica,tempos,vezes=150):
    """Quantas vezes algum trecho sai da faixa de andamento, ou não cabe, com cada fala de 0,7 a 1,35 vez a duração."""
    part=modulo(musica).partitura(); doc=P.abre_json(tempos); C.plano_da_musica(part,P.Tempos(doc)); rng=np.random.default_rng(5); ruim={}; D=[]
    for _ in range(vezes):
        d=C.estica(doc,rng); D.append(d['dur'])
        try: L=C.plano_da_musica(part,P.Tempos(d))['avisos']
        except P.Erro as e: L=[re.sub(r'começaria.*?\. ','',str(e))]
        for a in L: k=a if 'não cabe' in a else a.split(':')[0]; ruim[k]=ruim.get(k,0)+1
    print(f'{vezes} vídeos simulados, de {_s(min(D))} a {_s(max(D))} s; fora da faixa: '+('; '.join(f'{k} ({n}x)' for k,n in ruim.items()) or 'nenhum')); return ruim
def medir(arquivos):
    for a in arquivos:
        with B.aberto(a) as (le,n): c=B.cliques_aos_poucos(le,n); p=F.pico_real(le,n,F.passo(n)); v=F.volume(le,n,F.passo(n))
        print(f'{a}  {_s(n/B.SR,2)} s, {_s(v)} LUFS, pico real {_s(20*np.log10(p+1e-9))} dB, '+(f'cliques em {", ".join(_s(t,2) for t in c)} s' if c else 'nenhum clique'))
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')
    p=argparse.ArgumentParser(prog='sons.py',description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); s=p.add_subparsers(dest='comando',required=True)
    q=s.add_parser('ouvir',help='toca na hora'); q.add_argument('ids',nargs='+',help='id ou id:variante')
    q=s.add_parser('gerar',help='um WAV por som'); q.add_argument('pasta'); q.add_argument('ids',nargs='*',help='id ou id:variante; sem nenhum, todos')
    q=s.add_parser('pista',help='monta a lista de efeitos no tempo do vídeo'); q.add_argument('lista'); q.add_argument('tempos',help='o -tempos.json gravado junto com o mp4'); q.add_argument('saida'); q.add_argument('--musica',help='o WAV de «compor», se algum passo segue o pulso dela')
    q=s.add_parser('compor',help='a música no tempo do vídeo'); q.add_argument('musica'); q.add_argument('tempos'); q.add_argument('saida'); q.add_argument('--faixas',help='pasta nova, com um WAV por instrumento'); q.add_argument('--proc',type=int,default=2,help='processos (padrão 2)')
    q=s.add_parser('tema',help='só o tema, com a duração pedida'); q.add_argument('musica'); q.add_argument('segundos',type=float); q.add_argument('saida'); q.add_argument('--proc',type=int,default=2,help='processos (padrão 2)')
    q=s.add_parser('provar',help='encaixe com falas de outras durações, sem gerar som'); q.add_argument('musica'); q.add_argument('tempos')
    q=s.add_parser('medido',help='o bloco medido da ficha, tirado da partitura'); q.add_argument('musica'); q.add_argument('tempos')
    q=s.add_parser('medir',help='volume, pico e cliques'); q.add_argument('arquivos',nargs='+')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try:
        if a.comando=='ouvir': ouvir(a.ids)
        elif a.comando=='gerar': gerar(a.pasta,a.ids)
        elif a.comando=='pista': pista(a.lista,a.tempos,a.saida,a.musica)
        elif a.comando=='compor': compor(modulo(a.musica).partitura(),P.tempos(a.tempos),a.saida,a.faixas,a.proc)
        elif a.comando=='tema': compor(*solto(a.musica,a.segundos),a.saida,None,a.proc)
        elif a.comando=='medido': print(json.dumps(medido(a.musica,P.tempos(a.tempos)),ensure_ascii=False).replace('null','None'))
        elif a.comando=='provar': return 1 if provar(a.musica,a.tempos) else 0
        else: medir(a.arquivos)
    except (P.Erro,ValueError,OSError) as e: print(f'erro: {e}',file=sys.stderr); return 2
    return 0
if __name__=='__main__': sys.exit(main())
