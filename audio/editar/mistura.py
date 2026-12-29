"""Vozes, trilha e efeitos num som só, posto no vídeo sem mexer na imagem. Tudo anda em pedaços: a memória não cresce com o vídeo."""
import contextlib,json,math,os,sys,tempfile
import numpy as np
from audio.analisar.fala import util
from audio.analisar.volume import cortes,db,rms,volume
from audio.base import medida
from audio.base.erros import CURTO,Erro
from audio.base.ffmpeg import le_som,roda
from audio.base.sinal import SR
from audio.editar import pista as P
from audio.editar.pista import _num,_s,abre_json
from audio.tratar import lugar as S
ALVO=-14.; PICO=-1.5      # LUFS e dBTP que as redes esperam
CAMA=-16.      # LUFS da música quando os volumes de uma lista foram acertados com ela (python -m audio compor)
def _voz(pasta,i): a=os.path.join(pasta,i+'.wav'); return a if os.path.isfile(a) else None
class _Disco:
    """Som estéreo num arquivo provisório, lido e escrito por trechos: um vídeo de 20 minutos ocupa a memória de dez segundos."""
    def __init__(s,a,n=None):
        s.f=open(a,'rb' if n is None else 'w+b')
        if n is not None: s.f.truncate(n*8)      # nasce em silêncio
        s.n=os.path.getsize(a)//8 if n is None else n
    def le(s,a,b): s.f.seek(a*8); return np.frombuffer(s.f.read((b-a)*8),np.float32).reshape(-1,2)
    def poe(s,x,a): s.f.seek(a*8); s.f.write(np.ascontiguousarray(x,np.float32).data)
    def pedacos(s): return (s.le(a,b) for a,b in cortes(s.n))
    def __enter__(s): return s
    def __exit__(s,*a): s.f.close()
def _musica(m,repete,a,b):
    """O trecho a..b da trilha no tempo do vídeo: repetida desde o começo ou, sem repetir, com silêncio depois do fim."""
    x=np.zeros((b-a,2),np.float32); i=a
    while i<b and (repete or i<m.n): j=i%m.n; k=min(b-i,m.n-j); x[i-a:i-a+k]=m.le(j,j+k); i+=k
    return x
def _lufs(d): return medida.lufs(d.le(0,d.n).T) if d.n<=CURTO else medida.lufs_aos_poucos(lambda i,j:d.le(i,j).T,d.n)
def _rampa(alvo,desce,sobe):
    """Suaviza um ganho (um valor a cada 10 ms) e o estica para as amostras: desce em `desce` segundos, antes da fala, e sobe em `sobe`, depois dela."""
    n=max(1,round(desce*100)); m=max(1,round(sobe*100)); g=alvo.copy()
    for i in range(len(g)-2,-1,-1): g[i]=min(g[i],g[i+1]+1/n)
    for i in range(1,len(g)): g[i]=min(g[i],g[i-1]+1/m)
    return g
def _vez(n,nome):
    """A vez da máquina (scheduler/) para misturar um vídeo longo, como o `final` pede: dez minutos ocupam o FFmpeg por cerca de um. Um curto são segundos e não entra na fila."""
    if n<=CURTO: return contextlib.nullcontext()
    pasta=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),'scheduler'); sys.path.insert(0,pasta)
    try: import scheduler
    finally: sys.path.remove(pasta)
    return scheduler.machine_turn('pixelstudio-final',f'{nome}: som do pixel art',memory_label='som')      # a memória do som não ensina a do vídeo, que tem a mesma linha
def _lugares(E,falas,todas):
    """{id da fala: lugar da voz} das linhas com voz: o da fala vence o do personagem. todas = as falas do roteiro, também num vídeo sem voz."""
    padrao={}; da_fala={}; quem={f.get('quem') for f in todas}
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
        except Erro as x: raise Erro(f'voz que não entendi, na fala {f["id"]}: {json.dumps(v,ensure_ascii=False)}: {x}') from None
    for q,v in padrao.items():      # também o que nenhuma fala usa
        try: S.confere(v)
        except Erro as x: raise Erro(f'voz que não entendi, no personagem {q}: {json.dumps(v,ensure_ascii=False)}: {x}') from None
    return {f['id']:v for f in falas if (v:=acha(f))}
def mixar(video,tempos,audios,saida,trilha=None,volume_trilha=0.,efeitos=None,cama=False,alvo=ALVO):
    """Grava `saida` com a imagem de `video` intocada e o som misturado perto de `alvo` LUFS. audios='-' é um vídeo sem voz."""
    saida=os.path.abspath(saida)
    if os.path.exists(saida): raise Erro(f'{saida} já existe; escolha outro nome')
    if not saida.lower().endswith('.mp4'): raise Erro('a saída precisa terminar em .mp4')
    for a in [video,tempos]+[x for x in (trilha,efeitos) if x]:
        if not os.path.isfile(a): raise Erro(f'não achei {a}')
    T=abre_json(tempos)
    if not isinstance(T,dict) or not _num(T.get('dur')) or not isinstance(T.get('falas'),list) or not all(isinstance(f,dict) and isinstance(f.get('id'),str) and _num(f.get('ini')) and _num(f.get('dur')) and f['ini']>=0 for f in T['falas']): raise Erro(f'{tempos} não é um arquivo de tempos do estúdio')
    dv=float(roda('ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=duration','-of','csv=p=0',video).stdout.decode().strip().strip(',')); N=int(round(dv*SR)); avisos=[]
    if abs(dv-T['dur'])>.15: raise Erro(f'o vídeo tem {_s(dv)} s e os tempos são de um de {_s(T["dur"])} s; use o arquivo gravado junto com este mp4')
    if cama and not trilha: raise Erro('--cama é a música com os efeitos: diga qual com --trilha')
    if audios=='-': T={**T,'falas':[]}; mudas=abre_json(tempos)['falas']      # os efeitos ainda se prendem às falas do roteiro
    else: mudas=T['falas']
    falta=[f['id'] for f in T['falas'] if not _voz(audios,f['id'])]
    if falta: raise Erro('falta o áudio de: '+', '.join(falta))
    E=abre_json(efeitos) if efeitos else []; ganho={}; lugar={}; diz=lambda e:json.dumps(e,ensure_ascii=False)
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
                roda('ffmpeg','-v','error','-y','-i',bruto,'-af',f'volume={g:.3f}dB,aresample={SR*4},alimiter=limit={db(teto):.4f}:level=false:attack=2:release=60,aresample={SR}','-c:a','pcm_f32le',pronto); i,_p=volume(pronto)
                if abs(alvo-i)<.3: break
                g+=alvo-i
            return g
        teto=PICO-.3; g=limita(g,teto)
        os.makedirs(os.path.dirname(os.path.abspath(saida)),exist_ok=True); parcial=saida[:-4]+'.parcial.mp4'
        try:
            for _ in range(3):
                roda('ffmpeg','-v','error','-y','-i',video,'-i',pronto,'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','256k','-movflags','+faststart',parcial); i,p=volume(parcial)
                if not lugar or p<=PICO: break
                teto-=p-PICO+.1; g=limita(g,teto)      # o AAC levanta o pico depois do limitador. Só com voz num lugar: sem isso, o som de sempre não muda
            if os.path.exists(saida): raise Erro(f'{saida} apareceu enquanto eu misturava; escolha outro nome')
            os.rename(parcial,saida)
        finally:
            if os.path.exists(parcial): os.remove(parcial)
    if abs(i-alvo)>1: avisos.append('o volume não chegou ao alvo: há pico muito acima do resto em alguma fala ou efeito')
    print(f'{saida}  {_s(dv)} s, {len(T["falas"])} falas, {i:.1f} LUFS, pico {p:.1f} dBTP, imagem copiada sem recompressão'.replace(' -',' −')); [print('- '+a) for a in avisos]; return avisos
def _mistura(tmp,dv,N,T,mudas,audios,E,pasta,ganho,trilha,volume_trilha,cama,lugar={}):
    """Grava tmp/bruto.wav, a soma de vozes, trilha e efeitos em N amostras, e devolve os avisos. Nada do tamanho do vídeo fica na memória: tudo anda em pedaços (cortes).
    lugar = {id da fala: onde a voz está}. Só o som muda: avisos, força da voz e faixa em que a música abaixa são da gravação, senão uma fala longe baixaria a música do vídeo inteiro."""
    avisos=[]; niveis={}; fala=np.zeros(N//(SR//100)+1,bool); F=sorted(T['falas'],key=lambda f:f['ini']); mistura=os.path.join(tmp,'mistura.f32')
    seco=os.path.join(tmp,'seco.f32'); longe=_Longe() if lugar else None
    with _Disco(mistura,N) as som,_Disco(seco,N if lugar else 0) as secas:
        for i,f in enumerate(F):
            x=le_som(_voz(audios,f['id'])); u=util(x)
            if u is None: raise Erro(f'{f["id"]}: o áudio está em silêncio')
            x=x[u[0]:u[1]].copy(); k=min(240,len(x)//2); r=np.linspace(0,1,k)[:,None]; x[:k]*=r; x[len(x)-k:]*=r[::-1]; d=len(x)/SR; x*=db(ganho.get(f['id'],0)); niveis[f['id']]=rms(x)      # 5 ms nas pontas: sem estalo
            if abs(d-f['dur'])>.08: avisos.append(f'{f["id"]} dura {_s(d)} s e o vídeo foi feito com {_s(f["dur"])} s: rode medir e final de novo, ou a boca e a legenda ficam fora do tempo')
            if f['ini']+d>dv+.02: avisos.append(f'{f["id"]} passa do fim do vídeo e foi cortada')
            if i+1<len(F) and f['ini']+d>F[i+1]['ini']+.05: avisos.append(f'{f["id"]} entra por cima de {F[i+1]["id"]}')
            a=int(round(f['ini']*SR)); x=x[:max(0,N-a)]
            if len(x):
                if lugar: secas.poe(secas.le(a,a+len(x))+x,a)
                if f['id'] in lugar:
                    n=len(x); x=S.poe(x[:,0],lugar[f['id']]); longe.poe(f['id'],x,a,n)
                    if len(x)>N-a: x=x[:N-a]; k=min(SR//100,len(x)); x[len(x)-k:]*=np.linspace(1,0,k,dtype=np.float32)[:,None]      # o eco acaba com o vídeo, sem estalo
                som.poe(som.le(a,a+len(x))+x,a)
            fala[int(f['ini']*100):int((f['ini']+d)*100)+1]=True
        meio=float(np.median(list(niveis.values()))) if len(niveis)>2 else 0.
        for i,q in niveis.items() if meio else ():
            d=20*math.log10(q/meio)
            if abs(d)>6: avisos.append(f'{i} está {abs(d):.0f} dB mais {"alta" if d>0 else "baixa"} que o meio das falas; se não é {"grito" if d>0 else "sussurro"}, ponha na lista {{"fala": "{i}", "volume_db": {round(ganho.get(i,0)-d)}}}')
        voz=rms((secas if lugar else som).pedacos()); secas.f.truncate(0); cala=np.zeros(len(fala),bool); lista=bool(E or cama); C=[]; cede=[]
        if lista:
            q=P.Tempos({**T,'falas':mudas,'planos':[p for p in T.get('planos',[]) if isinstance(p,dict) and 'plano' in p]}); q.dur=dv; E=P.acerta(E,q,P.pulsos_de(trilha) if trilha else None)
            C=P.camadas(E,q,N,pasta,lambda a:le_som(a,2).T)
            if trilha: cede=P.presencas(C)
            for e in E:
                if 'trilha_some' in e: a,b=e['trilha_some']; cala[int(a*100):int(b*100)]=True
        fx=lambda a,b:P.soma(C,N,a,b).T.astype(np.float32) if C else np.float32(0)
        if not trilha: _fecha(som,fx,longe=longe)
        else:
            cru=os.path.join(tmp,'trilha.f32'); roda('ffmpeg','-v','error','-y','-i',trilha,'-vn','-f','f32le','-ac','2','-ar',str(SR),cru)
            with _Disco(cru) as m:
                if not m.n or not all(np.isfinite(x).all() for x in m.pedacos()): raise Erro(f'{trilha}: sem áudio que se possa ler')
                g=_rampa(np.where(fala,0.,1.),.18,.45); some=_rampa(np.where(cala,0.,1.),.25,.4); estica=lambda g,a,b:np.interp(np.arange(a,b)/(SR/100),np.arange(len(g)),g).astype(np.float32)[:,None]
                repete=m.n<N and not cama; musica=lambda a,b:_musica(m,repete,a,b)
                if repete: avisos.append(f'a trilha tem {_s(m.n/SR)} s e foi repetida para cobrir o vídeo')
                elif m.n<N-SR//10: avisos.append(f'a música tem {_s(m.n/SR)} s e o vídeo, {_s(dv)} s: componha de novo com os tempos deste vídeo')
                r=rms(musica(a,b) for a,b in cortes(N))
                if not r: raise Erro('a trilha está em silêncio')
                baixa=lambda x,a:P.abaixa(x.T,E,C,q,a,cede).T.astype(np.float32) if lista else x      # o que a lista pede: cede_db e silencio
                if cama:      # os volumes da lista valem para a música em CAMA LUFS; juntas, música e lista ficam na força da voz
                    with _Disco(os.path.join(tmp,'cama.f32'),N) as c:
                        for a,b in cortes(N): c.poe(musica(a,b),a)
                        k=db(CAMA-_lufs(c))
                        for a,b in cortes(N): c.poe(baixa(c.le(a,b)*k,a)*estica(some,a,b)+fx(a,b),a)
                        k=voz/db(_lufs(c)) if voz else 1.; g=db(-10*(1-g)); _fecha(som,lambda a,b:c.le(a,b)*k*estica(g,a,b)*db(volume_trilha),longe=longe)
                else:
                    k=voz/r*db(-9) if voz else 1.      # sozinha, a trilha fica 9 dB abaixo da voz
                    g=db(-12*(1-g))*some      # debaixo da voz, mais 12 dB
                    g*=np.clip(np.minimum(np.arange(len(g))/20,(N/SR*100-np.arange(len(g)))/80),0,1); _fecha(som,lambda a,b:baixa(musica(a,b)*k,a)*estica(g,a,b)*db(volume_trilha),fx,longe=longe)
    if longe: avisos+=longe.avisos()
    solta=lambda *menos:[os.remove(os.path.join(tmp,a)) for a in os.listdir(tmp) if a.endswith('.f32') and a not in menos]; solta('mistura.f32')      # antes de gravar o próximo: o disco também conta
    roda('ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','2','-i',mistura,'-c:a','pcm_f32le',os.path.join(tmp,'bruto.wav')); solta(); return avisos
CLARO=12.      # dB que uma voz posta num lugar precisa ter acima do resto: com menos que isso, o Whisper já trocou palavras
class _Longe:
    """Quanto a música e os efeitos somam em mono embaixo de cada fala posta num lugar. A música não abaixa por causa da distância, então quem está longe pode sumir nela."""
    def __init__(s): s.L=[]
    def poe(s,i,x,a,n): m=x[:n].mean(1); s.L.append([i,a,a+len(m),s.forca(m),0.])
    def forca(s,m): return float((medida._k(m.astype(float))**2).sum())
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
    for a,b in cortes(som.n):
        x=som.le(a,b); V=[f(a,b) for f in mais]
        for v in V: x=x+v
        if longe: longe.soma(a,sum(V)+np.zeros((b-a,1)))
        som.poe(x,a); pico=max(pico,float(np.abs(x).max()))
    if not pico>1e-5: raise Erro('não há som para misturar')
