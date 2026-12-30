"""Medo em vermelho. Importar já registra: from acervo.efeitos import luz_vermelha.
    Efeito('escuro_vermelho', toque=0..1, v=0..1)      a sala no azul da noite e um ponto (p=, em metros) que acende em vermelho o que está perto; nasceu para o telefone de 'saida'
    Efeito('vermelho_e_preto', v=0..1)                 a cena inteira em sete degraus de vermelho e preto; as pessoas ficam um degrau mais claras"""
import numpy as np
from motor import H,W
from efeitos import EFEITOS
from acervo.efeitos.luz_na_pessoa import _mascara
FICHAS=[
 {'id': 'escuro_vermelho', 'resumo': 'sala apagada, com um ponto de luz vermelha que toca', 'canal': 'livre', 'exemplo': {'lugar': 'saida', 'kw': {'raio': 7.0}}},
 {'id': 'vermelho_e_preto', 'resumo': 'cena inteira em vermelho e preto, para pesadelo', 'canal': 'livre'},
]

def e_escuro_vermelho(img,t,d,pt,info,toque=1.,v=1.,p=(.50,.76,3.62),raio=5.6,forca=1.,quem=None,gente=1.45):
    """A sala apagada: tudo cai para azul-noite, e o telefone acende em vermelho o que está perto dele, em degraus. v: quanto escureceu; toque: força do vermelho; o céu da janela não muda."""
    cam=info['cam']; z=info['prof']; cima=np.isfinite(z); yy,xx=np.mgrid[0:H,0:W]; Z=np.where(cima,z,60.); L=np.stack([(xx+.5-cam.cx)/cam.f,-(yy+.5-cam.hz)/cam.f,np.ones((H,W))],-1); P=cam.O+(L@cam.R.T)*Z[...,None]; D=np.linalg.norm(P-(np.array(p)+[0,.12,0]),axis=-1)
    lum=img@np.array([.30,.55,.15]); m=_mascara(None,info); g=np.where(m,gente,1.)*lum; noite=np.stack([.035+g*.24,.045+g*.34,.105+g*.55],-1); n=np.clip(1-D/raio,0,1)**1.7; mc=_mascara(None,dict(info,atores=[a for a in info['atores'] if a.get('close')])); n=np.where(mc,np.clip(.40+.34*yy/H,0,1),n); n=np.ceil(n*7)/7*toque*forca; cima=cima|m|mc; n=n*cima      # quem está na frente da janela também escurece
    r=.62*lum+.85*np.clip(img[...,0]-img[...,1],0,1); verm=np.stack([.10+r*.98,.012+lum*.17,.03+lum*.17],-1); o=noite+(verm-noite)*np.clip(n,0,1)[...,None]
    vivo=(img[...,0]>.93)&(img[...,1]>.80)&cima&~m; o[vivo]=img[vivo]      # o que tem luz própria continua aceso
    k=cima[...,None]; o=np.where(k,o,img*.92); return np.clip(img+(o-img)*v,0,1).astype(np.float32)
_h=lambda *c:np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in c],np.float32)/255
MEDO=_h('#07030A','#1A050C','#3A0911','#6E0F18','#BE1622','#EE3A3A','#FFD2C0'); MEDO_G=_h('#0A0408','#2A0A10','#6A1C20','#B0443A','#E07C62','#F8B698','#FFE8D6')
def e_vermelho_e_preto(img,t,d,pt,info,v=1.):
    """Tudo em vermelho e preto, em sete degraus; as pessoas ficam um degrau mais claras para se destacar."""
    l=img@np.array([.32,.52,.16]); m=_mascara(None,info); n=np.digitize(l,[.055,.11,.19,.32,.52,.80]); g=np.digitize(l,[.05,.13,.26,.42,.60,.80]); o=np.where(m[...,None],MEDO_G[g],MEDO[n]); e=m.copy(); e[1:]|=m[:-1]; e[:-1]|=m[1:]; e[:,1:]|=m[:,:-1]; e[:,:-1]|=m[:,1:]; o[e&~m]=MEDO[0]; return (img+(o-img)*v).astype(np.float32)
EFEITOS.update(escuro_vermelho=e_escuro_vermelho,vermelho_e_preto=e_vermelho_e_preto)
