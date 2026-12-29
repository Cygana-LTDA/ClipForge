"""Um bloco de voz com várias falas em ordem, separado em um arquivo por fala, com o tempo das palavras."""
import json,os,re,unicodedata
import numpy as np
from audio.analisar.fala import util
from audio.analisar.volume import db,rms
from audio.base.erros import Erro
from audio.base.ffmpeg import grava_mono,le_som
from audio.base.sinal import SR
from audio.editar.pista import _num,_s,abre_json
from audio.tratar.voz import com_robo
def _letras(p): return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFD',p.lower()).encode('ascii','ignore').decode())
def _entre(som,fim,ini):
    """(meio, tamanho) do silêncio mais longo entre duas falas, em centésimos. O Whisper erra a borda da palavra depois da pausa: procura um pouco antes do fim de uma e depois do começo da outra."""
    a,b=max(0,int((fim-.25)*100)),min(len(som),int((ini+.35)*100)); melhor=(0,(a+b)//2); c=0
    for j in range(a,b+1):
        if j<b and not som[j]: c+=1; continue
        if c>melhor[0]: melhor=(c,j-c//2-1)
        c=0
    return melhor[1],melhor[0]
def cortar(L,bloco,ouvido,saida,dose=0.):
    """Separa o bloco nas falas de L, em ordem: [{'id', 'texto'}, ...]. Devolve os ids gravados. De que história elas são é com quem chama."""
    if os.path.exists(saida): raise Erro(f'{saida} já existe; escolha outra pasta')
    W=abre_json(ouvido); T=[t for f in L for t in f['texto'].split()]
    if not isinstance(W,list) or not all(isinstance(w,list) and len(w)==3 and isinstance(w[0],str) and _num(w[1]) and _num(w[2]) and -1<=w[1]<=w[2] for w in W): raise Erro(f'{ouvido}: precisa ser [["palavra", ini, fim], ...] em segundos')
    if any(b[1]<a[1] for a,b in zip(W,W[1:])): raise Erro(f'{ouvido}: há tempo fora de ordem')      # a primeira pode começar um pouco antes do zero: quem transcreve costuma pôr silêncio na frente
    if [_letras(w[0]) for w in W]!=[_letras(t) for t in T]: raise Erro(f'o áudio não bate com o roteiro, e nada foi gravado.\n  ouvi:    {" ".join(w[0] for w in W)}\n  roteiro: {" ".join(T)}')
    x=le_som(bloco)[:,0].astype(float)
    if W[-1][1]>=len(x)/SR: raise Erro(f'{ouvido}: passa do fim do áudio')
    h=SR//100; forca=lambda y:np.sqrt((y[:len(y)//h*h].reshape(-1,h)**2).mean(1)); e=forca(x); som=e>e.max()*.03; y=com_robo(x,dose); C=[0]; k=0; N=[]
    for f in L[:-1]:
        k+=len(f['texto'].split()); meio,vao=_entre(som,W[k-1][2],W[k][1]); C.append(meio*h)
        if vao<8: print(f'ATENÇÃO: só {vao*10} ms de silêncio antes de «{T[k]}»; ouça {f["id"]} e a fala seguinte')
    C.append(len(x)); y=y*db(-19)/max(rms(y[:,None]),1e-9); y*=min(1,.95/np.abs(y).max()); folga=SR//50; k=0; R=[]
    for f,c0,c1 in zip(L,C,C[1:]):
        u=util(x[c0:c1,None]) if c1>c0 else None; n=len(f['texto'].split()); w=W[k:k+n]; k+=n
        if u is None: raise Erro(f'{f["id"]}: não achei som onde ela deveria estar; nada foi gravado')
        a,b=c0+u[0],c0+u[1]; z=y[a:b].copy(); r=min(SR//200,len(z)//2); z[:r]*=np.linspace(0,1,r); z[-r:]*=np.linspace(1,0,r); z=np.pad(z,folga); D=len(z)/SR; P=[]; antes=0.
        for _,i,j in w: i=max(antes,min(max((i-a/SR)+.02,0),D-.04)); j=max(i+.04,min(j-a/SR+.02,D)); P.append([i,j]); antes=j
        q=np.where(forca(z)>.02*np.abs(z).max())[0]; P[0][0]=max(0.,min(q[0]*.01,P[0][1]-.04)); P[-1][1]=min(D,max((q[-1]+1)*.01,P[-1][0]+.04))      # a primeira e a última vão para a borda do som
        R.append((f,z,[[round(i,3),round(j,3)] for i,j in P])); N.append((b-a)/SR)
    os.makedirs(saida)
    for (f,z,P),d in zip(R,N):
        grava_mono(os.path.join(saida,f['id']+'.wav'),z)
        with open(os.path.join(saida,f['id']+'.palavras.json'),'x',encoding='utf-8',newline='\n') as g: json.dump(P,g)
        print(f'{f["id"]:<16} {_s(d)} s  {f["texto"]}')
    return [f['id'] for f in L]
