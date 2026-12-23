"""Placas e bilhetes com texto livre: placa_zebrada (faixa amarela e preta, de parede), placa_tabuas (madeira pintada, fincada ou pendurada),
bilhete_preso (papel com fita numa parede) e bilhete (o mesmo papel, desenhado na tela: Sobre ou Solto)."""
import numpy as np
import fonte,motor
from gente_volume import F,hexs
from moveis import letreiro
from acervo.objetos.volume import _poe
FICHAS=[
 {'id':'placa_zebrada','resumo':'placa de aviso de parede, com borda amarela e preta; três linhas de texto livre','canal':'livre'},
 {'id':'placa_tabuas','nome':'placa de tábuas','resumo':'tábuas pintadas à mão, fincadas ou penduradas; duas linhas de texto livre','canal':'livre'},
 {'id':'bilhete_preso','resumo':'papel de recado preso com fita numa parede; texto livre','canal':'livre'},
 {'id':'desenho_bilhete','nome':'bilhete','resumo':'papel de recado com fita, para ler na tela; texto livre','canal':'livre','codigo':'bilhete'},
]
EXEMPLOS={
 'placa_zebrada':{'args':[0,1.0,3]},
 'placa_tabuas':{'args':[0,3]},
 'bilhete_preso':{'args':[0,1.0,3]},
 'desenho_bilhete':{'chama':['g']},
}
TINTAS={'sx_papel':('#7E7146','#A89A62','#CDBE80','#E8DA98','#F6E9A8','#FFF8D0'),'sx_madeira':('#3E2817','#5E3F24','#81592F','#A67A42','#C69C5E','#E2C189'),'sx_tinta':('#14151E','#1C1E2A','#262938','#343849','#4B5065','#6A7088'),'sx_amarelo':('#6E4A0C','#A8740F','#DCA41C','#F4C534','#FBDF70','#FFF6BC'),'sx_creme':('#8A7D68','#B0A288','#CFC3A6','#E8DEC2','#F6EFDA','#FFFBEE'),'sx_mar':('#0F3A44','#175663','#217783','#359CA2','#67C2BE','#AEE6DA')}
def _tintas():
    """Cada @ambiente começa com a paleta da base: as cores destas peças entram na hora em que a peça é posta."""
    for n,c in TINTAS.items():
        if n not in motor.NOMES: motor.rampa(n,*c)
def placa_zebrada(S,x,y,z,giro=0,w=.90,h=.92,sombra=True,linhas=('SEXTA','NÃO SE','MEXE')):
    """Na parede (z = face da parede), até três linhas curtas."""
    _tintas()
    def t(q):
        f=q.face=='frente'; q.pinta(~f,'sx_tinta'); q.pinta(f,'sx_creme'); b=f&q.moldura(0,0,q.w,q.h,.075); q.pinta(b,'sx_amarelo'); q.pinta(b&(np.mod(q.u+q.v,.13)<.065),'sx_tinta',nivel=-1)
        for i,l in enumerate(linhas): letreiro(q,f,l,('sx_tinta',0),alt=.145,y=h/2-.012+((len(linhas)-1)/2-i)*.24)
    with S.em(x,z,y,giro): S.caixa(0,0,-.02,w,h,.04,'sx_creme',tex=t,sombra=sombra)
def placa_tabuas(S,x,z,y=.0,giro=0,estaca=True,w=1.16,h=.68,linhas=('LEVE 1,','GANHE 99')):
    """Tábuas pintadas à mão, uma ou duas linhas. estaca=True: fincada na areia; False: só a tábua, com y = base dela, para pendurar."""
    _tintas()
    def t(q):
        f=q.face=='frente'; q.pinta(f,'sx_mar',tom=-.28); q.pinta(f&(np.mod(q.v,h/3)<q.fv*1.1),nivel=-1); q.pinta(f&q.moldura(0,0,q.w,q.h,.035),'sx_madeira'); 
        for i,(l,c) in enumerate(zip(linhas,(('sx_creme',5),('sx_amarelo',4)))): letreiro(q,f,l,c,alt=.165,y=h/2-.01+((len(linhas)-1)/2-i)*.27)
    b=y+(.55 if estaca else 0)
    with S.em(x,z,0,giro):
        if estaca: S.caixa(-w*.32,0,.03,.07,b+h*.9,.05,'sx_madeira',-.14); S.caixa(w*.32,0,.03,.07,b+h*.9,.05,'sx_madeira',-.14)
        S.caixa(0,b,-.02,w,h,.05,'sx_madeira',.04,tex=t)
def _papel(linhas,w,h,tam='p',negrito=False,fita=True,cor='#F6E9A8'):
    """Papel de recado com fita: (img, m)."""
    c=hexs(cor)[0]; I=np.zeros((h+5,w,3),F); M=np.zeros((h+5,w),bool); I[5:]=c; M[5:]=True; I[-1]=c*.72; I[5:,-1]=c*.80; I[6:9]=np.minimum(c*1.05,1); M[-1,:1]=False; M[5,-1]=False
    k=7; j,i=np.mgrid[0:h+5,0:w]; dob=(i+j)>=(w+h+5-1-k); M&=~dob; d2=((i+j)>=(w+h+5-1-2*k))&(i<w-1)&(j<h+4)&~dob&(i>=w-1-k)&(j>=h+4-k); I[d2]=c*.84; ax=24 if tam=='g' else 12; pas=ax-(3 if tam=='g' else 1); y=5+(h-pas*len(linhas))//2-(0 if tam=='g' else 1)
    for n,l in enumerate(linhas): g=fonte.escreve(l,tam,negrito); x=(w-g.shape[1])//2; _poe(I,M,np.broadcast_to(hexs('#23283A')[0],(*g.shape,3)),g,x,y+n*pas)
    if fita: a=w//2-9; I[1:9,a:a+18]=hexs('#BFD6D2')[0]; M[1:9,a:a+18]=True; I[1:2,a:a+18]=hexs('#E6F2EC')[0]; I[8:9,a:a+18]=hexs('#94B0B0')[0]
    return I,M
def bilhete(tam='g',fita=True,linhas=('AJUSTE','RÁPIDO')):
    """Recado num papel: (img, m) para Sobre ou Solto. 'g' = para ler (100 x 63); 'p' = pequeno (50 x 35)."""
    return _papel(linhas,100,58,'g',False,fita) if tam=='g' else _papel(linhas,50,30,'p',False,fita)
def bilhete_preso(S,x,y,z,giro=0,w=.94,linhas=('AJUSTE','RÁPIDO')):
    """O bilhete preso com fita (z = face da parede). Dê nome para ele sair quando as mãos o pegam."""
    _tintas()
    h=w*.60
    def t(q):
        f=q.face=='frente'; q.pinta(f,'sx_papel'); q.pinta(f&(q.v<q.fv*1.1),nivel=-1); q.pinta(f&(q.v>h-.055)&(np.abs(q.u-w/2)<.14),'sx_mar',nivel=2); q.pinta(f&(q.u+q.v*-1.>w-.07),nivel=-2)
        for i,l in enumerate(linhas): letreiro(q,f,l,('sx_tinta',0),alt=w*.162,y=h*.44+((len(linhas)-1)/2-i)*w*.24)
    with S.em(x,z,y,giro): S.caixa(0,0,-.012,w,h,.014,'sx_papel',.1,tex=t,sombra=False)
