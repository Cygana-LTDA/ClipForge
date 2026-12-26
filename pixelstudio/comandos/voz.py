"""As vozes no vídeo: mede cada fala gravada e mistura vozes, trilha e efeitos. Um áudio por fala, com o id no nome: <id>.wav.
  python comandos/voz.py medir <pasta do vídeo> <pasta dos áudios> [--nome N]
  python comandos/voz.py mixar <video.mp4> <tempos.json> <pasta dos áudios> <saida.mp4> [--trilha x.wav] [--volume-trilha dB] [--efeitos lista.json] [--cama]
  python comandos/voz.py cortar <pasta do vídeo> <bloco.wav> <ouvido.json> <quem> <pasta de saída nova> [--dose 0.25] [--nome N]
  python comandos/voz.py robo <entrada.wav> <saida.wav> --dose 0.25
medir grava uma versão nova das falas (<nome>.falas-v2.json, -v3...), com dur_s e, se houver <id>.palavras.json ([[ini, fim], ...] em segundos do áudio), as
palavras. O vídeo passa a usá-la: rode `video.py final` de novo antes de mixar. mixar usa o arquivo de tempos que o final grava ao lado do mp4.
lista.json: [{"som": "gaivota:duas", "plano": 4, "em": 0.3}, {"arquivo": "porta.wav", "em": 3.2, "volume_db": -6}, {"trilha_some": [20.1, 21.4]},
  {"fala": "x-f03", "volume_db": 4}, {"personagem": "grilo", "voz": {"lugar": "rua", "distancia": "longe", "lado": -0.4}}, {"fala": "x-f07", "voz": {"lugar": "ouvido"}}]
  som é do acervo (comandos/acervo.py listar --tipo som), gerado na hora; arquivo é um WAV, relativo à própria lista. Com plano, em conta do começo do plano.
  Tudo o que uma linha aceita (presa a uma fala, repetida, fundo, cede_db, silencio) está em som/pista.py. trilha_some cala a música naquele trecho;
  fala sobe ou desce só aquela gravação. Nada é igualado sozinho: uma fala bem mais alta ou mais baixa que as outras vira aviso, com a linha pronta, e quem decide é quem ouve,
  porque sussurro e grito são assim de propósito.
  voz põe a gravação num lugar (som/espaco.py): ouvido, sala pequena, sala média, rua ou estação; perto, média, longe ou metros; lado de -1 a 1. Vale para o personagem, e a fala
  que diz o lugar vence; "lugar": "nenhum" a deixa como foi gravada. Sem voz na lista, o som é o de sempre. O eco passa do fim da fala, e nada muda de tempo.
--cama: a música foi composta para este vídeo e os volumes da lista foram acertados com ela (comandos/sons.py compor): as duas andam juntas, na força da voz, e
  descem 10 dB embaixo de cada fala. Sem --cama, a trilha é uma faixa qualquer: repete se for curta, e só ela desce. Vídeo sem voz: escreva - no lugar da pasta dos áudios.
cortar separa um bloco, com todas as falas de um personagem em ordem, em <id>.wav e <id>.palavras.json, prontos para medir. ouvido.json são as palavras que o Whisper
  ouviu no bloco, [["palavra", ini, fim], ...] em segundos; se uma não bater com o roteiro, nada é gravado. O bloco inteiro recebe um volume só: a diferença entre as falas fica.
robo põe um toque de robô na voz (som/robo.py); em cortar, é a mesma --dose. Vai de 0 a 1: 0.25 é leve, 0.45 é médio. Sem --dose, cortar deixa a voz como veio.
Nada é sobrescrito."""
import os,sys,re,json,argparse,subprocess,tempfile,math,contextlib,wave,unicodedata
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'): os.environ.setdefault(_k,'1')      # antes do numpy: cada linha de execução que ele abre reserva memória
import numpy as np
TAXA=48000; ALVO=-14.; PICO=-1.5      # LUFS e dBTP que as redes esperam
CAMA=-16.      # LUFS da música quando os volumes de uma lista foram acertados com ela (comandos/sons.py compor)
BAIXA=dict(creationflags=0x4000) if os.name=='nt' else {}
class Erro(Exception): pass
def _roda(*c,entrada=None):
    r=subprocess.run(c,input=entrada,stdin=subprocess.DEVNULL if entrada is None else None,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**BAIXA)
    if r.returncode: raise Erro(f'{c[0]} falhou: '+r.stderr.decode('utf-8','replace').strip()[-400:])
    return r
def _json(a):
    try: return json.load(open(a,encoding='utf-8-sig'))
    except (OSError,ValueError) as e: raise Erro(f'não consegui ler {a}: {e}')
def _num(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def _s(x): return f'{x:.2f}'.replace('.',',')

# falas -------------------------------------------------------------------------------------------------------------------------
_VERSAO=re.compile(r'(.+)\.falas(?:-v(\d+))?\.json')
def versoes(pasta):
    """{nome: {versão: arquivo}} das falas de uma pasta."""
    R={}
    for a in os.listdir(pasta):
        m=_VERSAO.fullmatch(a)
        if m: R.setdefault(m[1],{})[int(m[2] or 1)]=os.path.join(pasta,a)
    return R
def falas_atual(pasta,nome):
    """O arquivo de falas mais novo da história: o do roteiro ou a última versão medida."""
    V=versoes(pasta).get(nome)
    if not V: raise FileNotFoundError(f'não há {nome}.falas.json em {pasta}')
    return V[max(V)]
def _lista(d):
    L=d.get('falas') if isinstance(d,dict) else d
    if not isinstance(L,list) or not all(isinstance(f,dict) and isinstance(f.get('id'),str) and isinstance(f.get('texto'),str) for f in L): raise Erro('o arquivo de falas precisa ser uma lista com id e texto em cada uma')
    if len({f['id'] for f in L})!=len(L): raise Erro('há id repetido no arquivo de falas')
    return L

# som ---------------------------------------------------------------------------------------------------------------------------
def le_som(a,canais=1):
    """Qualquer áudio que o FFmpeg abra, em 48 kHz: (amostras, canais)."""
    x=np.frombuffer(_roda('ffmpeg','-v','error','-i',a,'-vn','-f','f32le','-ac',str(canais),'-ar',str(TAXA),'-').stdout,np.float32).reshape(-1,canais)
    if not len(x) or not np.isfinite(x).all(): raise Erro(f'{a}: sem áudio que se possa ler')
    return x
def util(x):
    """(início, fim) em amostras do trecho falado, sem o silêncio das pontas. O corte segue o volume da própria gravação e deixa uma folga, para não comer consoante fraca."""
    p=TAXA//100; m=x.mean(1); n=-(-len(m)//p); q=np.sqrt((np.pad(m,(0,n*p-len(m))).reshape(n,p)**2).mean(1)); k=np.where(q>max(q.max()*.012,10**(-60/20)))[0]
    if not len(k): return None
    return max(0,(k[0]-3)*p),min(len(m),(k[-1]+1+6)*p)
def _voz(pasta,i): a=os.path.join(pasta,i+'.wav'); return a if os.path.isfile(a) else None
def _palavras(a,texto,ini,dur,total):
    """Os tempos de um .palavras.json, contados do começo útil da fala. Dado torto é recusado, nunca consertado."""
    P=_json(a); n=len(texto.split())
    if not isinstance(P,list) or not all(isinstance(q,list) and len(q)==2 and all(map(_num,q)) for q in P): raise Erro(f'{a}: precisa ser [[ini, fim], ...] em segundos')
    if len(P)!=n: raise Erro(f'{a}: tem {len(P)} palavras e a fala tem {n}')
    if any(f<i for i,f in P) or any(b[0]<a_[0] for a_,b in zip(P,P[1:])) or P[0][0]<0 or P[-1][1]>total+.1: raise Erro(f'{a}: há tempo fora de ordem ou fora do áudio')
    return [[round(min(max(t-ini,0.),dur),3) for t in q] for q in P]
def medir(pasta,audios,nome=None):
    """Grava a versão medida das falas e devolve o arquivo (ou o atual, se nada mudou)."""
    pasta,audios=os.path.abspath(pasta),os.path.abspath(audios)
    for d in (pasta,audios):
        if not os.path.isdir(d): raise Erro(f'{d} não é uma pasta')
    V=versoes(pasta)
    if nome is None:
        if len(V)!=1: raise Erro(f'há falas de {sorted(V)} em {pasta}; diga qual com --nome' if V else f'não há <nome>.falas.json em {pasta}')
        nome=next(iter(V))
    if nome not in V: raise Erro(f'não há {nome}.falas.json em {pasta}')
    velho=V[nome][max(V[nome])]; D=_json(velho); L=_lista(D); falta=[]; mudou=False; soma=0.; ruins=[]
    for f in L:
        a=_voz(audios,f['id'])
        if not a: falta.append(f['id']); continue
        x=le_som(a); u=util(x)
        if u is None: ruins.append(f'{f["id"]}: o áudio está em silêncio'); continue
        ini,dur=u[0]/TAXA,round((u[1]-u[0])/TAXA,3); antes=f.get('dur_s') or f.get('dur_estimada_s'); w=os.path.join(audios,f['id']+'.palavras.json'); novo=dict(dur_s=dur)
        if os.path.exists(w):
            try: novo['palavras']=_palavras(w,f['texto'],ini,dur,len(x)/TAXA)
            except Erro as e: ruins.append(str(e)); continue
        elif 'palavras' in f and f.get('dur_s')!=dur: f.pop('palavras'); mudou=True; print(f'{f["id"]}: o áudio mudou e não há {f["id"]}.palavras.json; os tempos antigos das palavras saíram')
        if any(f.get(k)!=q for k,q in novo.items()): mudou=True; f.update(novo)
        if _num(antes): soma+=dur-antes
        print(f'{f["id"]:<16} {_s(dur)} s'+(f' (era {_s(antes)})' if _num(antes) else '')+(' com palavras' if 'palavras' in novo else ''))
    if ruins: raise Erro('nada foi gravado:\n- '+'\n- '.join(ruins))
    if len(falta)==len(L): raise Erro(f'nenhum <id>.wav destas falas em {audios}; espero, por exemplo, {L[0]["id"]}.wav' if L else 'não há falas')
    if falta: print('SEM ÁUDIO, ficou a duração de antes: '+', '.join(falta))
    sobra=sorted(a for a in os.listdir(audios) if a.lower().endswith('.wav') and a[:-4] not in {f['id'] for f in L})
    if sobra: print('áudio que não é de nenhuma fala: '+', '.join(sobra))
    if not mudou: print(f'nada mudou; continua valendo {velho}'); return velho
    antes=_duracao(pasta,nome); saida=os.path.join(pasta,f'{nome}.falas-v{max(V[nome])+1}.json')
    with open(saida,'x',encoding='utf-8',newline='\n') as f: json.dump(D,f,ensure_ascii=False,indent=1); f.write('\n')
    depois=_duracao(pasta,nome); print(f'gravei {saida}; edite esta versão daqui em diante')
    if antes and depois and depois[1]==saida: d=depois[0]-antes[0]; print(f'o vídeo {"cresce" if d>=0 else "encurta"} {_s(abs(d))} s: de {_s(antes[0])} para {_s(depois[0])} s. Rode `video.py final` de novo.')
    else: print(f'as falas somam {_s(abs(soma))} s a {"mais" if soma>=0 else "menos"}. '+('O video.py não lê a versão nova: use falas_atual(), como em modelos/video.py.' if antes else 'Não há video.py para medir o vídeo inteiro.'))
    return saida

# corte e robô ------------------------------------------------------------------------------------------------------------------
def _grava(a,x):
    with open(a,'xb') as f, wave.open(f,'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(TAXA); w.writeframes((np.clip(x,-1,1)*32767).round().astype('<i2').tobytes())
def robo(entrada,saida,dose):
    """Uma gravação com o toque de robô, do mesmo tamanho e com a mesma força."""
    if os.path.exists(saida): raise Erro(f'{saida} já existe; escolha outro nome')
    y=_robo(le_som(entrada)[:,0],dose); _grava(saida,y*min(1,.95/max(np.abs(y).max(),1e-9))); print(saida); return saida
def _robo(x,dose):
    if not 0<=dose<=1: raise Erro(f'--dose vai de 0 a 1, e veio {dose}')
    return _som('robo').robo(x,dose)
def _letras(p): return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFD',p.lower()).encode('ascii','ignore').decode())
def _entre(som,fim,ini):
    """(meio, tamanho) do silêncio mais longo entre duas falas, em centésimos. O Whisper erra a borda da palavra depois da pausa: procura um pouco antes do fim de uma e depois do começo da outra."""
    a,b=max(0,int((fim-.25)*100)),min(len(som),int((ini+.35)*100)); melhor=(0,(a+b)//2); c=0
    for j in range(a,b+1):
        if j<b and not som[j]: c+=1; continue
        if c>melhor[0]: melhor=(c,j-c//2-1)
        c=0
    return melhor[1],melhor[0]
def cortar(pasta,bloco,ouvido,quem,saida,dose=0.,nome=None):
    """Separa o bloco de um personagem nas falas dele. Devolve os ids gravados."""
    if os.path.exists(saida): raise Erro(f'{saida} já existe; escolha outra pasta')
    if not os.path.isdir(pasta): raise Erro(f'{pasta} não é uma pasta')
    V=versoes(pasta); nome=nome or (next(iter(V)) if len(V)==1 else None)
    if nome not in V: raise Erro(f'há falas de {sorted(V)} em {pasta}; diga qual com --nome' if V else f'não há <nome>.falas.json em {pasta}')
    F=_lista(_json(falas_atual(pasta,nome))); L=[f for f in F if f.get('quem')==quem]
    if not L: raise Erro(f'{quem} não fala em {nome}; há {", ".join(sorted({str(f.get("quem")) for f in F}))}')
    W=_json(ouvido); T=[t for f in L for t in f['texto'].split()]
    if not isinstance(W,list) or not all(isinstance(w,list) and len(w)==3 and isinstance(w[0],str) and _num(w[1]) and _num(w[2]) and -1<=w[1]<=w[2] for w in W): raise Erro(f'{ouvido}: precisa ser [["palavra", ini, fim], ...] em segundos')
    if any(b[1]<a[1] for a,b in zip(W,W[1:])): raise Erro(f'{ouvido}: há tempo fora de ordem')      # a primeira pode começar um pouco antes do zero: quem transcreve costuma pôr silêncio na frente
    if [_letras(w[0]) for w in W]!=[_letras(t) for t in T]: raise Erro(f'o áudio não bate com o roteiro, e nada foi gravado.\n  ouvi:    {" ".join(w[0] for w in W)}\n  roteiro: {" ".join(T)}')
    x=le_som(bloco)[:,0].astype(float)
    if W[-1][1]>=len(x)/TAXA: raise Erro(f'{ouvido}: passa do fim do áudio')
    h=TAXA//100; forca=lambda y:np.sqrt((y[:len(y)//h*h].reshape(-1,h)**2).mean(1)); e=forca(x); som=e>e.max()*.03; y=_robo(x,dose); C=[0]; k=0; N=[]
    for f in L[:-1]:
        k+=len(f['texto'].split()); meio,vao=_entre(som,W[k-1][2],W[k][1]); C.append(meio*h)
        if vao<8: print(f'ATENÇÃO: só {vao*10} ms de silêncio antes de «{T[k]}»; ouça {f["id"]} e a fala seguinte')
    C.append(len(x)); y=y*_db(-19)/max(_rms(y[:,None]),1e-9); y*=min(1,.95/np.abs(y).max()); folga=TAXA//50; k=0; R=[]
    for f,c0,c1 in zip(L,C,C[1:]):
        u=util(x[c0:c1,None]) if c1>c0 else None; n=len(f['texto'].split()); w=W[k:k+n]; k+=n
        if u is None: raise Erro(f'{f["id"]}: não achei som onde ela deveria estar; nada foi gravado')
        a,b=c0+u[0],c0+u[1]; z=y[a:b].copy(); r=min(TAXA//200,len(z)//2); z[:r]*=np.linspace(0,1,r); z[-r:]*=np.linspace(1,0,r); z=np.pad(z,folga); D=len(z)/TAXA; P=[]; antes=0.
        for _,i,j in w: i=max(antes,min(max((i-a/TAXA)+.02,0),D-.04)); j=max(i+.04,min(j-a/TAXA+.02,D)); P.append([i,j]); antes=j
        q=np.where(forca(z)>.02*np.abs(z).max())[0]; P[0][0]=max(0.,min(q[0]*.01,P[0][1]-.04)); P[-1][1]=min(D,max((q[-1]+1)*.01,P[-1][0]+.04))      # a primeira e a última vão para a borda do som
        R.append((f,z,[[round(i,3),round(j,3)] for i,j in P])); N.append((b-a)/TAXA)
    os.makedirs(saida)
    for (f,z,P),d in zip(R,N):
        _grava(os.path.join(saida,f['id']+'.wav'),z)
        with open(os.path.join(saida,f['id']+'.palavras.json'),'x',encoding='utf-8',newline='\n') as g: json.dump(P,g)
        print(f'{f["id"]:<16} {_s(d)} s  {f["texto"]}')
    return [f['id'] for f in L]
def _duracao(pasta,nome):
    """(duração do vídeo, arquivo de falas que ele leu), num processo à parte para sempre ler do zero; None sem video.py."""
    a=os.path.join(pasta,'video.py')
    if not os.path.exists(a): return None
    # argv vira o video.py: é por ele que o estúdio acha o projeto.json e abre no formato da história
    c='''import sys,json; E,V=sys.argv[1:]; sys.path.insert(0,E); sys.argv=[V]; import estudio,voz,render_; L=[]; f=voz.falas_atual
def anota(p,n): L.append(f(p,n)); return L[-1]
voz.falas_atual=anota; v=render_.carrega(V).monta(); print("\\n"+json.dumps([v.dur,L[-1] if L else None]))'''
    try: d,l=json.loads(_roda(sys.executable,'-X','utf8','-c',c,os.path.dirname(os.path.dirname(os.path.abspath(__file__))),os.path.abspath(a)).stdout.decode('utf-8').strip().split('\n')[-1])
    except (Erro,ValueError) as e: print(f'não consegui medir o video.py: {str(e)[-300:]}'); return None
    return d,l and os.path.join(pasta,os.path.basename(l))

# mistura -----------------------------------------------------------------------------------------------------------------------
def _db(x): return 10**(x/20)
def _rms(x):
    """A força de um som, sem contar o silêncio. x = as amostras ou os pedaços delas, em ordem (_cortes)."""
    p=TAXA//20; Q=[]
    for y in [x] if isinstance(x,np.ndarray) else x:
        n=len(y)//p
        if n: Q.append((y[:n*p].reshape(n,-1)**2).mean(1))
    q=np.concatenate(Q) if Q else (y**2).mean(keepdims=True); q=q[q>max(q.max()*1e-3,1e-10)]; return float(np.sqrt(q.mean())) if len(q) else 0.
PEDACO=TAXA*10      # múltiplo do vigésimo de segundo de _rms: assim a conta em pedaços é a mesma, bit a bit, do som inteiro
def _cortes(n): return [(a,min(n,a+PEDACO)) for a in range(0,n,PEDACO)]
class _Disco:
    """Som estéreo num arquivo provisório, lido e escrito por trechos: um vídeo de 20 minutos ocupa a memória de dez segundos."""
    def __init__(s,a,n=None):
        s.f=open(a,'rb' if n is None else 'w+b')
        if n is not None: s.f.truncate(n*8)      # nasce em silêncio
        s.n=os.path.getsize(a)//8 if n is None else n
    def le(s,a,b): s.f.seek(a*8); return np.frombuffer(s.f.read((b-a)*8),np.float32).reshape(-1,2)
    def poe(s,x,a): s.f.seek(a*8); s.f.write(np.ascontiguousarray(x,np.float32).data)
    def pedacos(s): return (s.le(a,b) for a,b in _cortes(s.n))
    def __enter__(s): return s
    def __exit__(s,*a): s.f.close()
def _musica(m,repete,a,b):
    """O trecho a..b da trilha no tempo do vídeo: repetida desde o começo ou, sem repetir, com silêncio depois do fim."""
    x=np.zeros((b-a,2),np.float32); i=a
    while i<b and (repete or i<m.n): j=i%m.n; k=min(b-i,m.n-j); x[i-a:i-a+k]=m.le(j,j+k); i+=k
    return x
CURTO=TAXA*180      # até 3 minutos a música é medida inteira, como sempre foi: o som das histórias já feitas não muda
def _lufs(B,d): return B.lufs(d.le(0,d.n).T) if d.n<=CURTO else B.lufs_aos_poucos(lambda i,j:d.le(i,j).T,d.n)
def _rampa(alvo,desce,sobe):
    """Suaviza um ganho (um valor a cada 10 ms) e o estica para as amostras: desce em `desce` segundos, antes da fala, e sobe em `sobe`, depois dela."""
    n=max(1,round(desce*100)); m=max(1,round(sobe*100)); g=alvo.copy()
    for i in range(len(g)-2,-1,-1): g[i]=min(g[i],g[i+1]+1/n)
    for i in range(1,len(g)): g[i]=min(g[i],g[i-1]+1/m)
    return g
def volume(a):
    """(LUFS, dBTP) de um arquivo."""
    t=_roda('ffmpeg','-hide_banner','-nostats','-i',a,'-map','0:a:0','-af','loudnorm=print_format=json','-f','null','-').stderr.decode('utf-8','replace'); d=json.loads(t[t.rindex('{'):t.rindex('}')+1]); return float(d['input_i']),float(d['input_tp'])
def _vez(n,nome):
    """A vez da máquina (scheduler/) para misturar um vídeo longo, como o `final` pede: dez minutos ocupam o FFmpeg por cerca de um. Um curto são segundos e não entra na fila."""
    if n<=CURTO: return contextlib.nullcontext()
    pasta=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'scheduler'); sys.path.insert(0,pasta)
    try: import scheduler
    finally: sys.path.remove(pasta)
    return scheduler.machine_turn('pixelstudio-final',f'{nome}: som do pixel art',memory_label='som')      # a memória do som não ensina a do vídeo, que tem a mesma linha
def _lugares(E,falas,todas):
    """{id da fala: lugar da voz} das linhas com voz: o da fala vence o do personagem. todas = as falas do roteiro, também num vídeo sem voz."""
    S=_som('espaco'); padrao={}; da_fala={}; quem={f.get('quem') for f in todas}
    for e in [e for e in E if isinstance(e,dict) and {'voz','personagem'}&set(e)]:
        ruim=lambda q:Erro(f'voz que não entendi: {json.dumps(e,ensure_ascii=False)}: {q}')
        if 'personagem' in e:
            if set(e)!={'personagem','voz'} or not isinstance(e['personagem'],str): raise ruim('use {"personagem": quem, "voz": {"lugar": ...}}')
            if e['personagem'] not in quem: raise ruim(f'ninguém com esse nome fala no vídeo; há {", ".join(sorted(q for q in quem if isinstance(q,str)))}')
            if e['personagem'] in padrao: raise ruim('há duas linhas para este personagem')
            padrao[e['personagem']]=e['voz']
        elif 'fala' in e: da_fala[e['fala']]=e['voz']
        else: raise ruim('voz é de uma «fala» ou de um «personagem»')
    def acha(f):
        p=padrao.get(f.get('quem')); v=da_fala.get(f['id'],p)
        if v is None and f['id'] not in da_fala: return None
        try: return S.confere(v,p)
        except S.Erro as x: raise Erro(f'voz que não entendi, na fala {f["id"]}: {json.dumps(v,ensure_ascii=False)}: {x}') from None
    for q,v in padrao.items():      # também o que nenhuma fala usa
        try: S.confere(v)
        except S.Erro as x: raise Erro(f'voz que não entendi, no personagem {q}: {json.dumps(v,ensure_ascii=False)}: {x}') from None
    return {f['id']:v for f in falas if (v:=acha(f))}
def _pista(): return _som('pista')
def _som(nome):
    """Um módulo de som/, também quando só comandos/ está no caminho do Python."""
    A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if A not in sys.path[:1]: sys.path.insert(0,A)      # na frente: rodado direto, `import acervo` acharia o comando
    import importlib; return importlib.import_module('som.'+nome)
def mixar(video,tempos,audios,saida,trilha=None,volume_trilha=0.,efeitos=None,cama=False,alvo=ALVO):
    """Grava `saida` com a imagem de `video` intocada e o som misturado perto de `alvo` LUFS. audios='-' é um vídeo sem voz."""
    saida=os.path.abspath(saida)
    if os.path.exists(saida): raise Erro(f'{saida} já existe; escolha outro nome')
    if not saida.lower().endswith('.mp4'): raise Erro('a saída precisa terminar em .mp4')
    for a in [video,tempos]+[x for x in (trilha,efeitos) if x]:
        if not os.path.isfile(a): raise Erro(f'não achei {a}')
    T=_json(tempos)
    if not isinstance(T,dict) or not _num(T.get('dur')) or not isinstance(T.get('falas'),list) or not all(isinstance(f,dict) and isinstance(f.get('id'),str) and _num(f.get('ini')) and _num(f.get('dur')) and f['ini']>=0 for f in T['falas']): raise Erro(f'{tempos} não é um arquivo de tempos do estúdio')
    dv=float(_roda('ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=duration','-of','csv=p=0',video).stdout.decode().strip().strip(',')); N=int(round(dv*TAXA)); avisos=[]
    if abs(dv-T['dur'])>.15: raise Erro(f'o vídeo tem {_s(dv)} s e os tempos são de um de {_s(T["dur"])} s; use o arquivo gravado junto com este mp4')
    if cama and not trilha: raise Erro('--cama é a música com os efeitos: diga qual com --trilha')
    if audios=='-': T={**T,'falas':[]}; mudas=_json(tempos)['falas']      # os efeitos ainda se prendem às falas do roteiro
    else: mudas=T['falas']
    falta=[f['id'] for f in T['falas'] if not _voz(audios,f['id'])]
    if falta: raise Erro('falta o áudio de: '+', '.join(falta))
    E=_json(efeitos) if efeitos else []; ganho={}; lugar={}; diz=lambda e:json.dumps(e,ensure_ascii=False)
    if not isinstance(E,list): raise Erro(f'{efeitos}: precisa ser uma lista')
    for e in [e for e in E if isinstance(e,dict) and 'fala' in e]:
        if not {'fala'}<set(e)<={'fala','volume_db','voz'} or not isinstance(e['fala'],str) or not _num(e.get('volume_db',0)): raise Erro(f'ajuste de fala que não entendi: {diz(e)}; use {{"fala": id, "volume_db": número, "voz": {{"lugar": ...}}}}')
        if e['fala'] not in {f['id'] for f in T['falas']}: raise Erro(f'o ajuste é da fala {e["fala"]!r}, que não está no vídeo; há {", ".join(f["id"] for f in T["falas"])}')
        if e['fala'] in ganho: raise Erro(f'há dois ajustes para a fala {e["fala"]!r}')
        ganho[e['fala']]=e.get('volume_db',0)
    if any(isinstance(e,dict) and {'voz','personagem'}&set(e) for e in E): lugar=_lugares(E,T['falas'],mudas)
    with _vez(N,os.path.basename(saida)),tempfile.TemporaryDirectory() as tmp:
        avisos+=_mistura(tmp,dv,N,T,mudas,audios,E,os.path.dirname(os.path.abspath(efeitos or tempos)),ganho,trilha,volume_trilha,cama,lugar); bruto,pronto=os.path.join(tmp,'bruto.wav'),os.path.join(tmp,'pronto.wav'); g=alvo-volume(bruto)[0]
        if not math.isfinite(g): raise Erro('o som é baixo ou curto demais para medir o volume')
        def limita(g,teto):
            for _ in range(4):      # o limitador tira um pouco do volume: mede e corrige
                _roda('ffmpeg','-v','error','-y','-i',bruto,'-af',f'volume={g:.3f}dB,aresample={TAXA*4},alimiter=limit={_db(teto):.4f}:level=false:attack=2:release=60,aresample={TAXA}','-c:a','pcm_f32le',pronto); i,_p=volume(pronto)
                if abs(alvo-i)<.3: break
                g+=alvo-i
            return g
        teto=PICO-.3; g=limita(g,teto)
        os.makedirs(os.path.dirname(os.path.abspath(saida)),exist_ok=True); parcial=saida[:-4]+'.parcial.mp4'
        try:
            for _ in range(3):
                _roda('ffmpeg','-v','error','-y','-i',video,'-i',pronto,'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','256k','-movflags','+faststart',parcial); i,p=volume(parcial)
                if not lugar or p<=PICO: break
                teto-=p-PICO+.1; g=limita(g,teto)      # o AAC levanta o pico depois do limitador. Só com voz num lugar: sem isso, o som de sempre não muda
            if os.path.exists(saida): raise Erro(f'{saida} apareceu enquanto eu misturava; escolha outro nome')
            os.rename(parcial,saida)
        finally:
            if os.path.exists(parcial): os.remove(parcial)
    if abs(i-alvo)>1: avisos.append('o volume não chegou ao alvo: há pico muito acima do resto em alguma fala ou efeito')
    print(f'{saida}  {_s(dv)} s, {len(T["falas"])} falas, {i:.1f} LUFS, pico {p:.1f} dBTP, imagem copiada sem recompressão'.replace(' -',' −')); [print('- '+a) for a in avisos]; return avisos
def _mistura(tmp,dv,N,T,mudas,audios,E,pasta,ganho,trilha,volume_trilha,cama,lugar={}):
    """Grava tmp/bruto.wav, a soma de vozes, trilha e efeitos em N amostras, e devolve os avisos. Nada do tamanho do vídeo fica na memória: tudo anda em pedaços (_cortes).
    lugar = {id da fala: onde a voz está}. Só o som muda: avisos, força da voz e faixa em que a música abaixa são da gravação, senão uma fala longe baixaria a música do vídeo inteiro."""
    avisos=[]; niveis={}; fala=np.zeros(N//(TAXA//100)+1,bool); F=sorted(T['falas'],key=lambda f:f['ini']); mistura=os.path.join(tmp,'mistura.f32')
    seco=os.path.join(tmp,'seco.f32'); longe=_Longe() if lugar else None
    with _Disco(mistura,N) as som,_Disco(seco,N if lugar else 0) as secas:
        for i,f in enumerate(F):
            x=le_som(_voz(audios,f['id'])); u=util(x)
            if u is None: raise Erro(f'{f["id"]}: o áudio está em silêncio')
            x=x[u[0]:u[1]].copy(); k=min(240,len(x)//2); r=np.linspace(0,1,k)[:,None]; x[:k]*=r; x[len(x)-k:]*=r[::-1]; d=len(x)/TAXA; x*=_db(ganho.get(f['id'],0)); niveis[f['id']]=_rms(x)      # 5 ms nas pontas: sem estalo
            if abs(d-f['dur'])>.08: avisos.append(f'{f["id"]} dura {_s(d)} s e o vídeo foi feito com {_s(f["dur"])} s: rode medir e final de novo, ou a boca e a legenda ficam fora do tempo')
            if f['ini']+d>dv+.02: avisos.append(f'{f["id"]} passa do fim do vídeo e foi cortada')
            if i+1<len(F) and f['ini']+d>F[i+1]['ini']+.05: avisos.append(f'{f["id"]} entra por cima de {F[i+1]["id"]}')
            a=int(round(f['ini']*TAXA)); x=x[:max(0,N-a)]
            if len(x):
                if lugar: secas.poe(secas.le(a,a+len(x))+x,a)
                if f['id'] in lugar:
                    n=len(x); x=_som('espaco').poe(x[:,0],lugar[f['id']]); longe.poe(f['id'],x,a,n)
                    if len(x)>N-a: x=x[:N-a]; k=min(TAXA//100,len(x)); x[len(x)-k:]*=np.linspace(1,0,k,dtype=np.float32)[:,None]      # o eco acaba com o vídeo, sem estalo
                som.poe(som.le(a,a+len(x))+x,a)
            fala[int(f['ini']*100):int((f['ini']+d)*100)+1]=True
        meio=float(np.median(list(niveis.values()))) if len(niveis)>2 else 0.
        for i,q in niveis.items() if meio else ():
            d=20*math.log10(q/meio)
            if abs(d)>6: avisos.append(f'{i} está {abs(d):.0f} dB mais {"alta" if d>0 else "baixa"} que o meio das falas; se não é {"grito" if d>0 else "sussurro"}, ponha na lista {{"fala": "{i}", "volume_db": {round(ganho.get(i,0)-d)}}}')
        voz=_rms((secas if lugar else som).pedacos()); secas.f.truncate(0); cala=np.zeros(len(fala),bool); P=_pista() if E or cama else None; C=[]; cede=[]
        if P:
            try:
                q=P.Tempos({**T,'falas':mudas,'planos':[p for p in T.get('planos',[]) if isinstance(p,dict) and 'plano' in p]}); q.dur=dv; E=P.acerta(E,q,P.pulsos_de(trilha) if trilha else None)
                C=P.camadas(E,q,N,pasta,lambda a:le_som(a,2).T)
                if trilha: cede=P.presencas(C)
            except P.Erro as e: raise Erro(str(e)) from None
            for e in E:
                if 'trilha_some' in e: a,b=e['trilha_some']; cala[int(a*100):int(b*100)]=True
        fx=lambda a,b:P.soma(C,N,a,b).T.astype(np.float32) if C else np.float32(0)
        if not trilha: _fecha(som,fx,longe=longe)
        else:
            cru=os.path.join(tmp,'trilha.f32'); _roda('ffmpeg','-v','error','-y','-i',trilha,'-vn','-f','f32le','-ac','2','-ar',str(TAXA),cru)
            with _Disco(cru) as m:
                if not m.n or not all(np.isfinite(x).all() for x in m.pedacos()): raise Erro(f'{trilha}: sem áudio que se possa ler')
                g=_rampa(np.where(fala,0.,1.),.18,.45); some=_rampa(np.where(cala,0.,1.),.25,.4); estica=lambda g,a,b:np.interp(np.arange(a,b)/(TAXA/100),np.arange(len(g)),g).astype(np.float32)[:,None]
                repete=m.n<N and not cama; musica=lambda a,b:_musica(m,repete,a,b)
                if repete: avisos.append(f'a trilha tem {_s(m.n/TAXA)} s e foi repetida para cobrir o vídeo')
                elif m.n<N-TAXA//10: avisos.append(f'a música tem {_s(m.n/TAXA)} s e o vídeo, {_s(dv)} s: componha de novo com os tempos deste vídeo')
                r=_rms(musica(a,b) for a,b in _cortes(N))
                if not r: raise Erro('a trilha está em silêncio')
                baixa=lambda x,a:P.abaixa(x.T,E,C,q,a,cede).T.astype(np.float32) if P else x      # o que a lista pede: cede_db e silencio
                if cama:      # os volumes da lista valem para a música em CAMA LUFS; juntas, música e lista ficam na força da voz
                    with _Disco(os.path.join(tmp,'cama.f32'),N) as c:
                        for a,b in _cortes(N): c.poe(musica(a,b),a)
                        k=_db(CAMA-_lufs(P.B,c))
                        for a,b in _cortes(N): c.poe(baixa(c.le(a,b)*k,a)*estica(some,a,b)+fx(a,b),a)
                        k=voz/_db(_lufs(P.B,c)) if voz else 1.; g=_db(-10*(1-g)); _fecha(som,lambda a,b:c.le(a,b)*k*estica(g,a,b)*_db(volume_trilha),longe=longe)
                else:
                    k=voz/r*_db(-9) if voz else 1.      # sozinha, a trilha fica 9 dB abaixo da voz
                    g=_db(-12*(1-g))*some      # debaixo da voz, mais 12 dB
                    g*=np.clip(np.minimum(np.arange(len(g))/20,(N/TAXA*100-np.arange(len(g)))/80),0,1); _fecha(som,lambda a,b:baixa(musica(a,b)*k,a)*estica(g,a,b)*_db(volume_trilha),fx,longe=longe)
    if longe: avisos+=longe.avisos()
    solta=lambda *menos:[os.remove(os.path.join(tmp,a)) for a in os.listdir(tmp) if a.endswith('.f32') and a not in menos]; solta('mistura.f32')      # antes de gravar o próximo: o disco também conta
    _roda('ffmpeg','-v','error','-y','-f','f32le','-ar',str(TAXA),'-ac','2','-i',mistura,'-c:a','pcm_f32le',os.path.join(tmp,'bruto.wav')); solta(); return avisos
CLARO=12.      # dB que uma voz posta num lugar precisa ter acima do resto: com menos que isso, o Whisper já trocou palavras
class _Longe:
    """Quanto a música e os efeitos somam em mono embaixo de cada fala posta num lugar. A música não abaixa por causa da distância, então quem está longe pode sumir nela."""
    def __init__(s): s.L=[]
    def poe(s,i,x,a,n): m=x[:n].mean(1); s.L.append([i,a,a+len(m),s.forca(m),0.])
    def forca(s,m): return float((_som('base')._k(m.astype(float))**2).sum())
    def soma(s,a,y):
        for f in s.L:
            i,j=max(a,f[1])-a,min(a+len(y),f[2])-a
            if i<j: f[4]+=s.forca(y[i:j].mean(1))
    def avisos(s):
        for i,_a,_b,v,r in s.L:
            d=10*math.log10(v/r) if v and r else 99
            if d<CLARO: yield f'{i} está no lugar pedido, mas só {max(0,int(d))} dB acima da música e dos efeitos: as palavras podem sumir. Aproxime a voz, suba a fala (volume_db) ou baixe a música (--volume-trilha -6)'
def _fecha(som,*mais,longe=None):
    """Soma às vozes, pedaço a pedaço, o que cada função dá para o trecho (a, b), nessa ordem."""
    pico=0.
    for a,b in _cortes(som.n):
        x=som.le(a,b); V=[f(a,b) for f in mais]
        for v in V: x=x+v
        if longe: longe.soma(a,sum(V)+np.zeros((b-a,1)))
        som.poe(x,a); pico=max(pico,float(np.abs(x).max()))
    if not pico>1e-5: raise Erro('não há som para misturar')
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')      # o console do Windows não conhece «−» nem todo acento
    p=argparse.ArgumentParser(prog='voz.py',description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); s=p.add_subparsers(dest='comando',required=True)
    q=s.add_parser('medir',help='mede cada fala e grava uma versão nova do .falas.json'); q.add_argument('pasta',help='pasta do vídeo'); q.add_argument('audios',help='pasta com <id>.wav e, se houver, <id>.palavras.json'); q.add_argument('--nome',help='qual história, se a pasta tiver falas de mais de uma')
    q=s.add_parser('mixar',help='põe vozes, trilha e efeitos no vídeo, sem mexer na imagem'); q.add_argument('video'); q.add_argument('tempos',help='o -tempos.json gravado junto com o mp4'); q.add_argument('audios',help='pasta com <id>.wav; - num vídeo sem voz'); q.add_argument('saida',help='mp4 novo; não sobrescreve'); q.add_argument('--trilha',help='música; abaixa embaixo da voz'); q.add_argument('--volume-trilha',type=float,default=0.,metavar='dB',help='mais (6) ou menos (-6) música que o padrão'); q.add_argument('--efeitos',metavar='lista.json',help='efeitos sonoros e pausas da trilha'); q.add_argument('--cama',action='store_true',help='a trilha e a lista foram feitas uma para a outra (comandos/sons.py compor)'); q.add_argument('--alvo',type=float,default=ALVO,metavar='LUFS',help='volume final (padrão -14)')
    q=s.add_parser('cortar',help='separa o bloco de um personagem em um áudio por fala, com o tempo das palavras'); q.add_argument('pasta',help='pasta do vídeo'); q.add_argument('bloco',help='áudio com todas as falas do personagem, em ordem'); q.add_argument('ouvido',help='o que o Whisper ouviu: [["palavra", ini, fim], ...]'); q.add_argument('quem',help='o personagem, como em "quem" nas falas'); q.add_argument('saida',help='pasta nova'); q.add_argument('--dose',type=float,default=0.,help='toque de robô, de 0 a 1; 0.25 é leve, 0.45 é médio'); q.add_argument('--nome',help='qual história, se a pasta tiver falas de mais de uma')
    q=s.add_parser('robo',help='toque de robô numa gravação'); q.add_argument('entrada'); q.add_argument('saida',help='wav novo; não sobrescreve'); q.add_argument('--dose',type=float,required=True,help='de 0 a 1; 0.25 é leve, 0.45 é médio')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try:
        if a.comando=='medir': medir(a.pasta,a.audios,a.nome)
        elif a.comando=='cortar': cortar(a.pasta,a.bloco,a.ouvido,a.quem,a.saida,a.dose,a.nome)
        elif a.comando=='robo': robo(a.entrada,a.saida,a.dose)
        else: mixar(a.video,a.tempos,a.audios,a.saida,a.trilha,a.volume_trilha,a.efeitos,a.cama,a.alvo)
    except Erro as e: print(f'erro: {e}',file=sys.stderr); return 2
    return 0
if __name__=='__main__': sys.exit(main())
