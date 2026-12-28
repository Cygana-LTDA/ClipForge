"""Luz que vem de baixo ou do meio da cena, como a de uma lanterna no chão. from acervo.efeitos import luz_de_baixo

No close, são duas coisas juntas: luz_de='baixo', do próprio Close, redesenha os planos do rosto e do pescoço com a luz embaixo, e o efeito luz_de_baixo_close tinge e escurece para cima.
    v.plano(lugar,close=Close('florista',luz_de='baixo',fundo=1),efeitos=[Efeito('luz_de_baixo_close')])
Sem o primeiro, o close tem a luz sempre no alto à esquerda, e tingir a imagem não muda de que lado o rosto está aceso. Fora do vídeo: banho(rosto.busto(quem,luz_de='baixo')).
Serve a todo o elenco. extras='luz_de_baixo' é o nome antigo de luz_de='baixo' e continua valendo."""
import numpy as np
from efeitos import C,EFEITOS
from acervo.efeitos.luz_na_pessoa import _mascara
FICHAS=[
 {'id':'luz_de_baixo_corpo','nome':'luz de baixo no corpo','resumo':'corpo aceso por baixo: joelho claro, cabelo no escuro','canal':'livre'},
 {'id':'luz_de_baixo_close','nome':'luz de baixo no close','resumo':"close aceso por baixo; junte extras='luz_de_baixo' no Close",'canal':'livre','exemplo':{'sem_imagem':True}},
 {'id':'luz_entre_dois','nome':'luz entre dois rostos','resumo':'dois closes de perfil com a luz no meio: claro por dentro, escuro por fora','canal':'livre','exemplo':{'sem_imagem':True}},
 {'id':'halo_de_luz','nome':'halo de luz','resumo':'clarão em degraus em volta de um ponto de luz, com leque opcional para baixo','canal':'livre','exemplo':{'kw':{'p':[0.45,1.5,3.4],'forca':1.5}}},
 {'id':'costas_da_luz','nome':'luz vista por trás','resumo':'clarão que nasce atrás de uma lâmpada vista por trás','canal':'livre','exemplo':{'kw':{'p':[0.3,1.2,3.4]}}},
 {'id':'luz_da_porta','nome':'luz da porta','resumo':'a luz de uma porta que se abre lava a tela a partir da esquerda','canal':'livre','exemplo':{'kw':{'v':0.8}}},
 {'id':'sorriso_pequeno','nome':'sorriso pequeno','resumo':'sorriso de poucos pixels para rosto distante, no corpo inteiro de frente','canal':'livre','exemplo':{'kw':{'boca':[0.0,1.59]}}},
 {'id':'breu','resumo':'a tela inteira escurece em degraus até o preto','canal':'livre','exemplo':{'kw':{'v':0.5}}},
]
EXEMPLOS={      # estes dois só valem no rosto de perto: a folha os mostra num close. Dois valores = o da vertical e o da horizontal
 'luz_de_baixo_close':{'close':[{'quem':'zelador','luz_de':'baixo'}]},
 'luz_entre_dois':{'close':[{'quem':'florista','vista':'lado','espelho':True,'x':[34,120],'y':[190,184],'escala':[1.0,1.5]},{'quem':'zelador','vista':'lado','x':[146,360],'y':[190,184],'escala':[1.0,1.5]}]},
}
COR=np.array([1.06,.89,.66],np.float32); FRIO=np.array([.30,.24,.34],np.float32)
def banho(d,y0=None,y1=None,forca=1.):
    """Tinge o close já desenhado: âmbar embaixo, roxo escuro em cima, em cinco degraus. Devolve outro dict."""
    I=d['img'].copy(); m=d['m']; h=m.shape[0]; ay=d['ancora'][1]; y0=ay-105 if y0 is None else y0; y1=ay+40 if y1 is None else y1
    u=np.clip((np.arange(h)-y0)/(y1-y0),0,1)[:,None]; u=np.round(np.broadcast_to(u,m.shape)*14)/14; u=u[...,None]
    I=I*(FRIO+(COR-FRIO)*(.22+.78*u**.8)*forca); return dict(d,img=np.clip(I,0,1).astype(np.float32))

# no vídeo ---------------------------------------------------------------------------------------------------------------------
def e_luz_de_baixo_corpo(img,t,d,pt,info,quem=None,claro=(1.12,1.02,.92),escuro=(.60,.53,.62)):
    """No corpo inteiro: do joelho aceso ao cabelo no escuro, em degraus pequenos."""
    m=_mascara(quem,info)
    if not m.any(): return img
    q=next(q for q in info['atores'] if quem in(None,q['nome'],q.get('quem')))      # pela pessoa inteira, e não pelo que aparece: a câmera corta os pés e a luz não pode mudar
    b=info['cam'].ve(q['p'])[1]; l=np.where(q['m'])[0]; b=b-q['ancora'][1]+l.max(); a=b-(l.max()-l.min()); u=np.clip((np.arange(len(img))-a)/max(b-a,1)*1.25,0,1); u=np.round(u*9)/9; f=np.array(escuro)+(np.array(claro)-np.array(escuro))*u[:,None]; f=np.broadcast_to(f[:,None],img.shape); img[m]=np.clip(img[m]*f[m],0,1); return img
def e_luz_de_baixo_close(img,t,d,pt,info,quem=None,claro=(1.08,.90,.67),escuro=(.34,.27,.37),forca=1.):
    """O mesmo de `banho`, dentro do vídeo: tinge o close, do queixo aceso ao cabelo escuro. Junte luz_de='baixo' no Close."""
    for q in info['atores']:
        if not q.get('close') or quem not in(None,q['nome']): continue
        x0,y0,m=q['tela']; x0,y0=int(x0),int(y0); h,w=m.shape; l0,l1,c0,c1=max(y0,0),min(y0+h,img.shape[0]),max(x0,0),min(x0+w,img.shape[1]); k=np.zeros(img.shape[:2],bool); k[l0:l1,c0:c1]=m[l0-y0:l1-y0,c0-x0:c1-x0]
        a=np.where(m.any(1))[0][0]+y0; u=np.clip((np.arange(len(img))-a)/190.,0,1); u=np.round(u*14)/14; f=(np.array(escuro)+(np.array(claro)-np.array(escuro))*(.22+.78*u[:,None]**.8))*forca; f=np.broadcast_to(f[:,None],img.shape); img[k]=np.clip(img[k]*f[k],0,1)
    return img
def e_halo_de_luz(img,t,d,pt,info,p=None,r=34,forca=.5,cor='#FFE9B4',chao=0.):
    """O clarão em volta de um ponto de luz, em degraus. p = o ponto, (x, y, z) no mundo ou (x, y) na tela; sem ele, vale o em= do Efeito. chao > 0 abre também um leque para baixo da tela: a luz vem para o nosso lado."""
    x,y,_=info['cam'].ve(p) if p is not None and len(p)==3 else (*(p if p is not None else pt if pt else (img.shape[1]/2,img.shape[0]/2)),0)[:3]; yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]; q=np.hypot(xx-x,yy-y)/r; v=np.zeros(q.shape)
    for a,b in((1.,.16),(.72,.18),(.48,.22)): v+=np.where(q<a,b,0)
    if chao:
        g=np.abs(xx-x)/np.maximum(yy-y,1)
        for a,b in((1.5,.10),(.95,.10)): v+=np.where((yy>y+4)&(g<a),b*chao,0)
    v=(v*forca)[...,None]; return np.clip(img+(C(cor)-img)*v,0,1)
def e_luz_entre_dois(img,t,d,pt,info):
    """Dois closes de perfil com a luz no meio: cada rosto é amarelo do lado do outro e escuro do lado de fora."""
    xx=np.arange(img.shape[1])
    for q in info['atores']:
        if not q.get('close'): continue
        x0,y0,m=q['tela']; x0,y0=int(x0),int(y0); h,w=m.shape; l0,l1,c0,c1=max(y0,0),min(y0+h,img.shape[0]),max(x0,0),min(x0+w,img.shape[1]); k=np.zeros(img.shape[:2],bool); k[l0:l1,c0:c1]=m[l0-y0:l1-y0,c0-x0:c1-x0]
        cs=np.where(k.any(0))[0]; meio=(cs[0]+cs[-1])/2; s=1 if meio<img.shape[1]/2 else -1; borda=cs[-1] if s>0 else cs[0]; u=np.clip(1-(borda-xx)*s/110.,0,1); u=np.round(u*16)/16; f=np.array([.30,.24,.34])+(np.array([1.10,.92,.66])-np.array([.30,.24,.34]))*u[:,None]; f=np.broadcast_to(f[None],img.shape); img[k]=np.clip(img[k]*f[k],0,1)
    return img
def e_luz_da_porta(img,t,d,pt,info,v=0.):
    """A luz de uma porta que se abre entra pela esquerda e lava tudo, em degraus. v = 0 a 1, e pode mudar no tempo."""
    if v<=0: return img
    xx=np.arange(img.shape[1]); g=np.clip(1.15-xx/(img.shape[1]*(.375+.875*v)),0,1); g=np.round(g*6)/6*.62*v; return np.clip(img+(np.array([1.,.985,.94])-img)*g[None,:,None],0,1)
def e_sorriso_pequeno(img,t,d,pt,info,quem=None,larg=5,dc=0,dl=0,boca=(-.012,1.532)):
    """Boca pequena desenhada em pixel inteiro. O sorriso do estúdio, reduzido no meio do plano, vira pontos soltos. Use de frente, com expressao='neutro', que nesse tamanho não desenha boca.
    boca = onde ela fica, em metros a partir dos pés (a altura de fábrica é a da moradora_malha); dc e dl acertam em pixels."""
    for q in info['atores']:
        if quem not in(None,q['nome'],q.get('quem')) or q.get('close'): continue
        x,y,z=info['cam'].ve((q['p'][0],0. if len(q['p'])<3 else q['p'][1],q['p'][-1])); e=info['cam'].f/z; c=int(round(x+boca[0]*e))+dc; l=int(round(y-boca[1]*e))+dl; k=larg//2
        if not(1<=l<img.shape[0]-1 and k+1<=c<img.shape[1]-k-1): continue      # a boca pode estar fora do quadro no meio do movimento
        cor=np.array([.52,.22,.20]); escuro=np.array([.36,.15,.14])
        img[l,c-k+1:c+k]=cor; img[l-1,c-k]=escuro; img[l-1,c+k]=escuro; img[l+1,c-k+2:c+k-1]=img[l+1,c-k+2:c+k-1]*.86
    return img
def e_costas_da_luz(img,t,d,pt,info,p,forca=1.):
    """Uma luz vista por trás: o clarão nasce atrás do ponto p, (x, y, z) no mundo, só no que está além dele, em três degraus. A lâmpada mesma fica recortada contra ele."""
    x,y,_=info['cam'].ve(p); prof=info['prof']; yy,xx=np.mgrid[0:img.shape[0],0:img.shape[1]]; q=np.hypot(xx-x,(yy-y)*1.1); z=info['cam'].ve(p)[2]; atras=np.where(np.isfinite(prof),prof,99.)>z+.02; v=np.zeros(q.shape)
    for r,b in((46,.13),(30,.16),(18,.22)): v+=np.where(q<r,b,0)
    v=(v*forca*atras)[...,None]; return np.clip(img*(1+.5*v)+np.array([.62,.40,.17])*v,0,1)
def e_breu(img,t,d,pt,info,v=0.):
    """Escurece a tela inteira, em degraus, até o preto. v = 0 a 1, e pode mudar no tempo."""
    return img*(1-round(float(np.clip(v,0,1))*6)/6)
EFEITOS.update(luz_de_baixo_corpo=e_luz_de_baixo_corpo,luz_de_baixo_close=e_luz_de_baixo_close,luz_entre_dois=e_luz_entre_dois,halo_de_luz=e_halo_de_luz,costas_da_luz=e_costas_da_luz,luz_da_porta=e_luz_da_porta,sorriso_pequeno=e_sorriso_pequeno,breu=e_breu)
