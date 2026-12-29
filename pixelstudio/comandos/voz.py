"""As falas de um vídeo e as gravações delas: mede cada uma e separa um bloco. Um áudio por fala, com o id no nome: <id>.wav.
  python comandos/voz.py medir <pasta do vídeo> <pasta dos áudios> [--nome N]
  python comandos/voz.py cortar <pasta do vídeo> <bloco.wav> <ouvido.json> <quem> <pasta de saída nova> [--dose 0.25] [--nome N]
medir grava uma versão nova das falas (<nome>.falas-v2.json, -v3...), com dur_s e, se houver <id>.palavras.json ([[ini, fim], ...] em segundos do áudio), as
palavras. O vídeo passa a usá-la: rode `video.py final` de novo antes de mixar.
cortar separa um bloco, com todas as falas de um personagem em ordem, em <id>.wav e <id>.palavras.json, prontos para medir. ouvido.json são as palavras que o Whisper
  ouviu no bloco, [["palavra", ini, fim], ...] em segundos; se uma não bater com o roteiro, nada é gravado. O bloco inteiro recebe um volume só: a diferença entre as falas fica.
  --dose põe um toque de robô na voz. Vai de 0 a 1: 0.25 é leve, 0.45 é médio. Sem ela, a voz fica como veio.
Aqui só se sabe que falas a história tem; o som é do módulo audio/ (docs/index.html#audio). Misturar no vídeo é `python -m audio mixar`. Nada é sobrescrito."""
import os,sys,re,json,argparse,subprocess,math
for _k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'): os.environ.setdefault(_k,'1')      # antes do numpy: cada linha de execução que ele abre reserva memória
_RAIZ=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _RAIZ not in sys.path: sys.path.append(_RAIZ)      # por último, como em motor/formato.py: arquivo da história com o mesmo nome ganha
import audio
from audio import Erro,SR
BAIXA=dict(creationflags=0x4000) if os.name=='nt' else {}
def _roda(*c):
    r=subprocess.run(c,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**BAIXA)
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

# medida ------------------------------------------------------------------------------------------------------------------------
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
        x=audio.le_som(a); u=audio.util(x)
        if u is None: ruins.append(f'{f["id"]}: o áudio está em silêncio'); continue
        ini,dur=u[0]/SR,round((u[1]-u[0])/SR,3); antes=f.get('dur_s') or f.get('dur_estimada_s'); w=os.path.join(audios,f['id']+'.palavras.json'); novo=dict(dur_s=dur)
        if os.path.exists(w):
            try: novo['palavras']=_palavras(w,f['texto'],ini,dur,len(x)/SR)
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

def cortar(pasta,bloco,ouvido,quem,saida,dose=0.,nome=None):
    """Separa o bloco de um personagem nas falas dele. Devolve os ids gravados."""
    if not os.path.isdir(pasta): raise Erro(f'{pasta} não é uma pasta')
    V=versoes(pasta); nome=nome or (next(iter(V)) if len(V)==1 else None)
    if nome not in V: raise Erro(f'há falas de {sorted(V)} em {pasta}; diga qual com --nome' if V else f'não há <nome>.falas.json em {pasta}')
    F=_lista(_json(falas_atual(pasta,nome))); L=[f for f in F if f.get('quem')==quem]
    if not L: raise Erro(f'{quem} não fala em {nome}; há {", ".join(sorted({str(f.get("quem")) for f in F}))}')
    return audio.cortar(L,bloco,ouvido,saida,dose)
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

def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')      # o console do Windows não conhece «−» nem todo acento
    p=argparse.ArgumentParser(prog='voz.py',description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); s=p.add_subparsers(dest='comando',required=True)
    q=s.add_parser('medir',help='mede cada fala e grava uma versão nova do .falas.json'); q.add_argument('pasta',help='pasta do vídeo'); q.add_argument('audios',help='pasta com <id>.wav e, se houver, <id>.palavras.json'); q.add_argument('--nome',help='qual história, se a pasta tiver falas de mais de uma')
    q=s.add_parser('cortar',help='separa o bloco de um personagem em um áudio por fala, com o tempo das palavras'); q.add_argument('pasta',help='pasta do vídeo'); q.add_argument('bloco',help='áudio com todas as falas do personagem, em ordem'); q.add_argument('ouvido',help='o que o Whisper ouviu: [["palavra", ini, fim], ...]'); q.add_argument('quem',help='o personagem, como em "quem" nas falas'); q.add_argument('saida',help='pasta nova'); q.add_argument('--dose',type=float,default=0.,help='toque de robô, de 0 a 1; 0.25 é leve, 0.45 é médio'); q.add_argument('--nome',help='qual história, se a pasta tiver falas de mais de uma')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    try:
        if a.comando=='medir': medir(a.pasta,a.audios,a.nome)
        else: cortar(a.pasta,a.bloco,a.ouvido,a.quem,a.saida,a.dose,a.nome)
    except Erro as e: print(f'erro: {e}',file=sys.stderr); return 2
    return 0
if __name__=='__main__': sys.exit(main())
