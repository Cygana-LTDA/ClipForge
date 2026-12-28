"""O que `confere` faz com um aviso: de que planos ele quer saber, o que o vídeo já disse que é de propósito e a conta do fim. As conferências em si são de render_.py;
aqui moram também as que não precisam do desenho pronto (fala que estica o plano, parede que não foi criada). Nada daqui muda um desenho nem a chave do cache."""
import re
import numpy as np, formato
QPS=12
def escolha(args,n):
    """Os planos pedidos na linha de comando, contados de 1: ['3','7-9'] -> [3,7,8,9]. None = todos. Plano que não existe é erro: calado, pareceria sem aviso."""
    R=set()
    for a in args:
        m=re.fullmatch(r'(\d+)(?:-(\d+))?',a)
        if not m: raise SystemExit(f'plano {a!r}: escreva os números, como em «confere 3 7-9»')
        i,f=int(m[1]),int(m[2] or m[1])
        if not 1<=i<=f<=n: raise SystemExit(f'plano {a}: este vídeo vai do plano 1 ao {n}')
        R|=set(range(i,f+1))
    return sorted(R) or None
def pede(args,n,comando):
    """`escolha`, dizendo quais planos entram: em `quadros 4 9` os números são o primeiro e o último, e aqui, cada um dos pedidos."""
    so=escolha(args,n); nomes=list(map(str,so or ())); diz=f'{comando}: '+(f'todos os {n} planos' if not so else f'só o plano {nomes[0]}' if len(so)==1 else f'só os planos {", ".join(nomes[:-1])} e {nomes[-1]}')
    if len(args)==2 and so and len(so)==2 and so[1]-so[0]>1 and not any('-' in a for a in args): diz+=f' (do {so[0]} ao {so[1]}: {comando} {so[0]}-{so[1]})'
    print(diz,flush=True); return so
class Avisos(list):
    """Os avisos de um vídeo, na ordem, sem repetir. Quem está em Plano(de_proposito=['pedaço do aviso', ...]) não entra na lista, e no fim se diz quantos foram.
    so = os planos pedidos, de 1 em diante: aviso de outro plano também fica de fora. Aviso sem plano (duração, fala esquecida) entra sempre."""
    def __init__(s,v,so=None,fala=True): s.v,s.so,s.fala=v,so,fala; s.calados=0; s.usou=set()
    def poe(s,texto,plano=None):
        m=re.match(r'plano (\d+)\b',texto); i=plano or (int(m[1]) if m else None)
        if texto in s or i and s.so and i not in s.so: return
        if i:
            L=[q for q in getattr(s.v.planos[i-1],'de_proposito',()) if q in texto]
            if L: s.calados+=1; s.usou|={(i,q) for q in L}; return
        s.append(texto)
        if s.fala: print('- '+texto,flush=True)
    def fecha(s):
        """O que foi calado sem haver mais o que calar vira aviso: senão ele esconderia o próximo problema igual."""
        for p in s.v.planos:
            for q in getattr(p,'de_proposito',()):
                if (p.i+1,q) not in s.usou and not (s.so and p.i+1 not in s.so): s.append(f'plano {p.i+1}: de_proposito={q!r} não calou nenhum aviso: tire, ou confira o texto'); s.fala and print('- '+s[-1])
        n=len(s); c=f' ({s.calados} de propósito, calado{"s" if s.calados>1 else ""})' if s.calados else ''
        if s.fala: print((f'{n} aviso{"s" if n>1 else ""}' if n else 'nenhum aviso')+c)
        return list(s)
def esticado(p):
    """O aviso do plano que pediu `dur` e ficou maior por causa das falas; None se coube."""
    if not p.falas or p.dur_pedida is None or p.dur-p.dur_pedida<1/QPS-1e-6: return None
    n=lambda x:f'{x:.2f}'.rstrip('0').rstrip('.').replace('.',','); fala=max(ini+tb-ta for _,ta,tb,ini in p.trechos)
    return f'plano {p.i+1}: pediu dur={n(p.dur_pedida)} s e ficou com {n(p.dur)} s, porque dur é o mínimo e '+(f'a fala acaba em {n(fala)} s: a folga= de {n(p.folga)} s é que passou; diminua a folga ou tire o dur' if fala<=p.dur_pedida+1e-6 else f'a fala só acaba em {n(fala)} s: tire o dur, corte a fala ou passe parte dela para o plano seguinte')
def sem_parede(S,cam,prof):
    """Quantos pixels da tela mostram o vazio onde estaria a parede da direita, que `comodo` só cria sozinho quando dir < 3."""
    if not 3<=S.dir<90 or 'parede_dir' in S.grupos or S.ceu is not None: return 0
    y,x=np.mgrid[0:formato.H,0:formato.W]; k=~np.isfinite(prof); O=cam.O; d=np.stack([(x[k]-cam.cx+.5)/cam.f,(cam.hz-y[k]-.5)/cam.f,np.ones(int(k.sum()))],-1)@cam.R.T
    with np.errstate(divide='ignore',invalid='ignore'): t=(S.dir-O[0])/d[:,0]
    P=O+t[:,None]*d; return int(((t>0)&(P[:,1]>0)&(P[:,1]<S.teto)&(P[:,2]<S.fundo)).sum())
