"""A placa da Lotus deste vídeo: o nome, a linha e a borda. A flor é acervo/objetos/flor_lotus.py."""
from motor import hexs
import fonte
from acervo.objetos.flor_lotus import flor_lotus as flor
def _cola(I,m,x,y,cor):
    h,w=m.shape; I[y:y+h,x:x+w][m]=hexs(cor)[0]
def nome(I,cx,y,tam):
    a,b=fonte.escreve('LOTUS',tam),fonte.escreve('SQUAD',tam); g=4 if tam=='p' else 7; x=cx-(a.shape[1]+g+b.shape[1])//2; _cola(I,a,x,y,'#F6F1E4'); _cola(I,b,x+a.shape[1]+g,y,'#E0383F')
def linha(I,cx,y,s): m=fonte.escreve(s,'p'); _cola(I,m,cx-m.shape[1]//2,y,'#C8C0AE')
def borda(I,e): c=hexs('#C9303A')[0]; I[:e]=c; I[-e:]=c; I[:,:e]=c; I[:,-e:]=c
