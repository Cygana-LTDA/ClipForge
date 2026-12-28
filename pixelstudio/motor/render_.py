"""Do vídeo aos arquivos: vários processos em prioridade baixa, cache por desenho, trava de um render final por vez, folhas e conferência.

Linha de comando de qualquer vídeo (ver README.md). procs= vale em todos os que desenham (padrão 2; no final, 5):
  python video.py planos                       onde cada plano começa e as falas dele (não desenha nada)
  python video.py quadros [p1 p2] [cols=3]     do plano p1 ao p2, um quadro por plano, com número, tempo, duração e fala: é o que se aprova antes de animar
  python video.py folha [t0 t1] [n=24] [passo=1] [zoom=2]
  python video.py quadro 3.2                   um desenho grande
  python video.py previa [t0 t1]               mp4 pequeno, para mandar e ver no celular, sem trava. numeros=1 escreve plano e segundo no canto; som=voz.wav põe o áudio;
                                               mega=8 limita o tamanho em MB; escala=3 a 6 (padrão 4: 720x1280); na horizontal, 2 a 4 (padrão 3: 1440x810)
  python video.py movimento 3 [7-9]            todos os 12 desenhos por segundo desses planos, uma folha por plano: é onde se vê sombra que desliza e mão que se solta. corte=x0,y0,x1,y1 amplia um pedaço
  python video.py confere [3 7-9]              avisos; com números, só desses planos
                                               Em movimento e confere, 4 9 são dois planos, o 4 e o 9, e 4-9 é do 4 ao 9; os dois dizem quais olharam
  python video.py final                        mp4 1080x1920 (1920x1080 na horizontal) e o arquivo de tempos; nunca escreve por cima de um vídeo que já existe. Pede a vez da máquina
Em todos, saida=arquivo troca o nome."""
import os,sys,time,json,hashlib,subprocess,functools,importlib.util,sysconfig,tempfile,types
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # o estúdio
import numpy as np, caixas, formato, efeitos, avisos_, legenda_, sombra_
from formato import W,H,ZOOM
from io_ import write
from movimento_ import valor,_eh_chaves
from atuacao_ import atua,nome_acao,_acao,_desde
QPS=12; TRAVA=os.path.join(tempfile.gettempdir(),'pixelstudio-render.lock')      # uma por máquina, fora do repositório
BAIXA=dict(creationflags=0x4000) if os.name=='nt' else {}
def baixa_prioridade():
    try:
        if os.name=='nt': import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x4000)      # BELOW_NORMAL
        else: os.nice(5)
    except Exception: pass
def _vivo(pid):
    if os.name!='nt':
        try: os.kill(int(pid),0); return True
        except ProcessLookupError: return False
        except PermissionError: return True
    import ctypes; k=ctypes.windll.kernel32; h=k.OpenProcess(0x1000,False,int(pid))
    if not h: return False
    c=ctypes.c_ulong(); k.GetExitCodeProcess(h,ctypes.byref(c)); k.CloseHandle(h); return c.value==259
class trava:
    """with trava('pixel'): só um render final por vez na máquina. Espera a vez; trava de processo morto é ignorada."""
    def __init__(s,quem,espera=3600): s.quem,s.espera=quem,espera
    def __enter__(s):
        t=time.time(); avisou=False
        while True:
            try: f=os.open(TRAVA,os.O_CREAT|os.O_EXCL|os.O_WRONLY); os.write(f,json.dumps(dict(pid=os.getpid(),quem=s.quem,desde=time.strftime('%H:%M:%S'))).encode()); os.close(f); return s
            except FileExistsError:
                try: d=json.load(open(TRAVA)); morto=not _vivo(d['pid'])
                except Exception: d={}; morto=os.path.exists(TRAVA) and time.time()-os.path.getmtime(TRAVA)>30
                if morto:
                    try: os.remove(TRAVA)
                    except OSError: pass
                    continue
                if not avisou: print('esperando a vez do render:',d,flush=True); avisou=True
                if time.time()-t>s.espera: raise TimeoutError('outro render não terminou')
                time.sleep(2)
    def __exit__(s,*a):
        try: os.remove(TRAVA)
        except OSError: pass

def vez(quem):
    """A vez da máquina (scheduler/) para o vídeo final: não roda ao lado do que não cabe junto. Pede-se depois da trava, para quem espera por ela não segurar uma vaga.
    A linha é a pixelstudio-final do scheduler/job-resources.json; dentro de uma vez já pedida, vale a de fora."""
    pasta=os.path.join(os.path.dirname(A),'scheduler'); sys.path.insert(0,pasta)
    try: import scheduler
    finally: sys.path.remove(pasta)
    # a linha da tabela é a da vertical; na horizontal, medido em 3 min de vídeo com 5 processos (24/12/2026): 1.929 MiB, e as memórias de desenho já no limite delas
    return scheduler.machine_turn('pixelstudio-final',f'{quem}: final do pixel art',declare=formato.escolhe(None,dict(ramMiB=2000)))

# cache: a chave de um plano junta o código das bases com tudo que o plano descreve, até o código das funções dele -----------------
PASTAS=('motor','gente','acervo','comandos')      # comandos/ não desenha: nunca muda a chave
_LIB=os.path.normcase(sysconfig.get_paths()['stdlib'])
def _no_estudio(f):
    """Pasta do estúdio em que o arquivo está (motor, gente, acervo...), '' para a porta de entrada e None para o que não é dele. Os exemplos da raiz contam como vídeo."""
    try: r=os.path.relpath(os.path.normcase(os.path.abspath(f or '<')),os.path.normcase(A)).split(os.sep)
    except ValueError: return None      # outra unidade de disco
    return (r[0] if r[0] in PASTAS else None) if len(r)>1 else '' if r[0] in ('estudio.py','salas.py','pecas.py') else None
def _de_fora(f):
    """O arquivo é do vídeo, e não do estúdio (que entra na chave pelos bytes) nem de uma biblioteca do Python."""
    if _no_estudio(f) is not None: return False
    f=os.path.normcase(os.path.abspath(f or '<')); return f.endswith('.py') and not f.startswith(_LIB) and 'site-packages' not in f
def _arquivo(x): return x.__code__.co_filename if isinstance(x,types.FunctionType) else getattr(x if isinstance(x,types.ModuleType) else sys.modules.get(getattr(x,'__module__','')),'__file__',None)
def _desc(x,h,visto,fundo=0):
    if fundo>16: return
    if isinstance(x,types.ModuleType): h.update(x.__name__.encode()+(open(_arquivo(x),'rb').read() if _de_fora(_arquivo(x)) else b'')); return      # nunca por dentro: um módulo guarda os outros que importou, e numpy nem se deixa percorrer
    if isinstance(x,np.ndarray): h.update(x.tobytes()); return
    if isinstance(x,(str,int,float,bool,type(None),bytes)): h.update(repr(x).encode()); return
    if id(x) in visto: h.update(b'@'); return
    visto.add(id(x))
    if isinstance(x,dict): [(_desc(k,h,visto,fundo+1),_desc(v,h,visto,fundo+1)) for k,v in x.items()]
    elif isinstance(x,(list,tuple)): h.update(b'['); [_desc(v,h,visto,fundo+1) for v in x]
    elif isinstance(x,(set,frozenset)): h.update(repr(sorted(map(repr,x))).encode())      # a ordem de um conjunto muda a cada processo
    elif isinstance(x,types.CodeType): h.update(x.co_code); [_desc(c,h,visto,fundo+1) for c in x.co_consts]; h.update(repr(x.co_names).encode())
    elif isinstance(x,types.MethodType): _desc(x.__func__,h,visto,fundo+1)
    elif isinstance(x,functools.partial): _desc([x.func,x.args,x.keywords],h,visto,fundo+1)
    elif isinstance(x,types.FunctionType):
        if not _de_fora(_arquivo(x)) and x.__module__!='__main__' and not x.__closure__: h.update(x.__qualname__.encode()); return
        _desc(x.__code__,h,visto,fundo+1); _desc(x.__defaults__,h,visto,fundo+1); _desc(x.__kwdefaults__,h,visto,fundo+1); [_desc(c.cell_contents,h,visto,fundo+1) for c in x.__closure__ or ()]
        nomes=set(); fila=[x.__code__]
        while fila: c=fila.pop(); nomes|=set(c.co_names); fila+=[k for k in c.co_consts if isinstance(k,types.CodeType)]
        for n in sorted(nomes):
            g=x.__globals__.get(n)
            if not isinstance(g,types.ModuleType): n in x.__globals__ and _desc(g,h,visto,fundo+1)
            else:      # desenhos.flor(...) num arquivo do vídeo; objetos.desenhos.flor(...), também
                fila,vistos=[g],[]
                while fila:
                    g=fila.pop()
                    if g in vistos or not _de_fora(_arquivo(g)): continue
                    vistos.append(g); Q=[getattr(g,k) for k in sorted(nomes) if hasattr(g,k)]; fila+=[q for q in Q if isinstance(q,types.ModuleType)]; [_desc(q,h,visto,fundo+1) for q in Q if not isinstance(q,types.ModuleType)]
    elif isinstance(x,type):
        h.update(x.__qualname__.encode())
        if _de_fora(_arquivo(x)): [_desc(getattr(v,'__func__',v),h,visto,fundo+1) for k,v in vars(x).items() if not k.startswith('__') or k=='__init__']; [_desc(b,h,visto,fundo+1) for b in x.__bases__]
    elif hasattr(x,'__dict__'): _desc(type(x),h,visto,fundo+1); [(h.update(k.encode()),_desc(v,h,visto,fundo+1)) for k,v in x.__dict__.items() if k not in ('_fundos','info','_leg','_linhas','_K','_indice','anota','de_proposito')]
    else: h.update(repr(type(x)).encode())
_COD=None
def _codigo():
    """O que todo vídeo usa: estudio.py, motor/ e gente/ inteiros e as salas aprovadas, que só são importadas na hora de desenhar."""
    global _COD
    if _COD is None:
        h=hashlib.sha1(); F=[os.path.join(A,'estudio.py')]+[os.path.join(d,f) for p in ('motor','gente') for d,_,L in os.walk(os.path.join(A,p)) for f in L if f.endswith('.py') and f not in ('render_.py','nomes.py','avisos_.py','folhas_.py')]
        d=os.path.join(A,'acervo','lugares'); F+=[os.path.join(d,f) for f in os.listdir(d) if f.startswith('sala_') and f.endswith('.py')]
        for f in sorted(F): h.update(os.path.relpath(f,A).replace(os.sep,'/').encode()+b'\0'); h.update(open(f,'rb').read())
        _COD=h.digest()
    return _COD
def _emprestado():
    """O que vale para o vídeo inteiro: os arquivos do acervo que ele importou, as telas e os personagens que registrou e as funções da base que trocou em memória."""
    import gente,rosto; h=hashlib.sha1(); M=[m for _,m in sorted(sys.modules.items()) if isinstance(m,types.ModuleType) and getattr(m,'__file__',None)]
    for f in sorted({m.__file__ for m in M if _no_estudio(m.__file__) =='acervo'}): h.update(open(f,'rb').read())
    visto=set(); _desc([gente.ELENCO,rosto.GENTE],h,visto)      # o vídeo pode registrar gente dele
    for m in M:
        if m.__name__=='__main__' or _no_estudio(m.__file__) in (None,'comandos') or m.__name__=='render_': continue
        for n,x in sorted(vars(m).items()):
            if n in ('AMBIENTES','EFEITOS','MOLDURAS','TRANSICOES') or n.startswith('__'): continue      # esses entram só nos planos que os usam
            for k,y in (sorted(x.items(),key=lambda q:repr(q[0])) if isinstance(x,dict) else [(n,x)]):
                for q in (y.values() if isinstance(y,dict) else [y]):
                    if isinstance(q,types.FunctionType) and _de_fora(_arquivo(q)): h.update(f'{n}.{k}'.encode()); _desc(q,h,visto)
    return h.digest()
def chaves(v):
    """Chave de cada plano. Calculada uma vez, antes de qualquer desenho: desenhar enche memórias dos módulos do vídeo e a chave sairia outra."""
    import salas,efeitos; v.monta()
    if v._K: return v._K
    r=[]; comum=_codigo()+_emprestado()+(repr(formato.FORMATO).encode() if formato.HORIZONTAL else b'')      # a chave do vertical é a de sempre
    for p in v.planos:
        h=hashlib.sha1(comum); _desc(p,h,set()); _desc(v.estilo,h,set())
        for q in [p]+list(p.quadros or []):
            if q.sala: _desc(salas.AMBIENTES[q.sala],h,set())
            for f in q.efeitos: _desc(efeitos.EFEITOS.get(f.tipo),h,set())
            _desc(efeitos.MOLDURAS.get(q.moldura),h,set())
        if p.entra: _desc(efeitos.TRANSICOES.get(p.entra[0]),h,set())
        r.append(h.hexdigest()[:16])
    v._K=r; return r
def _chave(v,K,p):
    """A chave do plano. A linha da legenda automática depende também do plano anterior: entra aqui, senão mexer nele deixaria este com a linha velha."""
    auto=isinstance(p.legenda,dict) and p.legenda.get('y')=='auto' and p.trechos
    return hashlib.sha1(f'{K[p.i]}{v.linha_legenda(p,0.)}'.encode()).hexdigest()[:16] if auto else K[p.i]
def _cache(v): return os.path.join(v.pasta,formato.CACHE,v.nome)
def _arq(v,K,n):
    p=v.em(n/QPS+1e-6); k=_chave(v,K,p); viz=''.join(_chave(v,K,v.planos[q.i-1])+_chave(v,K,q) for q in v.trocas_perto(n/QPS) if abs(n/QPS-q.ini)<=q.entra[1]/2)
    if viz: k=hashlib.sha1((k+viz).encode()).hexdigest()[:16]
    return os.path.join(_cache(v),f'{k}-{n-int(round(p.ini*QPS)):04d}.npz')
_V=None
def carrega(arquivo):
    """Importa o arquivo do vídeo e devolve o objeto Video dele (a variável `v` ou `video`)."""
    s=importlib.util.spec_from_file_location('video_'+os.path.basename(arquivo)[:-3],arquivo); m=importlib.util.module_from_spec(s); sys.modules[s.name]=m; sys.path.insert(0,os.path.dirname(arquivo)); s.loader.exec_module(m)
    return _do_modulo(m) or _sem_v(arquivo)
def _do_modulo(m): import estudio; return next((getattr(m,n) for n in ('v','video') if isinstance(getattr(m,n,None),estudio.Video)),None)
def _sem_v(arquivo): raise SystemExit(f'{arquivo}: não achei o vídeo numa variável `v` (ou `video`) deste arquivo. Cada processo do render abre o arquivo em que Video(...) foi chamado e procura por ela: crie o vídeo no arquivo que você roda, v=Video(...), e não num arquivo auxiliar nem dentro de uma função')
def _abre_nos_filhos(v):
    """Recusa já, com a causa, o vídeo que os processos do render não vão achar: neles o erro sairia como «processo encerrado de repente»."""
    M=[m for m in list(sys.modules.values()) if isinstance(m,types.ModuleType) and getattr(m,'__file__',None) and os.path.normcase(os.path.abspath(m.__file__))==os.path.normcase(v.arquivo)]
    if M and not any(_do_modulo(m) for m in M): _sem_v(v.arquivo)
def _com_o_pai():
    """Acaba junto com o processo que o criou: morto no meio (janela fechada, tarefa encerrada), ele deixaria estes desenhando ou parados, com a memória presa."""
    import multiprocessing,threading; pai=multiprocessing.parent_process()
    if pai: threading.Thread(target=lambda:(pai.join(),os._exit(1)),daemon=True).start()
def _inicia(arq,linhas={}): global _V; _com_o_pai(); baixa_prioridade(); _V=carrega(arq).monta(); _V._linhas.update(linhas)
def _faz(tarefa):
    ns,arqs=tarefa; t=time.time()
    for n,a in zip(ns,arqs):
        i=np.clip(np.round(_V.quadro(n)*255),0,255).astype(np.uint8); os.makedirs(os.path.dirname(a),exist_ok=True); tmp=f'{a[:-4]}.{os.getpid()}.tmp.npz'
        with open(tmp,'wb') as f: np.savez_compressed(f,i=i); f.flush(); os.fsync(f.fileno())      # no disco antes de ganhar o nome: se faltar luz, não sobra um desenho vazio com cara de pronto
        os.replace(tmp,a)
    return ns,time.time()-t
def _inteiro(a):
    """O desenho está no cache e foi escrito até o fim: o .npz é um zip, que acaba numa marca de 22 bytes. O que ficou pela metade é feito de novo."""
    try:
        with open(a,'rb') as f: f.seek(-22,2); return f.read(4)==b'PK\5\6'
    except OSError: return False      # não existe, ou é menor que isso
def desenhos(v,ns,procs=2,mudo=False):
    """Garante no cache os desenhos ns e devolve {n: arquivo}. Diz quantos faltam antes de começar; o que ficar pronto não se perde."""
    from concurrent.futures import ProcessPoolExecutor,as_completed
    K=chaves(v); R={n:_arq(v,K,n) for n in ns}; falta=[n for n in ns if not _inteiro(R[n])]; t=time.time(); pedidos=procs
    if falta:
        _abre_nos_filhos(v)
        # lotes do mesmo plano: quem tem câmera parada calcula o fundo uma vez só
        L=[]; at=[]
        for n in falta:
            if at and (len(at)>=10 or v.em(at[-1]/QPS+1e-6) is not v.em(n/QPS+1e-6)): L.append(at); at=[]
            at.append(n)
        L.append(at); procs=max(1,min(procs,len(L))); vivo=sys.stdout.isatty(); marco=.25
        mudo or print(f'faltam {len(falta)} de {len(ns)} desenhos ({len(ns)-len(falta)} já prontos); {procs} processo{"s" if procs>1 else ""}',flush=True)
        with formato.para_os_filhos(),ProcessPoolExecutor(procs,initializer=_inicia,initargs=(v.arquivo,{k:y for k,y in v._linhas.items() if isinstance(k,int)})) as ex:
            feitos=0; Q=[ex.submit(_faz,(l,[R[n] for n in l])) for l in L]
            for f in as_completed(Q):
                if f.exception(): [q.cancel() for q in Q]      # senão o erro só apareceria depois de desenhar todo o resto
                feitos+=len(f.result()[0]); u=feitos/len(falta); q=time.time()-t; linha=f'{feitos}/{len(falta)} desenhos, {q:.0f}s, faltam uns {q/u-q:.0f}s'
                if mudo: continue
                if vivo: print('\r'+linha+'   ',end='',flush=True)
                elif u>=marco: print(linha,flush=True); marco=u+.25
        mudo or not vivo or print()
    # O cache já tinha o bastante para abrir menos processos que os pedidos, ou nenhum: a memória desta rodada não é a de um vídeo desenhado inteiro
    if len(falta)<len(ns) and (not falta or procs<pedidos) and (S:=sys.modules.get('scheduler')): S.note_reused()
    return R
def le(a):
    i=np.load(a)['i']
    if i.shape[:2]!=(H,W): raise formato.FormatoErrado(f'{a} tem {i.shape[1]}x{i.shape[0]} e este vídeo é {formato.NOME}, {W}x{H}: desenho de outro formato')
    return i
def limpa(v,R):
    """Tira do cache os desenhos que o vídeo atual não usa mais."""
    d=_cache(v); vivos={os.path.basename(a) for a in R.values()}
    if os.path.isdir(d): [os.remove(os.path.join(d,f)) for f in os.listdir(d) if f.endswith('.npz') and f not in vivos]
def _livre(a):
    """O próprio nome ou, se já houver um arquivo ali, nome-2, nome-3...: um vídeo entregue nunca é trocado por outro."""
    b,e=os.path.splitext(a); n=2; c=a
    while os.path.exists(c): c=f'{b}-{n}{e}'; n+=1
    return c
def _carimba(i,texto):
    """O texto numa tarja no alto, à esquerda, por cima de uma cópia do desenho (uint8): é só da prévia."""
    import fonte; m=fonte.escreve(texto); i=i.copy(); h,w=m.shape; i[2:4+h,2:6+w]=(17,18,25); i[3:3+h,4:4+w][m]=(255,217,102); return i
# o ffmpeg 9 grava só a matriz: os quadros crus chegam sem primárias nem transferência e valem mais que as opções da saída. O filtro escreve as três no fluxo pronto, sem recodificar
CORES='h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1'
def mp4(v,saida=None,procs=5,escala=ZOOM,t0=0.,t1=None,trancar=True,numeros=False,som=None,mega=None):
    if escala not in range(formato.PREVIA[0],ZOOM+1): raise SystemExit(f'escala: de {formato.PREVIA[0]} a {ZOOM}')
    if som and not os.path.isfile(som): raise SystemExit(f'som: não achei {som}')
    v.monta(); a=int(round(t0*QPS)); b=v.n if t1 is None else min(v.n,int(round(t1*QPS))); saida=saida or os.path.join(v.pasta,v.nome+'.mp4'); T=time.time()
    def vai():
        R=desenhos(v,list(range(a,b)),procs); N=int(round((b-a)/QPS*30)); tmp=saida+'.parcial.mp4'; taxa=int(max(float(mega)*8000/max(N/30,.1)*.92-(96 if som else 0),60)) if mega else 0
        # yuv444 perderia compatibilidade; no final (6x, ou 4x na horizontal) cada pixel é um bloco par, então 4:2:0 não borra a cor
        P=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-',*(['-ss',f'{a/QPS:.3f}','-i',som,'-map','0:v','-map','1:a','-c:a','aac','-b:a','96k','-af','apad','-t',f'{N/30:.3f}'] if som else []),'-vf',f'scale={W*escala}:{H*escala}:flags=neighbor:out_color_matrix=bt709:out_range=tv','-c:v','libx264','-preset','medium','-crf','14' if escala==ZOOM else '20',*(['-maxrate',f'{taxa}k','-bufsize',f'{taxa*2}k'] if mega else []),'-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-bsf:v',CORES,'-threads','4','-movflags','+faststart',tmp],stdin=subprocess.PIPE,**BAIXA)
        ant=-1
        for f in range(N):
            n=min(b-1,a+f*QPS//30)
            if n!=ant: q=le(R[n]); q=(_carimba(q,f'p{v.em(n/QPS+1e-6).i+1}  {n/QPS:.1f}s') if numeros else q).tobytes(); ant=n
            P.stdin.write(q)
        P.stdin.close()
        if P.wait(): raise RuntimeError('ffmpeg falhou')
        os.replace(tmp,saida)
        if a==0 and b==v.n: limpa(v,R)
    if trancar:
        with trava(v.nome),vez(v.nome): vai()
    else: vai()
    if a==0 and b==v.n: tempos(v,saida[:-4]+'-tempos.json')
    print(f'{saida}  {(b-a)/QPS:.1f}s de vídeo em {time.time()-T:.0f}s, {os.path.getsize(saida)/1e6:.1f} MB'); return saida
def tempos(v,saida):
    """Onde cada fala e cada plano caem no vídeo, em segundos: é o que a mixagem das vozes precisa."""
    F={}
    for p in v.monta().planos:
        for f,ta,tb,ini in p.trechos: d=F.setdefault(f.id,dict(id=f.id,quem=f.quem,texto=f.texto,ini=round(p.ini+ini-ta,3),dur=f.dur))
    json.dump(dict(video=v.nome,**(dict(formato=formato.NOME) if formato.HORIZONTAL else {}),dur=round(v.dur,3),falas=list(F.values()),planos=[dict(plano=p.i+1,ini=round(p.ini,3),dur=round(p.dur,3),sala=p.sala,entra=p.entra and p.entra[0]) for p in v.planos]),open(saida,'w',encoding='utf8'),ensure_ascii=False,indent=1)
def folha(v,saida=None,t0=0.,t1=None,n=24,procs=2,zoom=None,cols=None,passo=None):
    """Folha de quadros para olhar com Read: n quadros entre t0 e t1 (ou um a cada `passo` desenhos), com o tempo e o plano em cada um."""
    import fonte; v.monta(); t1=v.dur if t1 is None else t1; a,b=int(round(t0*QPS)),max(int(round(t0*QPS))+1,min(v.n,int(round(t1*QPS)))); ns=list(range(a,b,passo)) if passo else sorted({int(x) for x in np.linspace(a,b-1,min(n,b-a)).round()}); R=desenhos(v,ns,procs)
    muitos=len(ns)>formato.escolhe(8,4); cols=cols or min(len(ns),formato.escolhe(8,4) if muitos else formato.escolhe(8,2)); zoom=zoom or (1 if muitos else 2); L=[]      # na horizontal cada quadro tem 480 de largura: menos por fila
    for k in ns:
        i=le(R[k]).astype(np.float32)/255; i=i.repeat(zoom,0).repeat(zoom,1); p=v.em(k/QPS+1e-6); m=fonte.escreve(f'{k/QPS:.2f}  p{p.i+1}'); f=np.zeros((14,i.shape[1]+4,3),np.float32)+.1; f[1:13,2:2+m.shape[1]][m]=(1,.85,.4); L.append(np.concatenate([f,np.pad(i,((0,2),(2,2),(0,0)),constant_values=.1)],0))
    while len(L)%cols: L.append(np.zeros_like(L[0])+.1)
    saida=saida or os.path.join(v.pasta,v.nome+'-folha.png'); write(saida,np.concatenate([np.concatenate(L[i:i+cols],1) for i in range(0,len(L),cols)],0)); print(saida,len(ns),'quadros'); return saida
# a folha que se aprova antes de animar ------------------------------------------------------------------------------------
def instante(v,p):
    """O segundo do plano que melhor o resume: longe das transições, com fala no meio, ação já feita e letra já escrita. Plano(chave=...) manda."""
    from gente import NOMES,PROPRIOS,acoes_de
    ult=p.dur-1/QPS
    if p.chave is not None: return min(max(p.quando(p.chave),0.),ult)
    prox=v.planos[p.i+1] if p.i+1<len(v.planos) else None; a=p.entra[1]/2 if p.entra and p.i else 0.; b=p.dur-(prox.entra[1]/2 if prox and prox.entra else 0.); melhor=(-1e9,p.dur/2)
    for i in range(int(round(p.dur*QPS))):
        t=i/QPS; nota=-abs(t/p.dur-.55)-(5 if t<a or t>=b else 0)
        for F,ta,tb,ini in p.trechos:
            u=(t-ini)/max(tb-ta,.01)
            if 0<=u<1: nota+=1.2-abs(u-.5)
        for q in [p]+list(p.quadros or []):
            for at in q.atores:
                if not valor(at.visivel,t,q): continue
                acao=_acao(q,at,t)[0]; nota+=.1
                if acao not in ('parado','em_pe') and (at.quem not in PROPRIOS or PROPRIOS[at.quem]['passagem']): nota+=.5*min(1.,(t-_desde(q,at.acao,t))/max(.4*acoes_de(at.quem).get(NOMES.get(acao,acao),{}).get('dur',1.),.1))
            for x in q.textos: d=t-q.quando(x.ini); nota+=.4 if d>=(len(x.texto)/28 if x.entra=='letras' else .2) and (x.fim is None or t<q.quando(x.fim)) else 0
            for x in q.baloes: nota+=.4 if t>=q.quando(x.ini)+.2 and (x.fim is None or t<q.quando(x.fim)) else 0
            for x in q.efeitos: nota+=.15 if x.ini and t>=q.quando(x.ini)+.1 and (x.fim is None or t<q.quando(x.fim)) else 0
        melhor=max(melhor,(nota,t))
    return min(melhor[1],ult)
def _num(x,c=1): return f'{x:.{c}f}'.replace('.',',')
def quadros(v,saida=None,p0=1,p1=None,procs=2,cols=formato.escolhe(3,2),zoom=formato.escolhe(3,2),linhas=formato.escolhe(3,4)):
    """Um quadro por plano, em folhas de `cols` x `linhas` feitas para o celular: número do plano, começo, duração e, embaixo, a fala inteira."""
    import fonte; v.monta(); cols=min(max(cols,1),3); P=[p for p in v.planos if p0<=p.i+1<=(p1 or len(v.planos))]; N={p.i:min(v.n-1,int(round((p.ini+instante(v,p))*QPS))) for p in P}
    R=desenhos(v,sorted(set(N.values())),procs); FUNDO=(.07,.07,.10); u=formato.escolhe(zoom,zoom+1); M=6*u; larg=W*zoom; T=u+2; topo=24*u; amb,clara,cinza=(1,.80,.38),(.95,.92,.85),(.62,.60,.62); C=[]
    def escreve(i,s,x,y,z,cor): m=fonte.escreve(s).repeat(z,0).repeat(z,1); m=m[max(0,-y):max(0,i.shape[0]-y),:max(0,i.shape[1]-x)]; y=max(y,0); i[y:y+m.shape[0],x:x+m.shape[1]][m]=cor; return x+m.shape[1]
    for p in P:
        L=[]
        for F,ta,tb,ini in p.trechos:
            w=F.texto.split(); k=[q for q,(a,b) in zip(w,F.palavras) if ta-1e-6<=(a+b)/2<tb+1e-6]; s=('... ' if ta>0 else '')+' '.join(k)+(' ...' if tb<F.dur-1e-6 and not k[-1].endswith(('...','…')) else ''); quem=F.quem.replace('_',' ').upper()+':'
            L+=[(quem,amb)]+[(' '.join(s.split()[j] for j in l),clara) for l in fonte.quebra(s,larg//T)]
        C.append((p,L or [('(sem fala)',cinza)]))
    base=saida or os.path.join(v.pasta,v.nome+'-quadros.png'); raiz,ext=os.path.splitext(base); por=cols*linhas; folhas=[C[i:i+por] for i in range(0,len(C),por)]; S=[]
    for f,cel in enumerate(folhas):
        B=[]
        for i in range(0,len(cel),cols):
            fila=cel[i:i+cols]; alt=topo+H*zoom+max(len(L) for _,L in fila)*12*T+8*u; b=np.zeros((alt,cols*(larg+M)+M,3),np.float32)+FUNDO
            for j,(p,L) in enumerate(fila):
                x=M+j*(larg+M); escreve(b,f'dura {_num(p.dur)} s',escreve(b,_num(p.ini)+' s',escreve(b,str(p.i+1),x,-2*u,T+2,amb)+5*u,3*u,T,clara)+6*u,3*u,T,cinza)
                q=le(R[N[p.i]]).astype(np.float32)/255; b[topo:topo+H*zoom,x:x+larg]=q.repeat(zoom,0).repeat(zoom,1)
                for k,(s,cor) in enumerate(L): escreve(b,s,x,topo+H*zoom+2*u+k*12*T,T,cor)
            B.append(b)
        cab=np.zeros((25*u,cols*(larg+M)+M,3),np.float32)+FUNDO; escreve(cab,f'{v.nome}   {_num(v.dur)} s, {len(v.planos)} planos   folha {f+1} de {len(folhas)}',M,3*u,T,cinza)
        a=base if len(folhas)==1 else f'{raiz}-{f+1}{ext}'; write(a,np.concatenate([cab]+B,0)); S.append(a); print(a,f'planos {cel[0][0].i+1} a {cel[-1][0].i+1}')
    return S

# conferência ----------------------------------------------------------------------------------------------------------
def _constantes(x):
    """Os valores que dá para saber sem rodar: o fixo ou o de cada quadro-chave."""
    return [q for k in x for q in _constantes(k[1])] if _eh_chaves(x) else [] if callable(x) or x is None else [x]
def revisa(v):
    """O que dá para acusar sem desenhar nada: duração fora do alvo, fala esquecida, palavra que não cabe, expressão ou ação que não existe."""
    import fonte,gente,rosto,salas; v.monta(); av=[]
    if v.alvo and not v.alvo[0]<=v.dur<=v.alvo[1]: av.append(f'o vídeo tem {_num(v.dur)} s, fora do alvo de {v.alvo[0]} a {v.alvo[1]} s')
    usadas={f.split('#')[0] for p in v.planos for f in p.falas}; av+=[f'fala {i} não aparece em nenhum plano' for i in v.tab if i not in usadas]
    for p in v.planos:
        n=f'plano {p.i+1}'; av+=filter(None,[avisos_.esticado(p)]); av+=[f'{n}: a fala {i} tem {k} letras e fica {_num(s)} s: sem voz, ninguém lê a tempo; dê a ela uns {_num(k/legenda_.LE)} s' for i,s,k in legenda_.corrida(p)]
        for q in [p]+list(p.quadros or []):
            av+=[f'{n}: {x} tem duas sombras, a comum e a projetada: ponha sombra=False no Ator' for x in sombra_.duplas(q)]
            if q.sala in salas.AMBIENTES and salas.sala(q.sala).camera_emprestada and not (isinstance(q.camera,dict) and 'cx' in q.camera): av.append(f'o lugar {q.sala!r} ainda não tem câmera própria para a tela horizontal: sai com a da vertical, e o enquadramento é seu (camera=dict(cx=..., f=..., ...))')
            if q.sala is not None and q.sala not in salas.AMBIENTES: av.append(f'{n}: o lugar {q.sala!r} não existe; há {sorted(salas.AMBIENTES)}')
            for a in q.atores:
                def acoes(x): return [nome_acao(c) for c in _constantes(x)]
                if not gente.existe(a.quem): av.append(f'{n}: não conheço o personagem {a.quem!r}'); continue
                av+=[f'{n}: a expressão {e!r} de {a.nome} não existe; há {gente.expressoes()}' for e in _constantes(a.expressao) if e not in gente.expressoes()]
                A_=gente.acoes_de(a.quem); av+=[f'{n}: {a.nome} não tem a ação {c!r}' for c in acoes(a.acao) if gente.NOMES.get(c,c) not in A_]
            for c in q.close: av+=[f'{n}: a expressão {e!r} de {c.nome} não existe em Close; há {rosto.expressoes()}' for e in _constantes(c.expressao) if e not in rosto.expressoes()]
            for x in q.textos:
                for l in x.texto.split('|'):
                    tam=efeitos.LETRA[x.tam]; g=fonte.largura(l,tam,x.negrito) if '|' in x.texto else max((fonte.largura(w,tam,x.negrito) for w in l.split()),default=0)
                    if g>W-8: av.append(f'{n}: {l!r} não cabe em tam={x.tam!r}')
        av+=[f'{F.id}: a palavra {w!r} não cabe na legenda' for F,*_ in p.trechos for w in F.texto.split() if fonte.largura(w,efeitos.LETRA['p'])>efeitos.LEG.cabe]
    return list(dict.fromkeys(av))
def _dentro(k,cx): a,b,c,d=max(int(cx[1]),0),min(int(np.ceil(cx[3])),H),max(int(cx[0]),0),min(int(np.ceil(cx[2])),W); return float(k[a:b,c:d].mean()) if b>a and d>c else 0.
def _olha(p,info,leg,diz,caindo=()):
    """Os avisos de uma cena já desenhada. leg = retângulo da legenda; caindo = textos ainda no meio da entrada."""
    for a,cx,_ in caixas.na_tela(info,p.divisao):
        if leg and cx and caixas.toca(leg,cx): diz(f"a legenda cobre o rosto de {a['nome']}: use legenda='auto' ou legenda=dict(y=...)")
    for q in info.get('quadros',[info]):
        for a in q['atores']:
            for tipo,k in q.get('tapa',()):
                if a.get('vista')!='costas' and _dentro(k,caixas.rosto(a,q))>.2: diz(f"o efeito {tipo!r} cobre o rosto de {a['nome']}")
    for q in info.get('quadros',[info]):
        for nome,m in q.get('soterrados',()): diz(f"o desenho solto {nome!r} está {_num(m*100,0)} cm por baixo de uma superfície e não aparece: corrija o y ou use Solto(apoiado=True)")
        if q.get('fio') is not None:
            k=q['fio'].copy()
            for a in q['atores']:
                if a.get('close'): x0,y0,m=a['tela']; h,w=m.shape; a0,b0,c0,d0=max(y0,0),min(y0+h,H),max(x0,0),min(x0+w,W); a0<b0 and c0<d0 and np.logical_and(k[a0:b0,c0:d0],~m[a0-y0:b0-y0,c0-x0:d0-x0],out=k[a0:b0,c0:d0])      # o close pode estar inteiro fora da tela: entra depois
            if k.sum()>7: diz("no fundo do close o lustre perde o fio e vira pedaços: use Close(lustre='inteiro') ou Close(lustre='sem')")
    for q in info.get('quadros',[info]):
        if q.get('S') is not None and avisos_.sem_parede(q['S'],q['cam'],q['prof'])>40: diz('a câmera mostra o vazio onde seria a parede da direita: comodo só a cria sozinho quando dir < 3; peça comodo(parede_dir=True) na sala')
    if 'quadros' in info: return      # tela dividida: corte de borda ali é normal
    for oque,texto,k in info['letras'] if formato.HORIZONTAL else ():
        l,c=np.where(k); T=formato.TEXTO
        if len(l) and texto not in caindo and (c.min()<T.x0-4 or c.max()>=T.x1+4 or l.min()<T.y0-4 or l.max()>=T.y1+4): diz(f'{oque} {texto!r} passa da margem da tela horizontal ({T.x0} a {T.x1} de largura, {T.y0} a {T.y1} de altura)')
    for a in info['atores']:
        cx=caixas.rosto(a,info); nome=a['nome']
        for oque,texto,k in info['letras']:
            if a.get('vista')!='costas' and _dentro(k,cx)>.06: diz(f"o texto {texto!r} atravessa o rosto de {nome} ao cair: use entra='cai_livre'" if caindo and oque=='o texto' and texto in caindo else f'{oque} {texto!r} cobre o rosto de {nome}')
        if a.get('close') or p.corte_ok or a.get('entra_em_cena'): continue
        X,Y,z=info['cam'].ve(a['p']); x0,y0=int(round(X-a['ancora'][0])),int(round(Y-a['ancora'][1])); l,c=np.where(a['m']); l,c=l+y0,c+x0; ve=(c>=0)&(c<W)&(l>=0)&(l<H); fora=1-ve.mean()
        if fora>.75: diz(f'{nome} está quase todo fora do quadro ({fora*100:.0f}%)'); continue
        if cx[1]<-4 or cx[0]<-6 or cx[2]>W+6: diz(f'a cabeça de {nome} está cortada')
        l,c=l[ve],c[ve]; cob=info['movel'][l,c]<=z+a.get('dz',0.)-.02; r=(l>=cx[1])&(l<=cx[3])&(c>=cx[0])&(c<=cx[2])
        if r.any() and cob[r].mean()>.4: diz(f'um móvel cobre o rosto de {nome} ({cob[r].mean()*100:.0f}%)')
        elif cob.mean()>.7: diz(f'um móvel cobre quase todo o corpo de {nome} ({cob.mean()*100:.0f}%)')
def _placas(info,letra):
    """Junta em `letra` o maior tamanho que cada texto de placa teve: basta ler uma vez no plano. Placa vista quase de perfil não é para ler e não entra."""
    for q in info.get('quadros',[info]):
        for texto,linhas,a,l,parte,_ in q.get('placas',()):
            if linhas is None: continue      # tela, cartaz ou folha: só a legenda usa
            if parte>.5 and l>.4*a: letra[texto]=max(letra.get(texto,(0,0)),(min(a,l*1.3),linhas))
def _miuda(letra):
    """O aviso das placas do plano que ninguém consegue ler: cada pixel da letra tem de ganhar perto de um pixel da tela."""
    M=[(t,m,n) for t,(m,n) in letra.items() if m<.9]
    return ['letra de placa pequena demais para ler: '+', '.join(f'{t!r} com {_num(n*m)} px (precisa de {n})' for t,m,n in M)+': aumente a placa (`alt`), chegue a câmera ou use Plano(letra_ok=True)'] if M else []
def desliza(v,p):
    """[(nome, ação, começo, metros)] de quem muda de lugar numa ação que não dá passos, com os pés à vista. Salto (a altura também muda) não conta, nem Ator(desliza_ok=True)
    ou Ator(anda='parado'...), em que o vídeo pediu para não andar."""
    from estudio import sala,_redondo
    import gente; R=[]; S=sala(p.sala)
    for a in p.atores:
        PA=gente.PASSO.get(a.quem,{})
        if a.desliza_ok or a.anda not in PA: continue
        onde=lambda t:(*a.onde(t,p),float(valor(a.y,t,p))); at=[]
        def fecha():
            soma=sum(d for _,d,_,_ in at)
            if soma<.25 or (len(at)<4 and soma<.5): return      # os 2 ou 3 desenhos em que o passo vira outra ação, ou o corpo cai na cadeira, não se leem como deslize
            t,_,acao,(c,l,z)=at[len(at)//2]      # atrás de um móvel ninguém vê os pés
            if v.fundo(S,v.camera(p,t,S),_redondo(valor(p.estado,t,p)))['T'][min(H-1,max(0,int(l)-2)),min(W-1,max(0,int(c)))]>z-.02: R.append((a.nome,acao,at[0][0],soma))
        for i in range(1,int(round(p.dur*QPS))):
            t=i/QPS; q0,q1=onde(t-1/QPS),onde(t); d=float(np.hypot(q1[0]-q0[0],q1[1]-q0[1])); cam=v.camera(p,t,S); c,l,z=cam.ve((q1[0],q1[2],q1[1])); acao=atua(p,a,t,cam.giro)[0]
            if valor(a.visivel,t,p) and d*QPS>.12 and abs(q1[2]-q0[2])<.02 and acao not in PA and z>.35 and 0<=c<W and l<H-2:
                if at and at[-1][2]!=acao: fecha(); at=[]
                at.append((t,d,acao,(c,l,z)))
            else: fecha(); at=[]
        fecha()
    return R
def confere(v,procs=2,so=None):
    """Acusa o que costuma dar errado e devolve a lista. so = números dos planos, de 1 em diante (None = todos). O que é de propósito se cala com Plano(corte_ok=True),
    Plano(parado_ok=True), Ator(entra_em_cena=True), Ator(desliza_ok=True), Efeito(rosto_ok=True) e Plano(letra_ok=True); qualquer outro, com Plano(de_proposito=['pedaço do aviso'])."""
    v.monta(); print(f'duração total: {v.dur:.1f}s em {len(v.planos)} planos'); chaves(v)      # antes de montar qualquer sala, senão a chave do cache sai outra
    import nomes; av=avisos_.Avisos(v,so); [av.poe(a) for a in revisa(v)+nomes.erros(v)]; sys.stdout.flush(); v.anota=True; P=[p for p in v.planos if not so or p.i+1 in so]
    try:
        for p in P:
            T={.05,p.dur/2,p.dur-.05}; achou={}; letra={}
            for x in p.textos: T|={p.quando(x.ini)+q*((getattr(x,'dura',None) or .2)/.2) for q in (.01,.09) if x.entra=='cai'}
            for x in list(p.textos)+list(p.baloes): a=p.quando(x.ini); b=p.dur if x.fim is None else p.quando(x.fim); T|={(a+b)/2,max(a,b-.05)}
            for x in [e for q in [p]+list(p.quadros or []) for e in q.efeitos if not e.rosto_ok]: a=p.quando(x.ini); b=p.dur if x.fim is None else p.quando(x.fim); T|={min(a+.2,(a+b)/2),(a+b)/2}
            for u in sorted({round(min(max(t,0.),p.dur-.02),2) for t in T}): v._leg=None; img=v.cena(p,u); info=v.info; v.legenda(img,p,u); _olha(p,info,v._leg,lambda m:achou.setdefault(m.split(' (')[0],(m,[]))[1].append(u),[x.texto for x in p.textos if x.entra=='cai' and 0<=u-p.quando(x.ini)<.13*((getattr(x,'dura',None) or .2)/.2)]); _placas(info,letra)
            for m in _miuda(letra) if not p.letra_ok else (): achou[m]=(m,[p.dur/2])
            for m,us in achou.values(): av.poe(f'plano {p.i+1}, em {"; ".join(map(_num,us))} s: {m}')
            for q in [p]+list(p.quadros or []):
                for nome,acao,t,m in desliza(v,q) if q.sala else (): av.poe(f"plano {p.i+1}, em {_num(t)} s: {nome} desliza {_num(m)} m em {acao!r}, sem dar passos: ande antes de {acao!r} ou use Ator(desliza_ok=True)")
            if p.sala and not p.quadros:
                from salas import sala
                S=sala(p.sala)
                for u in np.linspace(0,p.dur,5):
                    c=v.camera(p,u,S)
                    if S.livre and not all(S.livre[e][0]<=getattr(c,e)<=S.livre[e][1] for e in 'xyz'): av.poe(f'plano {p.i+1}: a câmera sai do lugar em {u:.1f}s ({c})'); break
    finally: v.anota=False
    # por último o que precisa de todos os desenhos: assim os avisos de cima não se perdem se o tempo acabar
    N=[n for n in range(v.n) if not so or v.em(n/QPS+1e-6).i+1 in so]; R=desenhos(v,N,procs); ant=None; parado=0; onde=None
    for n in N:
        if onde is not None and onde!=n-1: ant=None; parado=0      # o plano pedido não é o seguinte: a conta recomeça
        t=n/QPS; p=v.em(t+1e-6); i=le(R[n]); k=i.copy(); y=int(v.linha_legenda(p,t-p.ini)); k[max(0,y-efeitos.LEG.cima-2):y+efeitos.LEG.passo+efeitos.LEG.alto+efeitos.LEG.baixo]=0      # a legenda mexendo não conta como movimento
        mov=ant is not None and (ant!=k).any(-1).sum()>25; parado=0 if mov or p.parado_ok else parado+1; ant=k; onde=n
        if parado==int(2.5*QPS)+1: av.poe(f'{t:.1f}s (plano {p.i+1}): mais de 2,5 s sem nada mexer',p.i+1)
    return av.fecha()
def main(v,argv=None):
    a=list(sys.argv[1:] if argv is None else argv) or ['folha']; baixa_prioridade(); c=a[0]; r=[float(x) for x in a[1:] if x.replace('.','',1).isdigit()]; op=dict(x.split('=',1) for x in a[1:] if '=' in x); k=dict(saida=op['saida']) if op.get('saida') else {}; procs=max(1,int(op.get('procs',5 if c=='final' else 2))); t=dict(t0=r[0] if r else 0.,t1=r[1] if len(r)>1 else None)
    if c=='folha': folha(v,n=int(op.get('n',24)),passo=int(op['passo']) if 'passo' in op else None,zoom=int(op['zoom']) if 'zoom' in op else None,procs=procs,**t,**k)
    elif c=='quadros': quadros(v,p0=int(r[0]) if r else 1,p1=int(r[1]) if len(r)>1 else int(r[0]) if r else None,procs=procs,**(dict(cols=int(op['cols'])) if 'cols' in op else {}),**k)
    elif c=='quadro': i=v.quadro(int(round((r[0] if r else 0)*QPS))); s=op.get('saida') or os.path.join(v.pasta,v.nome+'-quadro.png'); write(s,i,3); print(s)
    elif c=='previa': mp4(v,op.get('saida') or os.path.join(v.pasta,v.nome+'-previa.mp4'),procs=procs,escala=int(op.get('escala',formato.PREVIA[1])),trancar=False,numeros=op.get('numeros','').lower() in ('1','sim'),som=op.get('som'),mega=float(op['mega'].replace(',','.')) if 'mega' in op else None,**t)
    elif c=='final':
        quer=op.get('saida') or os.path.join(v.pasta,v.nome+'.mp4'); vai=_livre(quer); print(f'vai gravar {vai}'+(f': {os.path.basename(quer)} já existe e fica como está' if vai!=quer else ''),flush=True); mp4(v,vai,procs=procs)
    elif c=='confere': confere(v,procs,avisos_.pede([x for x in a[1:] if '=' not in x],len(v.monta().planos),c))
    elif c=='movimento': import folhas_; folhas_.movimento(v,avisos_.pede([x for x in a[1:] if '=' not in x],len(v.monta().planos),c),procs=procs,corte=op.get('corte'),zoom=int(op.get('zoom',0)),**k)
    elif c=='planos':
        import nomes; v.monta(); [print(f'p{p.i+1:<2} {p.ini:6.2f} +{p.dur:5.2f}  {p.sala or "-":<14} {",".join(p.falas)}') for p in v.planos]; print(f'total {v.dur:.2f}s'); R=avisos_.Avisos(v); [R.poe(x) for x in revisa(v)]; E=nomes.erros(v); [print('ERRO '+x) for x in E]
        if E: sys.exit(f'{len(E)} erro{"s" if len(E)>1 else ""} de nome: corrija antes de desenhar')
    else: print(__doc__)
