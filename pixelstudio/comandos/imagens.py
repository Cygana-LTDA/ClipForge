"""Uma imagem por item do acervo, para a biblioteca mostrar (docs/index.html#biblioteca).
  python comandos/imagens.py --lista                      {item, stamp} de cada item, um JSON por linha
  python comandos/imagens.py --pasta PASTA [--item T/ID]  desenha e diz cada arquivo, um JSON por linha; sem --item, tudo
O `stamp` muda quando muda a ficha, o arquivo do item ou o código que o desenha: é ele que diz qual imagem ficou velha.
As imagens saem no formato da pasta em que o comando roda. A biblioteca guarda uma por item, a vertical.
Item que declara não ter figura própria ({'sem_imagem': True} no exemplo) sai com o motivo, em `why`; som e música também, já na lista."""
import os,sys,json,re,argparse,hashlib
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __name__=='__main__' or A not in sys.path: sys.path.insert(0,A)
if __name__=='__main__': from comandos import daqui; daqui.com_numpy(); daqui.formato()
import numpy as np
from comandos import acervo as C
import formato
from motor import W,H
VERSAO=1      # some um quando este comando passar a desenhar de outro jeito: todas as imagens são refeitas
CELAS=dict(personagem=(100,150),lugar=(W,H),objeto=(170,170),acao=(110,150),efeito=formato.escolhe((180,280),(W,H))); ZOOM=dict(lugar=2,efeito=2)      # pixels da tela do estúdio; o zoom é inteiro, para o pixel não borrar
SEM='a ficha diz que este item não tem figura própria'; SEM_SOM='som e música não têm imagem'
COMPARA=dict(raio_ceu=1,tremor=1)      # efeitos que um quadro só não mostra, e a versão de como são mostrados: some um ao mudar
SO_TEXTO=('resumo','nome','canal','arquivo','exemplo')      # o que se lê na ficha e não muda o desenho
_L={}
def _le(p):
    if p not in _L:
        with open(os.path.join(A,p),encoding='utf-8') as f: _L[p]=f.read()
    return _L[p]
def _comum(d):
    """O código que desenha este tipo de item, além do arquivo dele."""
    gente=d['tipo'] in('personagem','acao') or d['id'].startswith('mao_'); P=['gente'] if gente else ['motor','gente'] if d['tipo']=='efeito' else ['motor']
    return [f'{p}/{n}' for p in P for n in sorted(os.listdir(os.path.join(A,p))) if n.endswith('.py')]+([] if gente else ['salas.py','estudio.py'])
def _usados(a,V):
    """O arquivo do item e os outros do acervo que ele importa."""
    if a in V: return V
    V.append(a)
    for p,n in re.findall(r'^\s*from acervo\.(\w+)(?:\.\w+)? import (.+)$',_le(a),re.M):
        for x in re.findall(r'\w+',n)+re.findall(rf'from acervo\.{p}\.(\w+) import',_le(a)):
            if os.path.exists(os.path.join(A,'acervo',p,x+'.py')): _usados(f'acervo/{p}/{x}.py',V)
    return V
def carimbo(d):
    if d['tipo'] in C.SEM_FIGURA: return hashlib.sha256(repr((VERSAO,d['tipo'],SEM_SOM)).encode()).hexdigest()[:24]      # nada a desenhar, em nenhuma versão do som
    h=hashlib.sha256(repr((VERSAO,CELAS[d['tipo']],sorted((k,v) for k,v in d.items() if k not in SO_TEXTO),C.exemplo(d))).encode())
    if d['tipo']=='efeito' and d['id'] in COMPARA: h.update(f"compara {COMPARA[d['id']]}".encode())
    for p in [*_usados(d['arquivo'],[]),*_comum(d)]: h.update(p.encode()+hashlib.sha256(_le(p).encode()).digest())
    return h.hexdigest()[:24]
def nome(d): return f"{d['tipo']}/{d['id']}"
def _diz(**k): print(json.dumps(k,ensure_ascii=False),flush=True)
def _de_perto(d,I):
    """Efeito pequeno (uma gota, um brilho) some ao lado da pessoa inteira: a imagem é cortada em volta do que ele muda."""
    if C.exemplo(d).get('lugar') or C.exemplo(d).get('close') or d['id'].split('_')[0] in('cartela','transicao','moldura'): return I
    t=.12 if d['id']=='plim' else .9 if d['id'] in('clarao','confete') else .5      # o mesmo instante de acervo._efeito
    m=np.abs(I-C._reduz(C._cena(C._filme(),C._plano_neutro('florista'),t)[C.CORTE],*CELAS['efeito'])).max(-1)>.03
    if not m.any(): return I
    H,L=m.shape; l=np.where(m.any(1))[0]; c=np.where(m.any(0))[0]; w=max(96,c[-1]-c[0]+40,(l[-1]-l[0]+40)*2//3); h=max(96,l[-1]-l[0]+40,w*2//3)
    if w*h>.4*H*L: return I
    y=int(np.clip((l[0]+l[-1])//2-h//2,0,H-h)); x=int(np.clip((c[0]+c[-1])//2-w//2,0,L-w)); return I[y:y+h,x:x+w]
def _compara(d):
    """O relâmpago ao lado da mesma cena sem ele; o tremor como a soma de três posições da tela, mais afastadas que no vídeo."""
    k=(d['tipo'],d['id']); e=C.exemplo(d)
    def com(**kw):
        C._E[k]={**e,'kw':{**e.get('kw',{}),**kw}}
        try: return C.desenho(d,*CELAS['efeito'])
        finally: C._E[k]=e
    if d['id']=='tremor': return com(px=0)*.5+com(px=8)*.25+com(px=-8)*.25
    I=com(); m=I.shape[1]//2; I[:,:m]=com(v=0.)[:,:m]; I[:,m-1:m+1]=1.; return I
def _uma(d,pasta):
    from io_ import write
    if d['tipo'] in C.SEM_FIGURA: return dict(why=SEM_SOM)
    I=None if C.exemplo(d).get('sem_imagem') else C.desenho(d,*CELAS[d['tipo']])
    if I is not None and d['tipo']=='efeito': I=_compara(d) if d['id'] in COMPARA else _de_perto(d,I)
    if I is None: return dict(why=SEM)
    s=os.path.join(pasta,nome(d).replace('/','-')+'.png'); write(s,I,3 if max(I.shape)<200 else ZOOM.get(d['tipo'],3)); return dict(file=s)
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')
    p=argparse.ArgumentParser(prog='imagens.py',description='Uma imagem por item do acervo.'); g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--lista',action='store_true',help='só o carimbo de cada item'); g.add_argument('--pasta',help='onde gravar as imagens, fora do estúdio'); p.add_argument('--item',action='append',help='tipo/id (repetível)'); a=p.parse_args(argv)
    T={nome(d):d for d in C.para_fora()}; fora=[i for i in a.item or [] if i not in T]
    if fora: p.error('não existe no acervo: '+', '.join(fora))
    R=[T[i] for i in a.item or T]
    if a.lista:
        for d in R: _diz(item=nome(d),stamp=carimbo(d),**(dict(why=SEM_SOM) if d['tipo'] in C.SEM_FIGURA else {}))
        return 0
    pasta=os.path.abspath(a.pasta)
    if pasta.lower().startswith(A.lower()+os.sep): p.error('a pasta fica fora do estúdio')
    os.makedirs(pasta,exist_ok=True)
    for d in R:
        try: _diz(item=nome(d),**_uma(d,pasta))
        except Exception as e: _diz(item=nome(d),why=f'não desenhou: {type(e).__name__}: {e}'[:300])
    return 0
if __name__=='__main__': sys.exit(main())
