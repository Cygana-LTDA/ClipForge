"""Os sons e as músicas do acervo (audio/acervo/sons e audio/acervo/musicas). A música inteira leva a marca `render`.

sons.json guarda a impressão de cada som: o volume em dB por fatia de tempo e por faixa de frequência, com 0,25 dB de folga.
Não é um hash das amostras porque seno, exponencial e FFT arredondam o último bit de um jeito em cada processador e versão do
numpy, e o ruído de um som passa por eles: o mesmo som, ao ouvido, daria outro hash. A folga é menor do que se ouve, e
qualquer mudança de nota, volume, ataque ou timbre passa dela.
Som novo entra com `python audio/tests/test_sons.py grava`, que recusa mudar os antigos."""
import ast,copy,json,os,sys
import numpy as np, pytest
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAIZ=os.path.dirname(P)
if RAIZ not in sys.path: sys.path.insert(0,RAIZ)      # rodado direto, para `grava`
from audio import acervo
from audio.base import sinal as B
from audio.base.erros import CURTO
from audio.compor import partitura as C
from audio.editar import pista
from audio.comandos import sons,acervo as lista_acervo
IMPRESSOES=os.path.join(P,'tests','sons.json'); TEMPOS=json.load(open(os.path.join(P,'tests','tempos.json'),encoding='utf-8')); PISO=-75.; FOLGA=.25
LISTAS={'cygana_assalto':'cygana_nao_pisca','irisac_orquestra':'irisac_casa_comigo'}      # a trilha de hd_por_dentro é montada pela própria história (trilha.py), sem lista
FICHAS=[d for d in acervo.fichas() if d['tipo']=='som']; REFS=[f"{d['id']}:{v}" if v else d['id'] for d in FICHAS for v in d.get('variantes',[''])]; MUSICAS=[d['id'] for d in acervo.fichas() if d['tipo']=='musica']

def impressao(x,fatias=6):
    """[[dB em 4 faixas de frequência] por fatia de tempo]"""
    out=[]
    for q in np.array_split(x,fatias,axis=1):
        X=(np.abs(np.fft.rfft(q,axis=1))**2).sum(0); f=np.fft.rfftfreq(q.shape[1],1/B.SR); out.append([round(float(max(PISO,10*np.log10(X[(f>=a)&(f<b)].sum()*2/q.shape[1]**2+1e-12))),2) for a,b in ((0,300),(300,1200),(1200,4800),(4800,24001))])
    return out
def igual(a,b): a,b=np.array(a),np.array(b); return a.shape==b.shape and np.abs(a-b).max()<=FOLGA
def lista(m): return pista.abre_json(os.path.join(P,'acervo','sons','listas',LISTAS[m]+'.json'))
def tempos(m,**k): return pista.Tempos({**copy.deepcopy(TEMPOS[m]),**k})
def pulsos(m): return {t['trecho']:t['pulso_s'] for t in C.plano_da_musica(sons.modulo(m).partitura(),tempos(m))['trechos']}
def pista_de(m): T=tempos(m); return pista.monta(lista(m),T,musica=pulsos(m))
def notas(m):
    """O que cada instrumento toca, resumido: quantas notas, e a soma dos começos e dos fins."""
    part=json.loads(json.dumps(sons.modulo(m).partitura())); ev,_,_=C.motor(part).agenda(part,tempos(m),1); return {i:[len(k),round(sum(n['t0'] for n in k),3),round(sum(n['t1'] for n in k),3)] for i,k in sorted(ev.items())}
def trecho(m):
    """Só o acorde final, com quatro instrumentos, sozinho num vídeo de 1,5 s: a corrente inteira do som, em pouco tempo."""
    p=sons.modulo(m).tema(12.); g='esqueleto' if 'esqueleto' in p else 'trechos'; u=p[g][-1]; u['de'],u['ate']={'plano':1,'em':0},{'fim_video':0}; p[g]=[u]; B_=u['blocos'] if g=='trechos' else p['trechos'][u['id']]; fica=sorted({n[0] for b in B_ for n in b['notas']})[:4]
    for b in B_: b['notas']=[n for n in b['notas'] if n[0] in fica]
    return C.compor(p,pista.Tempos(dict(dur=1.5,planos=[dict(plano=1,ini=0,dur=1.5)],falas=[])),proc=1)
def tudo(inteira=False):
    d={'som/'+r:impressao(pista.som(r)) for r in REFS}
    for m in LISTAS: d['pista/'+m]=impressao(pista_de(m),50)
    for m in MUSICAS: d['notas/'+m]=notas(m); d['trecho/'+m]=impressao(trecho(m)[0])
    if inteira:
        for m in MUSICAS: d['musica/'+m]=impressao(C.compor(sons.modulo(m).partitura(),tempos(m))[0],50)
    return d
@pytest.fixture(scope='module')
def antes(): return json.load(open(IMPRESSOES,encoding='utf-8'))

# sons --------------------------------------------------------------------------------------------------------------------------
def test_fichas(antes):
    assert len(FICHAS)>=53 and {k[4:] for k in antes if k.startswith('som/')}==set(REFS),'som novo: rode python audio/tests/test_sons.py grava'
    for d in FICHAS+[d for d in acervo.fichas() if d['tipo']=='musica']: assert 'sem amostra' in d['direitos'],d['id']
    for d in FICHAS:
        for q in d.get('variantes',{'':d}).values(): assert isinstance(q['semente'],int) and 0<=q['ataque']<q['dura'] and -40<=q['volume_db']<=0,d['id']
# música: a ficha tem de bastar para quem não ouve
FM={d['id']:d for d in acervo.fichas() if d['tipo']=='musica'}
@pytest.mark.parametrize('m',MUSICAS)
def test_ficha_de_musica(m,capsys):
    d=FM[m]; assert acervo.incompleta(d)==[]; T=tempos(m)
    novo=json.loads(json.dumps(sons.medido(m,T))); assert d['medido']==novo,f'a ficha envelheceu; o bloco certo é: {novo}'
    assert [t['id'] for t in d['descricao']['trechos']]==[t['trecho'] for t in C.plano_da_musica(sons.modulo(m).partitura(),T)['trechos']]
    for t in d['descricao']['trechos']:      # o que o texto diz que se ouve está mesmo tocando ali
        for i in ('contrabaixo','vibrafone','trompete','trombone','guitarra','escovinha','estalo','clarinete','violino','cordas','harpa','piano','celesta','pizzicato'):
            if i in t['ouve']: assert any(i in x for x in d['medido']['trechos'][t['id']][3]),(t['id'],i)
    assert d['medido']['tom'] in d['resumo'] and not d['reuso']['volta'] and 'não foi ouvida' in d['descricao']['de']
    assert lista_acervo.main(['ficha',m])==0; s=capsys.readouterr().out; assert all(x in s for x in ('Medido na partitura','não foi ouvida','sugestão',f"«{d['aprovacao']['palavras']}»",*d['medido']['trechos']))
def test_musica_sem_ficha_completa_nao_entra(monkeypatch):
    d=FM[MUSICAS[0]]
    for a,b in (('descricao','genero'),('descricao','energia'),('descricao','serve_para'),('descricao','evita'),('descricao','trechos'),('reuso','como'),('reuso','conferido_s'),('medido','instrumentos'),('medido','bpm')): assert acervo.incompleta({**d,a:{k:v for k,v in d[a].items() if k!=b}})==[f'{a}.{b}']
    assert len(acervo.incompleta({'id':'x','direitos':'código próprio'}))>15 and acervo.incompleta({**d,'descricao':{**d['descricao'],'genero':'valsa'}})==['descricao.genero']
    ruim={k:v for k,v in d.items() if k!='descricao'}; monkeypatch.setattr(acervo,'fichas',lambda:[ruim])
    with pytest.raises(pista.Erro,match='incompleta'): sons.modulo(d['id'])
@pytest.mark.parametrize('ref',REFS)
def test_som(ref,antes):
    d,q=pista.ficha(ref); x,at=pista.gera(ref); y=pista._SONS.setdefault(ref,B.pronto(x))      # guardado: as listas aprovadas usam os mesmos sons
    assert x.shape[0]==2 and np.isfinite(x).all() and .02<np.abs(x).max()<.99
    assert abs(x.shape[1]/B.SR-q['dura'])<.006 and abs(at-q['ataque'])<.0006      # a ficha diz a verdade
    assert igual(impressao(y),antes['som/'+ref]) and sons.intensidade(ref)==q['soa']
    if d.get('fundo'): e=B.cliques(np.concatenate([y,y],1)); assert not [t for t in e if abs(t-y.shape[1]/B.SR)<.01]      # o laço emenda
    else: assert np.abs(y[:,0]).max()<.01 and np.abs(y[:,-1]).max()<.01
def test_a_semente_basta():
    a,b=pista.gera('patinho:triste')[0],pista.gera('patinho:triste')[0]; assert np.array_equal(a,b)
def test_as_pecas_iguais_as_da_trilha_dos_anuncios():
    """O medidor de pico e o limitador vieram de verticalad/scripts/trilha/musicgen.py, que não se importa daqui. Só o teto padrão é outro."""
    def f(a,n):
        t=ast.parse(open(a,encoding='utf-8').read()); g=next(q for q in t.body if isinstance(q,ast.FunctionDef) and q.name==n); g.args.defaults=g.args.defaults[-2:]; g.returns=None
        if isinstance(g.body[0],ast.Expr): g.body=g.body[1:]
        for q in ast.walk(g):
            if isinstance(q,ast.arg): q.annotation=None
        return ast.dump(g)
    for n in ('limiter','true_peak'): assert f(os.path.join(P,'base','sinal.py'),n)==f(os.path.join(RAIZ,'verticalad','scripts','trilha','musicgen.py'),n),n

# a lista -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('m',LISTAS)
def test_pista_aprovada(m,antes): y=pista_de(m); assert abs(y.shape[1]/B.SR-TEMPOS[m]['dur'])<.04 and igual(impressao(y,50),antes['pista/'+m])
def _T(): return pista.Tempos(dict(dur=6.,planos=[dict(plano=1,ini=0.,dur=2.),dict(plano=2,ini=2.,dur=2.),dict(plano=3,ini=4.,dur=2.)],falas=[dict(id='x-f01',ini=2.5,dur=1.)]))
def _onde(*L,musica=None): T=_T(); return [(n,round(t,3)) for _,n,t,_,_ in pista.camadas(pista.acerta(list(L),T,musica),T,6*B.SR)]
def test_o_som_segue_o_plano_a_fala_e_a_musica():
    assert _onde({'som':'patinho','plano':2,'em':.3},{'som':'patinho','em':.3})==[('patinho',2.3),('patinho',.3)]
    assert _onde({'som':'patinho','plano':2,'ancora':{'fim':-.5}},{'som':'patinho','plano':2,'ancora':{'fala':'f01','parte':.5,'mais':.1}})==[('patinho',3.5),('patinho',3.1)]
    r=dict(som=['relogio:tique','relogio:taque'],plano=2,repete=dict(passo=dict(trecho='ronda',vezes=.5),conta='video'))
    a,b=[_onde(r,musica={'ronda':p}) for p in (1.,.8)]; assert np.allclose([t for _,t in a],[2.,2.5,3.,3.5],atol=.0021) and [n for n,_ in a]==['relogio:tique','relogio:taque']*2 and np.allclose([t for _,t in b],[2.,2.4,2.8,3.2,3.6],atol=.0021)
    r['repete']['dobra']=True; assert np.allclose([t for _,t in _onde(r,musica={'ronda':1.})],[2.,2.,2.5,3.,3.5],atol=.0021)      # só a lista aprovada pede isto
    with pytest.raises(pista.Erro,match='pulso'): _onde(r)
def test_volume_da_ficha_corte_silencio_e_musica_que_cede():
    T=_T(); L=pista.acerta([{'som':'sino_de_relogio','plano':1,'em':1.9,'cede_db':6},{'silencio':{'plano':2},'menos':[]}],T); assert L[0]['volume_db']==pista.ficha('sino_de_relogio')[1]['volume_db']
    K=pista.camadas(L,T,6*B.SR); y=pista.soma(K,6*B.SR); assert np.abs(y[:,int(1.95*B.SR):int(1.99*B.SR)]).max()>0 and not y[:,int(2.001*B.SR):4*B.SR].any()
    m=pista.abaixa(np.ones((2,6*B.SR)),L,K,T)[0]; assert m[B.SR]==1 and abs(m[int(1.93*B.SR)]-10**(-6/20))<1e-3 and m[3*B.SR]==0 and m[5*B.SR]==1
@pytest.mark.parametrize('ruim,diz',[({'som':'patino','em':0},'parecidos: patinho'),({'som':'patinho:azul','em':0},'variante'),({'som':'patinho'},'falta'),({'som':'patinho','arquivo':'a.wav','em':0},'diga'),({'som':'patinho','em':0,'volume':1},'não conheço volume'),
    ({'som':'patinho','plano':9,'em':0},'plano'),({'som':'patinho','plano':1,'em':9},'fora do vídeo'),({'som':'patinho','plano':1,'ancora':{'fala':'f09','parte':0}},'f09'),({'som':'fundo_mar','plano':1,'em':0,'fundo':True},'ate'),
    ({'som':'patinho','plano':1,'repete':{'passo':0}},'repete'),({'som':'patinho','em':float('nan')},'números'),({'silencio':{'de':1}},'silencio'),('patinho','objeto')])
def test_lista_torta_e_recusada(ruim,diz):
    with pytest.raises(pista.Erro,match=diz): _onde(ruim)

# música ------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('m',MUSICAS)
def test_partitura(m,antes):
    n=notas(m); q=antes['notas/'+m]; assert n.keys()==q.keys()
    for i in q: assert n[i][0]==q[i][0] and np.allclose(n[i][1:],q[i][1:],atol=.02),i
    p=C.plano_da_musica(sons.modulo(m).partitura(),tempos(m)); assert p['avisos']==[] and all(a['fim']<=b['ini']+1e-6 for a,b in zip(p['trechos'],p['trechos'][1:])) and p['trechos'][-1]['fim']<=TEMPOS[m]['dur']+.04
@pytest.mark.parametrize('m',MUSICAS)
def test_a_musica_se_encaixa_em_outras_falas(m):
    rng=np.random.default_rng(2); part=sons.modulo(m).partitura(); L=[C.plano_da_musica(part,pista.Tempos(C.estica(TEMPOS[m],rng)))['avisos'] for _ in range(15)]; assert sum(map(bool,L))<=4
    curto=copy.deepcopy(TEMPOS[m]); [q.update(ini=0.,dur=.01) for q in curto['planos']]
    with pytest.raises(pista.Erro,match='não cabe'): C.plano_da_musica(part,pista.Tempos(curto))
@pytest.mark.parametrize('m',MUSICAS)
def test_tema_de_qualquer_duracao(m):
    for d in (*FM[m]['reuso']['conferido_s'],47):
        q=C.plano_da_musica(sons.modulo(m).tema(d),pista.Tempos(dict(dur=d,planos=[dict(plano=1,ini=0,dur=d)],falas=[]))); assert q['avisos']==[] and d-1<=q['trechos'][-1]['fim']<=d+1e-6
    with pytest.raises(ValueError): sons.modulo(m).tema(4)
@pytest.mark.parametrize('m',MUSICAS)
def test_trecho_curto(m,antes): x,_,info=trecho(m); assert igual(impressao(x),antes['trecho/'+m]) and abs(info['lufs']+16)<1 and B.true_peak(x)<=10**(-1.5/20)+1e-6
def test_o_ultimo_trecho_toca_mesmo_sem_dizer_como_sai():
    """O padrão de `tr` é «segue», e o grupo que ninguém fechava sumia inteiro, sem aviso."""
    m=lambda *S: C.grupos([{'sai':s} for s in S]); assert m('segue','segue')==[(0,1)] and m('seco','segue','segue')==[(0,0),(1,2)] and m('segue','sala')==[(0,1)] and m()==[]
    p=sons.modulo('hd_por_dentro').tema(12.); p['trechos']=[{**p['trechos'][-1],'de':{'plano':1,'em':0},'sai':'segue'}]
    x=C.compor(p,pista.Tempos(dict(dur=1.5,planos=[dict(plano=1,ini=0,dur=1.5)],falas=[])),proc=1)[0]; assert np.abs(x).max()>.1
@pytest.mark.render
@pytest.mark.parametrize('m',MUSICAS)
def test_musica_inteira(m,antes):
    with C.composta(sons.modulo(m).partitura(),tempos(m)) as (le,n,_,info): x=le(0,n)      # só a música: compor() traria junto cada instrumento inteiro, centenas de MB
    assert igual(impressao(x,50),antes['musica/'+m]) and abs(info['lufs']-FM[m]['medido']['volume_lufs'])<.2

# comandos ----------------------------------------------------------------------------------------------------------------------
def test_comandos(tmp_path,capsys):
    t=tmp_path/'t.json'; t.write_text(json.dumps(dict(dur=4.,planos=[dict(plano=1,ini=0.,dur=4.)],falas=[]))); l=tmp_path/'l.json'; l.write_text('[{"som":"patinho:triste","plano":1,"em":0.5}]')
    assert sons.main(['gerar',str(tmp_path/'s'),'patinho'])==0 and sorted(os.listdir(tmp_path/'s'))==['patinho-baixo.wav','patinho-minimo.wav','patinho-triste.wav']
    assert sons.main(['pista',str(l),str(t),str(tmp_path/'p.wav')])==0; s=capsys.readouterr().out; assert '4,00 s' in s and 'LUFS' in s; antes=(tmp_path/'p.wav').read_bytes()
    assert sons.main(['pista',str(l),str(t),str(tmp_path/'p.wav')])==2 and 'já existe' in capsys.readouterr().err and (tmp_path/'p.wav').read_bytes()==antes
    assert sons.main(['compor','valsa',str(t),str(tmp_path/'v.wav')])==2 and 'cygana_assalto' in capsys.readouterr().err
    assert sons.main(['gerar',str(tmp_path/'s'),'patinho:azul'])==2 and 'variante' in capsys.readouterr().err
def test_musica_longa_pede_a_vez_e_cancelada_nao_deixa_nada(tmp_path,monkeypatch):
    """Nada é composto aqui: a música é silêncio. A vez vale do começo da conta até a medida, e é devolvida também no cancelamento."""
    import contextlib,types; monkeypatch.syspath_prepend(os.path.join(RAIZ,'scheduler')); import scheduler as S; vezes=[]; dentro=[]; para=False
    @contextlib.contextmanager
    def vez(kind,nome,**k):
        vezes.append((kind,k)); dentro.append(1)
        try: yield
        finally: dentro.pop()
    @contextlib.contextmanager
    def composta(part,T,proc):
        assert len(dentro)==(T.dur>180)
        def le(i,j):
            if para: raise KeyboardInterrupt
            return np.zeros((2,j-i))
        yield le,B.SR,{'baixo':le},dict(trechos=[],avisos=[])
    monkeypatch.setattr(S,'machine_turn',vez); monkeypatch.setattr(S,'load_profile',lambda:S.MachineProfile()); monkeypatch.setattr(C,'composta',composta); monkeypatch.setattr(C,'plano_da_musica',lambda *a:{}); T=lambda d:types.SimpleNamespace(dur=d); part=dict(mesa=dict.fromkeys(range(12)))
    sons.compor(part,T(CURTO/B.SR),str(tmp_path/'curta.wav')); assert not vezes
    sons.compor(part,T(600.),str(tmp_path/'longa.wav')); (k,d),=vezes; assert k=='pixelstudio-final' and 292<=d['estimate_s']<=2*433 and 383<=d['need'].ram_mib<500 and d['need'].cpu_slots==1 and not d['need'].gpu and not dentro
    ha=sorted(os.listdir(tmp_path)); para=True
    with pytest.raises(KeyboardInterrupt): sons.compor(part,T(600.),str(tmp_path/'outra.wav'),str(tmp_path/'faixas'))
    assert not dentro and sorted(os.listdir(tmp_path))==ha==['curta-quebras.json','curta.wav','longa-quebras.json','longa.wav']
@pytest.mark.skipif(os.name!='nt',reason='a trava do arquivo aberto é do Windows')
def test_pasta_de_quem_morreu_e_apagada_e_a_de_quem_vive_nao(tmp_path):
    for n in ('viva','morta','nascendo'): (tmp_path/(C.PASTA+n)).mkdir()
    (tmp_path/'outra').mkdir(); (tmp_path/'outra'/'dono').touch(); (tmp_path/(C.PASTA+'morta')/'dono').touch()
    with open(tmp_path/(C.PASTA+'viva')/'dono','x'): C._limpa_mortas(str(tmp_path)); assert sorted(os.listdir(tmp_path))==['outra',C.PASTA+'nascendo',C.PASTA+'viva']
if __name__=='__main__' and sys.argv[1:]==['grava']:
    a=json.load(open(IMPRESSOES,encoding='utf-8')) if os.path.exists(IMPRESSOES) else {}; b=tudo(True); mudou=[k for k,v in a.items() if k not in b or (b[k]!=v if k.startswith('notas/') else not igual(b[k],v))]
    if mudou: raise SystemExit(f'mudou ou sumiu, e não gravo por cima: {mudou}')
    with open(IMPRESSOES,'w',encoding='utf-8',newline='\n') as f: f.write('{\n'+',\n'.join(f'{json.dumps(k)}: {json.dumps(a.get(k,v))}' for k,v in sorted(b.items()))+'\n}\n')
    print(len(a),'->',len(b))
