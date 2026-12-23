"""Poses a mais para o corpo inteiro; importar já as registra em gente.ACOES: from acervo.acoes import extras; Ator('mae', acao='conta_dedos').
de_quatro (só de lado; alcanca=0..1 leva a mão à frente), varrer, conta_dedos (bate=segundos), mao_apoiada (altura=metros), puxa_manga e culpa_sentado
(sentados; baixa=0..1)."""
import gente, gente_poses as gp
FICHAS=[
 {'id': 'de_quatro', 'resumo': 'de quatro, parado, uma mão pode ir à frente', 'canal': 'livre', 'vistas': ['lado']},
 {'id': 'varrer', 'resumo': 'limpa a mesa com o braço', 'canal': 'livre'},
 {'id': 'mao_apoiada', 'nome': 'mão apoiada', 'resumo': 'mão pousada num tampo', 'canal': 'livre'},
 {'id': 'conta_dedos', 'resumo': 'conta três itens', 'canal': 'livre'},
 {'id': 'puxa_manga', 'resumo': 'sentado, puxa a manga de quem está ao lado', 'canal': 'livre'},
 {'id': 'culpa_sentado', 'resumo': 'sentado, mãos no colo, cabeça que baixa', 'canal': 'livre'},
]
def _nova(nome,dur,repete,f,nota=''): gp.acao(nome,dur,repete,nota=nota)(f)
def de_quatro(t,c,x):
    """Parado de quatro no chão, espiando; x['alcanca'] 0..1 leva a mão direita à frente, rente ao chão."""
    a=float(x.get('alcanca',0.)); k=c.get('alt',1.); P=gp.engatinhar(.30,c,{**x,'objeto':None}); b=gp.onda(t,1.6); P.update(q=(0,.5*b,-1.5+3*a),inc=78+4*a,cab=(0,1),rol=1.2*b)
    M=P['Md']; P['Md']=(M[0],M[1]+1.5*a,M[2]+15*k*a); P['hd']='segura' if a>.1 else 'plana'; return P
_nova('de_quatro',1.6,True,de_quatro,'de quatro, parado, uma mão pode ir à frente; só de lado')
def varrer(t,c,x):
    """Limpa a mesa com o antebraço, de um lado ao outro."""
    P=gp.em_pe(0,c,x); h=63*.95+4
    P.update(gp.chaves(t,[(0,{'wd':1.,'Md':(26,h+9,18),'inc':6,'tor':14,'cab':(1,0),'cur':0}),(.12,{'Md':(30,h+4,20),'inc':12,'tor':20}),(.45,{'Md':(-26,h+2,26),'inc':17,'tor':-20,'cab':(-1,-1)},gp.sua),(.7,{'Md':(-28,h+7,22),'inc':12}),(1.0,{'Md':(-6,h+16,18),'inc':4,'tor':0,'cab':(0,0)})])); P.update(cd=(.9,-.5,-.6),hd='plana',fd=1,cabv=1 if t<.6 else 0); return P
_nova('varrer',1.0,False,varrer,'limpa a mesa com o braço')
def mao_apoiada(t,c,x):
    """Mão aberta pousada em cima de alguma coisa, a outra solta. x['altura'] em metros (1,13 = tampo alto)."""
    P=gp.em_pe(0,c,x); h=63*x.get('altura',1.13)+3; P=gp._vivo(t,P,.8); P.update(wd=1.,Md=(x.get('lado_mao',-6),h,24),cd=(.9,-.4,-.4),hd='plana',fd=1,inc=5+1.2*gp.onda(t,2.2)); return P
_nova('mao_apoiada',3.2,True,mao_apoiada,'mão pousada num tampo; altura= em metros')
def conta_dedos(t,c,x):
    """Conta três itens: a cada batida (0, T, 2T) um dedo encontra a palma."""
    T=float(x.get('bate',.7)); i=int(t/T); u=(t/T)%1; q=gp.sua(min(1,u/.3)); P=gp.em_pe(0,c,x); d=2.6*(1-q) if u<.5 else 2.6*gp.sua((u-.5)/.5)
    P.update(me=(-6,-13,17),ce=(-.9,-1,-.2),he='aberta',md=(6+d*1.6,-11+d*1.5,18),cd=(.9,-1,-.2),hd='aponta',fe=1,fd=2,inc=4+2*(1-d/2.6),cab=(0,-1 if d<.8 else 0),cabi=(-3,3,0)[i%3]); return P
_nova('conta_dedos',2.1,True,conta_dedos,'conta três itens; bate= segundos entre um e outro')
def puxa_manga(t,c,x):
    """Criança sentada: braço esticado para o lado (direita da tela, de frente), puxando a manga de alguém; dois puxões."""
    P=gp.sentado(t,c,{**x,'objeto':None}); s=.5+.5*gp.onda(t,.55); P.update(wd=0.,md=(24-3*s,-1-2*s,7),cd=(.5,-1,-.2),hd='segura',fd=1,rol=2-1.5*s); return P
_nova('puxa_manga',2.2,True,puxa_manga,'sentado, puxa a manga de quem está ao lado')
def culpa_sentado(t,c,x):
    """Sentado, mãos apertadas no colo, cabeça que baixa (x['baixa'] 0..1)."""
    P=gp.sentado(t,c,{**x,'objeto':None}); b=float(x.get('baixa',1.)); P.update(cabv=int(round(2*b)),inc=2+7*b,cur=5*b,omb=(1.5*b,1.5*b)); return P
_nova('culpa_sentado',3.2,True,culpa_sentado,'sentado, mãos no colo, cabeça que baixa; baixa=0..1')
