"""O que já existe para reusar: personagens, lugares, objetos, ações, efeitos, técnicas, sons e músicas (as fichas de acervo/).
  python comandos/acervo.py listar [--tipo T] [--canal C] [--busca PALAVRAS] [--novos [REF]]
  python comandos/acervo.py folha saida.png [--tipo T] [--canal C] [--busca PALAVRAS] [--novos [REF]] [--zoom N]
  python comandos/acervo.py vistas ID saida.png [--de arquivo.py]      uma pessoa sozinha, em quatro vistas e close, para aprovar antes da história
  python comandos/acervo.py json saida.json
  python comandos/acervo.py ficha ID...              tudo o que se sabe do item; numa música, leia antes de escolher: que música é, para que cena, trecho por trecho
  python comandos/acervo.py exemplo ID...            uma chamada que funciona, com o nome de cada argumento, para copiar
T: personagem, lugar, objeto, acao, efeito (o de imagem), tecnica (um jeito de fazer, que é opção do estúdio e não peça), som, musica. Som e música não entram na folha: ouça com comandos/sons.py. C: o dono (lotus, pixel...) ou livre. --canal mostra o que é do canal e o que é livre; «só livre» é --canal livre.
--novos mostra só o que não estava no acervo da branch main; --novos REF, só o que não estava naquele commit ou branch.
A folha sai no formato da pasta em que o comando roda: dentro de uma história horizontal, lugares e efeitos saem deitados.
Ela grava uma imagem com cada item e o nome embaixo; ela não sobrescreve e não grava dentro do estúdio.
O json é a lista inteira num arquivo só, para outro programa ler; também não sobrescreve. Técnica não entra nele."""
import os,sys,json,argparse,importlib,unicodedata,textwrap
A=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # o estúdio
if __name__=='__main__' or A not in sys.path: sys.path.insert(0,A)      # rodado direto, comandos/ é a primeira do caminho e `import acervo` acharia o comando
if __name__=='__main__': from comandos import daqui; daqui.com_numpy(); daqui.formato()
import numpy as np, estudio, formato
from acervo import TIPOS,fichas,exemplos,cores_de
FUNDO,CELA,TINTA,FRACO,LINHA=[np.array([int(h[i:i+2],16) for i in (1,3,5)],np.float32)/255 for h in ('#1B1D29','#5B6478','#F3ECD6','#A9A6A0','#3A3E50')]

_I=[]
def itens():
    _I or _I.extend(fichas()); return _I
_E={}
def exemplo(d):
    """O exemplo do item (args, kw, funcao...), de EXEMPLOS ou da ficha; {} se não houver."""
    _E or _E.update(exemplos()); return _E.get((d['tipo'],d['id']),{})
def donos(d): return d['canal'] if isinstance(d['canal'],list) else [d['canal']]
def _da_musica(d):
    q=d.get('descricao') or {}; return [*q.get('genero',()),*q.get('clima',()),*q.get('serve_para',()),*(d.get('medido') or {}).get('instrumentos',())]
def incompleta(d):
    """O que falta na ficha de uma música. Quem escolhe não ouve: sem isto ela não entra no acervo. `medido` é conferido contra a partitura em tests/test_sons.py."""
    texto=lambda x:isinstance(x,str) and bool(x.strip()); lista=lambda x:isinstance(x,list) and bool(x) and all(map(texto,x)); q,r,m=[d.get(k) if isinstance(d.get(k),dict) else {} for k in ('descricao','reuso','medido')]; e=q.get('energia') if isinstance(q.get('energia'),dict) else {}; T=q.get('trechos')
    return [n for n,ok in [('direitos',texto(d.get('direitos'))),('descricao.de',texto(q.get('de'))),*((f'descricao.{k}',lista(q.get(k))) for k in ('genero','clima','serve_para','evita')),('descricao.energia',e.get('nivel') in ('baixa','média','alta') and texto(e.get('muda'))),
        ('descricao.trechos',isinstance(T,list) and bool(T) and all(isinstance(t,dict) and set(t)=={'id','ouve','sensacao','cena'} and all(map(texto,t.values())) for t in T)),
        *((f'reuso.{k}',texto(r.get(k))) for k in ('tema','como','ressalva')),('reuso.conferido_s',isinstance(r.get('conferido_s'),list) and len(r['conferido_s'])==2),('reuso.volta',isinstance(r.get('volta'),bool)),
        *((f'medido.{k}',bool(m.get(k))) for k in ('duracao_s','volume_lufs','tom','bpm','instrumentos','trechos','presa_a','tema_de_20s'))] if not ok]
def _liso(s): return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c))
def ja_havia(ref):
    """Os itens ('tipo/id') que o acervo tinha no commit `ref`, pela lista de tests/fichas.json, onde todo item é registrado."""
    import subprocess
    r=subprocess.run(['git','-C',A,'show',f'{ref}:./tests/fichas.json'],stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8')
    if r.returncode: raise SystemExit(f'--novos {ref}: não consegui ler o acervo desse ponto do repositório. Diga um commit ou uma branch que exista: --novos REF ({r.stderr.strip()[:200]})')
    return set(json.loads(r.stdout))
def filtra(tipo=None,canal=None,busca=None,novos=None):
    """Itens por tipo e arquivo. canal: os dele e os livres. busca: todas as palavras, sem ligar para acento nem maiúscula, no id, no resumo ou no arquivo. novos: um commit; só o que ele não tinha."""
    P=_liso(busca or '').replace('_',' ').split(); R=[]; antes=ja_havia(novos) if novos else ()
    for d in itens():
        if f"{d['tipo']}/{d['id']}" in antes: continue
        if tipo and d['tipo']!=tipo: continue
        if canal and not {canal,'livre'}&set(donos(d)): continue
        t=_liso(' '.join((d['id'],d.get('nome',''),d['resumo'],d.get('cena',''),*d.get('variantes',()),*_da_musica(d),d['arquivo'],' '.join(d.get('acoes',[]) if isinstance(d.get('acoes'),list) else [])))).replace('_',' ')
        if all(p in t for p in P): R.append(d)
    return R
def codigo(d): return d.get('codigo',d['id'])
def modulo(d):
    """O módulo Python em que o item mora."""
    return importlib.import_module(d['arquivo'][:-3].replace('/','.'))

# desenho de cada item ------------------------------------------------------------------------------------------------------
class Cenario:
    """Uma sala neutra, montada uma vez, em que cada objeto entra e sai."""
    def __init__(s):
        import motor,moveis,salas; s.motor,s.salas=motor,salas; salas.sala('lotus')
    def nova(s,d=None):
        from motor import Sala,NOMES
        NOMES[:]=s.salas._BASE[0]; s.motor.PAL=s.salas._BASE[1].copy(); s.salas.moveis.rampas()
        if d and d.get('cores'): cores_de(d)()
        s.salas.rampa('nev','#2E3346','#454C61','#5B6478','#727B8E','#8C95A4','#AAB1BA'); S=Sala(cx=90,horiz=130); S.amb,S.forca=.33,.42; return S
    def fundo(s,S): S.comodo(esq=-4,dir=4,fundo=5,teto=5,mat='nev',mat_piso='nev',mat_teto='nev')
def _args(d):
    e=exemplo(d); return e.get('args',[] if e.get('funcao') else [0,3]),{**e.get('kw',{}),**{k:getattr(modulo(d),n) for k,n in e.get('funcao',{}).items()}},e
def _tupla(x): return tuple(_tupla(a) for a in x) if isinstance(x,list) else x
def _objeto(d,larg,alt,C=[]):
    """O móvel sozinho: mede o tamanho dele na tela, duas vezes, e aproxima a câmera até caber na cela."""
    import inspect
    a,k,e=_args(d); C or C.append(Cenario()); f=getattr(modulo(d),codigo(d))
    G=inspect.signature(f); y=G.parameters.get('y'); dado=G.bind_partial(None,*(a if not e.get('folha') else [None,*a]),**k).arguments
    if y is not None and 'y' not in dado and isinstance(y.default,float) and 0<y.default<1.2: k={**k,'y':0.}      # o que vive em cima da mesa aparece no chão
    def monta(sala=False,peca=True):
        S=C[0].nova(d); S.teto=S.fundo=5.
        if sala and e.get('sala')!=[]: S.comodo(**{**dict(esq=-4,dir=4,fundo=5,teto=5,mat='nev',mat_piso='nev',mat_teto='nev'),**{a:_tupla(b) for a,b in (e.get('sala') or {}).items()}})
        elif e.get('sala'): S.esq,S.dir=e['sala']['esq'],e['sala']['dir']
        if peca: f(S,*([_exemplo_folha()] if e.get('folha') else []),*_tupla(a),**k)
        S.guarda_paleta(); return S
    c=e.get('camera',{}); S=monta(); cam=S.cam0.com(**{**c,**({'hz':160} if 'y' in c else {})})
    if d['id'] in ('exterior','interior'): return _reduz(S.render(cam=cam,estavel=True)[40:280],larg,alt)
    q=.4
    for _ in range(2):      # sem a sala em volta, para a sombra não contar
        S=monta(); K=cam.com(f=cam.f*q) if _==0 else cam.com(f=cam.f*q,cx=90-q*(u-cam.cx),hz=160-q*(v-cam.hz)); I=S.render(cam=K,estavel=True); m=np.abs(I-monta(peca=False).render(cam=K,estavel=True)).max(-1)>.004
        if not m.any(): return None
        l=np.where(m.any(1))[0]; h=np.where(m.any(0))[0]; w=min((larg-8)/(h[-1]-h[0]+1),(alt-8)/(l[-1]-l[0]+1)); u=cam.cx+((h[0]+h[-1])/2-K.cx)/q; v=cam.hz+((l[0]+l[-1])/2-K.hz)/q; q=float(np.clip(q*w,.15,5.))
    I=monta(True).render(cam=cam.com(f=cam.f*q,cx=90-q*(u-cam.cx),hz=160-q*(v-cam.hz)),estavel=True); return I[160-alt//2:160-alt//2+alt,90-larg//2:90-larg//2+larg]
def _exemplo_folha():
    from acervo.objetos import cartaz; return cartaz.documento(1.5)
def _reduz(I,larg,alt,m=None):
    """Encaixa a imagem na cela, por pixels inteiros, sem borrar."""
    h,w=I.shape[:2]; q=max(h/alt,w/larg,1.); n,k=max(1,int(h/q)),max(1,int(w/q)); a,b=((np.arange(n)+.5)*h/n).astype(int),((np.arange(k)+.5)*w/k).astype(int); return I[a][:,b] if m is None else (I[a][:,b],m[a][:,b])
def _solto(i,m,larg,alt):
    """Desenho com máscara sobre a cor da cela."""
    l=np.where(m.any(1))[0]; c=np.where(m.any(0))[0]; q=np.s_[l[0]:l[-1]+1,c[0]:c[-1]+1]; i,m=_reduz(i[q],larg-2,alt-2,m[q]); o=np.zeros((*m.shape,3),np.float32)+CELA; o[m]=i[m]; return o
def _pessoa(d,larg,alt,**k): import gente; modulo(d); r=gente.desenha(codigo(d),**k); return _solto(r['img'],r['m'],larg,alt)
def _acao(d,larg,alt):
    import gente; n=codigo(d); modulo(d); a=gente.ACOES[n]; t=(a.get('dur') or 1.)*(.45 if a.get('repete') else .8); r=gente.desenha('florista',(d.get('vistas') or ['frente'])[0],n,t); return _solto(r['img'],r['m'],larg,alt)
def _na_mao(d,larg,alt):
    """Só o objeto, do tamanho da cela: a pessoa é desenhada para dar a pose, e o objeto vai para uma folha à parte."""
    import gente; modulo(d); go=gente.go; T=[]; antes={n:getattr(go,n) for n in ('na_mao','nas_duas','escada_ombro')}
    def so(f):
        def g(t,*a,**k): T or T.append(type(t)(t.E)); f(T[0],*a,**k)
        return g
    def desenha(E): T.clear(); gente._desenha('zelador','frente','segurar',.3,0,(0,0),False,'neutro',codigo(d),E,False,{}); l,c=np.where(T[0].m); return l.min(),l.max()+1,c.min(),c.max()+1
    try:
        for n,f in antes.items(): setattr(go,n,so(f))
        a,b,c,e=desenha(1.); E=min((alt-14)/(b-a),(larg-14)/(e-c),6.); desenha(E)
    finally: [setattr(go,n,f) for n,f in antes.items()]
    return _solto(T[0].img,T[0].m,larg,alt)
def _chama(d,larg,alt):
    f=getattr(modulo(d),codigo(d)); r=f(*_tupla(exemplo(d).get('chama',[])))
    if callable(r): r=r(3.)
    if isinstance(r,tuple): return _solto(r[0],r[1],larg,alt)
    return _reduz(r,larg-2,alt-2)
def _lugar(d,larg,alt):
    import salas
    if '/sala_' not in d['arquivo']: modulo(d)      # as cinco aprovadas entram pelo nome (motor/salas_.py)
    e=exemplo(d); S=salas.sala(codigo(d)); I=S.render(cam=S.abertura.com(**e.get('camera',{})),estado=e.get('estado',{}),estavel=True); return _reduz(I,larg,alt)
_V=[]
def _filme():
    """Um plano neutro, de um ator, para mostrar os efeitos do jeito que o vídeo os desenha."""
    if not _V:
        confere,formato.confere=formato.confere,lambda *a:None      # o estúdio não é a pasta de uma história: não há projeto.json nele a comparar com o formato deste processo
        try: _V.append(estudio.Video('lotus',falas=[],nome='acervo',pasta=A))
        finally: formato.confere=confere
    return _V[0]
CORTE=slice(*formato.escolhe((20,300),(0,formato.H)))      # as linhas da cena que cabem na imagem de um efeito
def _plano_neutro(quem,**k): return estudio.Plano('_acervo',dur=1.5,atores=[estudio.Ator(quem,pos=(0,3.4),acao='segurar',objeto='lanterna')],camera=dict(z=1.1,y=1.35,hz=formato.escolhe(138,110)),legenda=False,**k)
def _sala_neutra():
    import salas
    def monta(): C=Cenario(); S=C.nova(); C.fundo(S); S.deitada=dict(cx=formato.CX); return S
    salas.AMBIENTES.setdefault('_acervo',monta)
def _tecnica(d,larg,alt): _sala_neutra(); return _reduz(_cena(_filme(),getattr(modulo(d),codigo(d))())[CORTE],larg,alt)
def _efeito(d,larg,alt):
    import efeitos,salas
    e=exemplo(d); n=codigo(d)
    if d['id'].startswith('cartela_'): return _chama(d,larg,alt)
    modulo(d); _sala_neutra()
    if e.get('close'): return _reduz(_cena(_filme(),estudio.Plano('_acervo',dur=1.5,legenda=False,close=[estudio.Close(**{k:formato.escolhe(*x) if isinstance(x,list) else x for k,x in q.items()}) for q in e['close']],efeitos=[estudio.Efeito(n,**e.get('kw',{}))]))[CORTE],larg,alt)      # efeito que só vale no rosto de perto
    if e.get('lugar'): import acervo; acervo.todas('lugares'); return _reduz(_cena(_filme(),estudio.Plano(e['lugar'],dur=1.5,legenda=False,camera=e.get('camera'),efeitos=[estudio.Efeito(n,**e.get('kw',{}))])),larg,alt)
    v=_filme(); P=_plano_neutro
    if d['id'].startswith('transicao_'): I=efeitos.TRANSICOES[n](_cena(v,P('florista')),_cena(v,P('padeira'),1.)*np.array([1.,.72,.6],np.float32),.4,np.array([.79,.19,.23],np.float32),5)
    elif d['id'].startswith('moldura_'): I=_cena(v,P('florista',moldura=n))
    else: I=_cena(v,P('florista',efeitos=[estudio.Efeito(n,em=None if n in ('chuva','respingo','linhas','tremor','clarao','particulas','confete') else (0,1.25,3.2) if n in('farelo','plim','feixe') else (.2,0,3.2) if n=='poeira' else 'florista',**e.get('kw',{}))]),.12 if n=='plim' else .9 if n in('clarao','confete') else .5)
    return _reduz(I[CORTE],larg,alt)
def _cena(v,p,t=.5): p.monta({}); p.i=0; p.ini=0.; return v.cena(p,t)
def desenho(d,larg,alt):
    """Imagem do item para a cela (altura, largura, 3), ou None quando ele não tem figura própria."""
    if d['tipo'] in SEM_FIGURA: return None
    if d['tipo']=='personagem': return _pessoa(d,larg,alt,vista=d['vistas'][0],acao='sentado' if d['id']=='gato' else 'em_pe',t=.4)
    if d['tipo']=='lugar': return _lugar(d,larg,alt)
    if d['tipo']=='acao': return _acao(d,larg,alt)
    if d['tipo']=='efeito': return _efeito(d,larg,alt)
    if d['tipo']=='tecnica': return _tecnica(d,larg,alt)
    return _na_mao(d,larg,alt) if d['id'].startswith('mao_') else _chama(d,larg,alt) if d['id'].startswith('desenho_') and 'codigo' in d else _objeto(d,larg,alt)

# folha -----------------------------------------------------------------------------------------------------------------------
CELAS=dict(personagem=(84,134),lugar=(formato.W//2,formato.H//2),objeto=(96,90),acao=(84,120),efeito=formato.escolhe((90,140),(160,90)),tecnica=formato.escolhe((90,140),(160,90))); COLUNAS=formato.escolhe(12,6); SEM_FIGURA=('som','musica')
def _escreve(img,s,x,y,cor,neg=False):
    import fonte
    M=[]      # a fonte não tem sublinhado: ele entra como um traço embaixo da letra
    for i,p in enumerate(s.split('_')):
        if i: q=np.zeros((fonte.escreve('a').shape[0],6),bool); q[-3,1:5]=True; M.append(q)
        if p: M.append(fonte.escreve(p,'p',neg))
    m=np.concatenate(M,1); h,w=m.shape; w=min(w,img.shape[1]-x); img[y:y+h,x:x+w][m[:,:w]]=cor
def _quebra(s,larg):
    """Nome em até duas linhas, partindo no sublinhado."""
    import fonte; L=['']
    for p in s.replace('_','_ ').split():
        if L[-1] and fonte.largura(L[-1]+p)>larg: L.append('')
        L[-1]+=p
    return L[:3]
def folha(saida,tipo=None,canal=None,busca=None,zoom=None,novos=None):
    from io_ import write
    saida=os.path.abspath(saida)
    if os.path.exists(saida): raise SystemExit(f'{saida} já existe; escolha outro nome')
    if os.path.commonpath([A,saida])==A if os.path.splitdrive(A)[0].lower()==os.path.splitdrive(saida)[0].lower() else False: raise SystemExit('a folha não fica dentro do estúdio; grave na pasta da história')
    R=filtra(tipo,canal,busca,novos)
    if not R: raise SystemExit('nenhum item com esse filtro')
    R=[d for d in R if d['tipo'] not in SEM_FIGURA]
    if not R: raise SystemExit('som e música não têm imagem; ouça com: python comandos/sons.py ouvir ID')
    B=[]; larg=0; ruins=[]
    for tp in CELAS:
        L=[d for d in R if d['tipo']==tp]; 
        if not L: continue
        w,h=CELAS[tp]; n=min(COLUNAS,len(L)); W=8+n*(w+8); H=20+-(-len(L)//COLUNAS)*(h+42); b=np.zeros((H,max(W,120),3),np.float32)+FUNDO; _escreve(b,f'{tp.upper()} ({len(L)})',8,4,TINTA,True); b[17:18,8:-8]=LINHA
        for i,d in enumerate(L):
            x,y=8+(i%COLUNAS)*(w+8),22+(i//COLUNAS)*(h+42); b[y:y+h,x:x+w]=CELA
            try: I=desenho(d,w,h)
            except Exception as e: I=None; ruins.append((d['tipo'],d['id'],f'{type(e).__name__}: {e}'))
            if I is None: _escreve(b,'sem imagem',x+12,y+h//2-6,FRACO)
            else: a,c=I.shape[:2]; b[y+(h-a if tp in('personagem','acao') else (h-a)//2):,x+(w-c)//2:][:a,:c]=I
            for j,s in enumerate(_quebra(d['id'],w)): _escreve(b,s,x,y+h+2+j*11,TINTA)
        B.append(b); larg=max(larg,b.shape[1])
    o=np.concatenate([np.concatenate([b,np.zeros((b.shape[0],larg-b.shape[1],3),np.float32)+FUNDO],1) for b in B],0); z=zoom or (2 if o.shape[0]<=700 else 1)
    os.makedirs(os.path.dirname(saida),exist_ok=True); write(saida,o,z); print(saida,len(R),'itens',f'{o.shape[1]*z}x{o.shape[0]*z}')
    for r in ruins: print('NÃO DESENHOU:',*r)
    return ruins
def vistas(quem,saida,de=None,zoom=4):
    """Uma pessoa sozinha: em cima, o corpo em quatro vistas; embaixo, o close de frente, de lado e com duas expressões. `de` é o arquivo que a registra, se ela ainda não está no acervo."""
    from io_ import write
    import gente,rosto; saida=os.path.abspath(saida)
    if os.path.exists(saida): raise SystemExit(f'{saida} já existe; escolha outro nome')
    if de:
        s=importlib.util.spec_from_file_location('_de_quem',os.path.abspath(de)); m=importlib.util.module_from_spec(s); sys.path.insert(0,os.path.dirname(os.path.abspath(de))); s.loader.exec_module(m)
    if quem=='gato': raise SystemExit("gato: o corpo dele só existe em vista='lado', e o close, em 'frente'; não há as quatro vistas desta folha. Veja o gato com: acervo.py folha saida.png --busca gato. Ações dele: "+', '.join(gente.ACOES_GATO))
    d=next((d for d in itens() if d['tipo']=='personagem' and codigo(d)==quem),None)
    if d: modulo(d)      # quem não é do elenco de sempre só se registra ao ser importado
    if not gente.existe(quem): raise SystemExit(f"{quem}: não existe. Há {', '.join(sorted(gente.QUEM))}; se a pessoa está no arquivo da história, diga --de arquivo.py")
    corpo=[(n,gente.desenha(quem,v,'em_pe',.4)) for n,v in (('frente','frente'),('lado','lado'),('3/4 de costas','3q_costas'),('costas','costas'))]
    proprio=quem in gente.PROPRIOS; perto=[(n,rosto.busto(quem,v,expressao=e,perto=.6 if proprio else 1.)) for n,v,e in (('close','frente','neutro'),('close de lado','lado','neutro'),('feliz','frente','feliz'),('bravo','frente','bravo'))] if quem in rosto.GENTE or proprio else []
    B=[]
    for L,w,h in ((corpo,104,134),(perto,104,124)):
        if not L: continue
        b=np.zeros((h+16,8+len(L)*(w+8),3),np.float32)+FUNDO
        for i,(n,r) in enumerate(L):
            x=8+i*(w+8); b[2:2+h,x:x+w]=CELA; I=_solto(r['img'],r['m'],w,h); a,c=I.shape[:2]; b[2+h-a:2+h,x+(w-c)//2:][:,:c]=I; _escreve(b,n,x,h+4,TINTA)
        B.append(b)
    os.makedirs(os.path.dirname(saida),exist_ok=True); write(saida,np.concatenate(B,0),zoom); print(saida); return saida
def exporta(saida):
    if os.path.exists(saida): raise SystemExit(f'{saida} já existe; escolha outro nome')
    I=para_fora(); f=open(saida,'x',encoding='utf-8',newline='\n')
    with f: f.write('{"versao":1,"itens":[\n'+',\n'.join(json.dumps(d,ensure_ascii=False) for d in I)+'\n]}\n')
    print(saida,len(I),'itens')
def para_fora():
    """O que outro programa lê: as peças. Técnica é opção do estúdio, e a biblioteca do ClipForge (library/contract.py) não tem um tipo para ela."""
    return [d for d in itens() if d['tipo']!='tecnica']
def lista(tipo=None,canal=None,busca=None,novos=None):
    R=filtra(tipo,canal,busca,novos)
    if not R: print('nada no acervo com esse filtro'); return
    n=max(len(d['id']) for d in R)
    for tp in TIPOS:
        L=[d for d in R if d['tipo']==tp]
        if L: print(f'\n{tp} ({len(L)})')
        for d in L:
            x=''; ac=d.get('acoes')
            if isinstance(ac,list): x+=' · ações: '+', '.join(ac)
            if d.get('variantes'): x+=' · variantes: '+', '.join(d['variantes'])
            if d.get('cena'): x+=' · cena: '+d['cena']
            if d.get('onde'): x+=' · como funciona: '+d['onde']
            if d.get('vistas') and tp!='personagem' or d['id']=='gato': x+=' · só de '+', '.join(d['vistas'])
            print(f"  {d['id']:<{n}}  {'/'.join(donos(d)):<7} {d['resumo']} [{d['arquivo']}]{x}")
            if tp=='musica' and not incompleta(d):
                q,m=d['descricao'],d['medido']; [print(f"  {'':<{n}}  {a}: {b}") for a,b in (('gênero',', '.join(q['genero'])),('clima',f"{', '.join(q['clima'])}; energia {q['energia']['nivel']}"),('medido',f"{m['tom']}, {m['bpm'][0]} a {m['bpm'][1]} batidas por minuto, {str(m['duracao_s']).replace('.',',')} s; {', '.join(m['instrumentos'])}"),('serve para','; '.join(q['serve_para'])),('inteira',f"comandos/acervo.py ficha {d['id']}"))]
def ficha(d):
    """A ficha inteira, em texto."""
    L=[f"{d['id']} ({d['tipo']}), dono: {'/'.join(donos(d))}",d['resumo'],f"arquivo: {d['arquivo']}"]; s=lambda x:str(x).replace('.',',')
    if d['tipo']!='musica': L+=[f"{k}: {v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)}" for k,v in d.items() if k not in ('id','tipo','canal','resumo','arquivo')]; return '\n'.join(L)
    q,r,m,a=d['descricao'],d['reuso'],d['medido'],d.get('aprovacao'); quem={t['id']:t for t in q['trechos']}
    L+=[f"feita para: {d.get('feita_para','')}",f"direitos: {d['direitos']}",f"aprovação: «{a['palavras']}» ({a['data']}; {a['onde']})" if a else 'aprovação: nenhuma','',
        '# Medido na partitura',f"tom: {m['tom']} · {m['bpm'][0]} a {m['bpm'][1]} batidas por minuto · {s(m['duracao_s'])} s · {s(m['volume_lufs'])} LUFS",f"instrumentos: {', '.join(m['instrumentos'])}",f"presa a {m['presa_a']['planos']} planos e às falas {', '.join(m['presa_a']['falas']) or 'nenhuma'} da história original",'',
        f"# Descrição ({q['de']})",f"gênero: {', '.join(q['genero'])}",f"clima: {', '.join(q['clima'])}",f"energia: {q['energia']['nivel']}; {q['energia']['muda']}",f"serve para (sugestão): {'; '.join(q['serve_para'])}",f"melhor evitar (sugestão): {'; '.join(q['evita'])}",'',
        '# Reuso',f"tema sozinho: {r['tema']}, de {r['conferido_s'][0]} a {r['conferido_s'][1]} s; com 20 s, {m['tema_de_20s']['bpm'][0]} a {m['tema_de_20s']['bpm'][1]} batidas por minuto",f"emenda em volta: {'sim' if r['volta'] else 'não'}",r['como'],f"ressalva: {r['ressalva']}",'','# Trechos, em ordem']
    return '\n'.join(L+[f"{s(x[0])} a {s(x[1])} s  {i}{f' ({x[2]} por minuto)' if x[2] else ''}: {quem[i]['ouve']}. Sensação: {quem[i]['sensacao']}. Cena: {quem[i]['cena']}. Toca: {', '.join(x[3])}" for i,x in m['trechos'].items()])
def _tinta(d):
    """A linha que registra as cores do assunto, quando o item precisa dela: sem isso a sala recusa o nome da cor."""
    if d['tipo']!='objeto' or not d.get('cores'): return ''
    f=cores_de(d); f=getattr(f,'func',f); return f"from {f.__module__} import {f.__name__}; {f.__name__}({repr('pronta') if d['cores']=='padaria.tinge' else ''})      # as cores deste assunto, uma vez\n"
def chamada(d):
    """O texto de um exemplo: o import e a chamada com o nome de cada argumento, porque a ordem deles muda de um móvel para outro."""
    import inspect
    n=codigo(d); m=d['arquivo'][:-3].replace('/','.')
    if d['tipo']=='som':      # uma linha da lista de efeitos (som/pista.py)
        i=n+''.join(':'+v for v in list(d.get('variantes',()))[:1]); return json.dumps({'som':i,'plano':1,'em':.5,**({'fundo':True,'ate':{'plano':1,'fim':0}} if d.get('fundo') else {})},ensure_ascii=False)+f'      # ouvir: python comandos/sons.py ouvir {i}'
    if d['tipo']=='musica': return f'python comandos/sons.py tema {n} 20 tema.wav      # a trilha inteira: python comandos/sons.py compor {n} <tempos.json> <saida.wav>'
    if d['tipo']=='personagem':
        import gente      # quem já vem com o elenco não pede import
        return ('' if m.split('.')[-1] in gente.gente_elenco.DE_CASA else f"from {m[:m.rindex('.')]} import {m.split('.')[-1]}\n")+f"Ator({n!r}, pos=(0, 3.6), acao={'sentado' if n=='gato' else 'em_pe'!r})"
    if d['tipo']=='lugar': return f"from {m[:m.rindex('.')]} import {m.split('.')[-1]}\nv.plano({n!r}, ...)" if '/sala_' not in d['arquivo'] else f"v.plano({n!r}, ...)"
    if d['tipo']=='acao': return f"Ator('florista', pos=(0, 3.6), acao={n!r}{'' if not d.get('vistas') else ', vista='+repr(d['vistas'][0])})"
    if d['tipo']=='tecnica': return exemplo(d)['chamada']
    if d['id'].startswith('mao_'): return f"Ator('zelador', pos=(0, 3.6), acao='segurar', objeto={n!r})"
    if d['id'].startswith('transicao_'): return f"v.plano(..., entra=({n!r}, .5))"
    if d['id'].startswith('moldura_'): return f"v.plano(..., moldura={n!r})"
    a,k,e=_args(d)
    if 'chama' in e: return f"from {m} import {n}\n{n}({', '.join(map(repr,_tupla(e['chama'])))})"
    if e.get('close'): return f"import {m}\nv.plano(None, close=[{', '.join('Close('+', '.join([repr(q['quem'])]+[f'{x}={formato.escolhe(*y) if isinstance(y,list) else y!r}' for x,y in q.items() if x!='quem'])+')' for q in e['close'])}], efeitos=[Efeito({n!r})])"
    if d['tipo']=='efeito' and not d['id'].startswith('cartela_'): return (f"import {m}\n" if d['arquivo'].endswith('extras.py') else '')+f"Efeito({', '.join([repr(n)]+[f'{x}={y!r}' for x,y in k.items()])})"
    if e.get('folha'): return f"from {m} import {n}\n{n}(S, imagem, x=0, z=3)"
    N=list(inspect.signature(getattr(modulo(d),n)).parameters)[1:]; nomes={**dict(zip(N,map(repr,_tupla(a)))),**{x:e['funcao'][x] if x in e.get('funcao',{}) else repr(_tupla(y)) for x,y in k.items()}}
    return f"from {m} import {', '.join([n,*e.get('funcao',{}).values()])}\n{n}({', '.join(['S']+[f'{x}={y}' for x,y in nomes.items()])})"
def main(argv=None):
    for f in (sys.stdout,sys.stderr):
        if hasattr(f,'reconfigure'): f.reconfigure(encoding='utf-8',errors='replace')      # o console do Windows não conhece «−» nem todo acento
    p=argparse.ArgumentParser(prog='acervo.py',description='O que já existe no estúdio para reusar.'); s=p.add_subparsers(dest='comando',required=True)
    for n,h in (('listar','escreve o que existe'),('folha','imagem com cada item e o nome embaixo'),('json','a lista inteira num arquivo')):
        q=s.add_parser(n,help=h,description=h)
        if n!='listar': q.add_argument('saida',help='arquivo a criar (não sobrescreve)')
        if n=='json': continue
        q.add_argument('--tipo',choices=TIPOS); q.add_argument('--canal',help='dono: mostra os itens dele e os livres; «livre» mostra só os livres'); q.add_argument('--busca',help='palavras no nome, no resumo ou no arquivo')
        q.add_argument('--novos',nargs='?',const='main',metavar='REF',help='só o que não estava no acervo da main, ou do commit REF')
        if n=='folha': q.add_argument('--zoom',type=int,help='1 a 4; sem ele, escolhe pelo tamanho')
    q=s.add_parser('vistas',help='uma pessoa em quatro vistas e close',description='uma pessoa em quatro vistas e close, para aprovar antes da história'); q.add_argument('id'); q.add_argument('saida',help='arquivo a criar (não sobrescreve)'); q.add_argument('--de',help='arquivo .py que registra a pessoa, se ela ainda não está no acervo')
    q=s.add_parser('ficha',help='tudo o que se sabe do item',description='tudo o que se sabe do item'); q.add_argument('ids',nargs='+',help='nome do item, como em listar')
    q=s.add_parser('exemplo',help='uma chamada que funciona, para copiar',description='uma chamada que funciona, para copiar'); q.add_argument('ids',nargs='+',help='nome do item, como em listar')
    a=p.parse_args((sys.argv[1:] if argv is None else argv) or ['-h'])
    if a.comando=='listar': lista(a.tipo,a.canal,a.busca,a.novos); return 0
    if a.comando=='vistas': vistas(a.id,a.saida,a.de); return 0
    if a.comando in ('exemplo','ficha'):
        import difflib; ruim=0
        for i in a.ids:
            L=[d for d in itens() if d['id']==i] or [d for d in itens() if codigo(d)==i]
            if not L: print(f"{i}: não existe no acervo. Parecidos: {', '.join(difflib.get_close_matches(i,[d['id'] for d in itens()],4,.5)) or 'nenhum'}"); ruim=1
            for d in L if a.comando=='ficha' else (): print(ficha(d)+'\n')
            for d in L if a.comando=='exemplo' else (): print(f"# {d['id']} ({d['tipo']}): {d['resumo']}\n{_tinta(d)}{chamada(d)}")
        return ruim
    if a.comando=='json': exporta(a.saida); return 0
    return 1 if folha(a.saida,a.tipo,a.canal,a.busca,a.zoom,a.novos) else 0
if __name__=='__main__': sys.exit(main())
