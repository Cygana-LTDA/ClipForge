"""Letra, legenda, balão, close, tela dividida e cartelas na tela horizontal: dentro da margem, sem cobrir rosto e do tamanho de ler no celular.
O vertical, pixel a pixel, é de test_vertical.py. Os planos não têm sala: o que se mede é o arranjo, e não o lugar. Só o exemplo de novo.py desenha uma."""
import json,os,subprocess,sys
import numpy as np
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0]=[P,os.path.join(P,'comandos')]      # os dois sempre, nesta ordem: com comandos/ na frente, `import acervo` acha o comando, e não o pacote
import estudio,atuacao_,novo,formato,efeitos,caixas
LONGA='Quando a chuva aperta e a rede cai, ninguém lembra do backup, mas todo mundo lembra de ligar pra gente na mesma hora.'

def onde(antes,depois): l,c=np.where((antes!=depois).any(-1)); return [int(c.min()),int(l.min()),int(c.max())+1,int(l.max())+1] if len(l) else None
def recusa(f):
    try: f()
    except ValueError as e: return str(e)
def mede(pasta):
    """Roda no processo horizontal."""
    from estudio import Video,Plano,Close,Texto,Balao,Sobre,cartao_final
    from acervo.efeitos.cartelas import celular,papel,recado,tela_cheia
    formato.confere=lambda *a:None      # este arquivo mora numa pasta sem projeto.json; a regra é de test_formato.py
    v=Video('pixel',falas=[dict(id='longa',quem='pixel',texto=LONGA,dur_s=6.),dict(id='curta',quem='pixel',texto='Achei!',dur_s=1.)],nome='t',pasta=pasta); R={}
    dois=lambda:[Close('pixel'),Close('atomx')]
    L=dict(curta=Plano(falas=['curta'],close=Close('pixel')),longa=Plano(falas=['longa'],close=dois()),baixo=Plano(falas=['longa'],close=Close('pixel',y=262)),
           partida=Plano(falas=['longa'],quadros=[Plano(close=Close('pixel')),Plano(close=Close('atomx'))]))
    B=dict(curto=Plano(dur=1.,close=dois(),baloes=Balao('Oi!','pixel')),longo=Plano(dur=1.,close=Close('pixel'),baloes=Balao('Eu avisei que a rede ia cair, mas vocês preferiram terminar o café','pixel')),
           pares=Plano(dur=1.,close=dois(),baloes=[Balao('Será?','pixel',tipo='pensa'),Balao('AGORA!','atomx',tipo='grito')]),
           tres=Plano(dur=1.,close=[*dois(),Close('shiva')],baloes=Balao('Oi!','atomx')),
           no_quadro=Plano(dur=1.,quadros=[Plano(close=Close('pixel'),baloes=Balao('Oi!','pixel')),Plano(close=Close('atomx'))]))
    T={'titulo':Texto('OI'),'titulo longo':Texto('O DIA EM QUE A IMPRESSORA RESOLVEU PEDIR DEMISSÃO'),'pequeno':Texto('às oito da manhã',tam='p'),'placa':Texto('TRÊS DIAS DEPOIS',fundo='#BE1622'),'no canto':Texto('uma etiqueta comprida perto da margem',tam='p',x=90,y=200,fundo='#BE1622')}
    for p in [*L.values(),*B.values()]: v.plano(p)
    v.monta(); caras=lambda p,t:[[float(q) for q in f] for _,f,_ in caixas.na_tela(atuacao_.onde_estao(p,t),p.divisao)]
    for n,p in L.items():
        a=v.cena(p,.6); R['legenda '+n]=dict(onde=onde(a,v.legenda(a,p,.6)),rostos=caras(p,.6),fica=len({v.linha_legenda(p,t) for t in np.linspace(0,p.dur,9)}))
    for n,p in B.items():
        q=p.quadros[0] if p.quadros else p; v.cena(q,.6); info=v.info; R['balão '+n]=dict(caixas=[[float(k) for k in v.letreiros._caixa_balao(q,b,.6,caixas._cara(q,b.alvo,.6,info))] for b in q.baloes],rostos=caras(q,.6),area=list(caixas._pedaco(q,.6,10)))
    for n,x in T.items():
        p=Plano(dur=2.,textos=x,legenda=False).monta({}); R['texto '+n]=onde(v.cena(Plano(dur=2.,legenda=False).monta({}),1.9),v.cena(p,1.9))
    for n,c in dict(celular=celular([(0,'ele','Chegou?'),(.2,'eu','Agora mesmo.'),(.4,'ele','A impressora continua sem achar a rede.')]),papel=papel('CHECKLIST','|'.join(['+ conferir o backup','- trocar a senha']*5),carimbo='APROVADO'),recado=lambda t:recado('VOLTO JÁ'),tela=tela_cheia('erro')).items():
        m=c(2.)[1]; p=Plano(dur=3.,sobre=Sobre(c),legenda=False).monta({}); R['cartela '+n]=[*m.shape,*v.letreiros._meio(p.sobre[0],p,1.)]
    for m,k in (('pixel',{}),('lotus',{}),('padaria',dict(nome='PADARIA AURORA DO BAIRRO NOVO'))): p=cartao_final(m,linha='Uma linha bem comprida que ainda cabe embaixo do nome, em duas',dur=3.,**k).monta({}); a=v.cena(p,2.9); R['cartão '+m]=onde(np.zeros_like(a)+a[0,0],a)
    F=estudio.Fala(dict(id='x',quem='pixel',texto='Pneumoultramicroscopicossilicovulcanoconióticos',dur_s=1.))
    R['recusas']=[recusa(lambda:Plano(dur=1.,textos=Texto('UM TEXTO QUE NUNCA ACABA '*12)).monta({})),recusa(lambda:Plano(dur=1.,baloes=Balao(LONGA+' '+LONGA,(200,100))).monta({})),recusa(lambda:Plano(falas=['x']).monta({'x':F})),
                  recusa(lambda:papel('LISTA','|'.join(['- mais uma coisa para fazer hoje']*30))),recusa(lambda:celular([(0,'ele',LONGA*3)]))]
    R['mais longos']=[recusa(lambda:Plano(dur=1.,baloes=Balao(LONGA[:87],(200,100))).monta({}))]
    R['alturas']=[atuacao_._onde_close(p,p.close[0],0.)[1] for p in (Plano(dur=1.,close=q).monta({}) for q in (Close('pixel'),dois(),Close('pixel',escala=2.)))]
    R['letra']=[efeitos.LEG.alto*formato.ZOOM/1080]
    return R

def horizontal(*a):
    r=subprocess.run([sys.executable,'-X','utf8',*map(str,a)],capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL,env={**os.environ,formato.VARIAVEL:'horizontal','PIXELSTUDIO':P},timeout=120); assert r.returncode==0,r.stderr[-2500:]; return r.stdout
def dentro(q,a,folga=0): return q[0]>=a[0]-folga and q[1]>=a[1]-folga and q[2]<=a[2]+folga and q[3]<=a[3]+folga

def test_arranjo_da_tela_deitada(tmp_path):
    R=json.loads(horizontal(os.path.abspath(__file__),tmp_path).splitlines()[-1]); TEXTO,LEGENDA=(24,14,456,256),(84,182,396,232)
    for n,q in R.items():
        if n.startswith('legenda'):
            assert q['rostos'] and q['fica']==1 and not any(caixas.toca(q['onde'],f) for f in q['rostos']),(n,q)
            assert dentro(q['onde'],TEXTO if n.endswith('baixo') else LEGENDA),(n,q)      # só sai da área do formato quando há um rosto ali
        elif n.startswith('balão'):
            for i,b in enumerate(q['caixas']): assert dentro(b,q['area']) and not any(caixas.toca(b,o) for o in q['rostos']+q['caixas'][:i]),(n,q)
        elif n.startswith(('texto','cartão')): assert dentro(q,TEXTO,3),(n,q)      # 3 = o contorno e a sombra da letra
        elif n.startswith('cartela'): h,w,x,y=q; assert h<=244 and w>=150 and w>h and (x,y)==(240,135),(n,q)
    assert R['texto titulo longo'][2]-R['texto titulo longo'][0]>300 and R['cartela papel'][1]>400      # usam a largura
    b,=R['balão tres']['caixas']; assert not any(caixas.toca((b[0]-5,b[1]-5,b[2]+5,b[3]+5),o) for o in R['balão tres']['rostos'])      # com a tela cheia de gente, cobre cabelo e roupa, mas nem encosta num rosto
    assert R['alturas']==[184,184,232.5]      # rosto maior desce o pescoço, para o alto da cabeça ficar na mesma linha
    r=R['legenda partida']['rostos']; assert len(r)==2 and r[0][2]<240<r[1][0]
    a,b,c,d,e=R['recusas']; assert 'encurte' in a and 'dois balões' in b and 'Pneumo' in c and 'duas folhas' in d and 'divida' in e and R['mais longos']==[None]

def test_a_letra_tem_no_celular_deitado_o_tamanho_que_tem_no_celular_em_pe():
    """A tela deitada tem 7 cm de altura e a em pé, 15: a maiúscula da legenda mede uns 3,3 mm nas duas."""
    assert efeitos.LEG.alto==7 and efeitos.LETRA==dict(p='p',g='g')      # este processo é o vertical
    alto=json.loads(horizontal('-c',f"import sys; sys.path.insert(0,{P!r}); import estudio,efeitos,formato; print(efeitos.LEG.alto/formato.H)")); assert .9<alto*7/(7/320*15)<1.25

def test_o_exemplo_de_novo_desenha_na_horizontal(tmp_path):
    d=tmp_path/'h'; assert novo.main([str(d),'--nome','a','--canal','padaria-aurora','--formato','horizontal'])==0
    assert 'planos 1 a 4' in horizontal(d/'video.py','quadros','procs=1') and (d/'a-quadros.png').stat().st_size>10000

if __name__=='__main__': print(json.dumps(mede(sys.argv[1])))
