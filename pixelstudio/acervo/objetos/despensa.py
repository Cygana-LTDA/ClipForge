"""Porta de correr, estante de potes e lata de mantimento, nas cores de um cômodo fechado aceso por uma luz só. O lugar pronto está em acervo/lugares/despensa.py. Chame cores() uma vez, dentro do lugar."""
import numpy as np
from salas import *
FICHAS=[
 {'id':'porta_de_correr','nome':'porta de correr','resumo':'porta branca lisa com puxador, que corre para o lado pelo estado do plano','canal':'livre','cores':'despensa.cores'},
 {'id':'estante_de_potes','nome':'estante de potes','resumo':'estante de parede inteira com fileiras de potes iguais, de tampa e faixa','canal':'livre','cores':'despensa.cores'},
 {'id':'lata_de_mantimento','nome':'lata de mantimento','resumo':'lata baixa e lisa, que serve de apoio para uma lanterna','canal':'livre','cores':'despensa.cores'},
]
EXEMPLOS={
 'porta_de_correr':{'args':[0,3]},
 'estante_de_potes':{'args':[0,3]},
 'lata_de_mantimento':{'args':[0,3]},
}
def cores():
    rampa('desp_parede','#0B0911','#1A141E','#382A30','#69503F','#A58256','#D6B47A')
    rampa('desp_porta','#110D15','#2B2029','#66504A','#B08D66','#E8C78C','#FCEABC')
    rampa('desp_prat','#0D0A12','#221A22','#4C3A3A','#87684E','#C49C68','#EBCB90')
    rampa('desp_pote','#0E0B14','#251E28','#544440','#93795C','#D0AE7A','#F3D9A2')
    rampa('desp_tampa','#0C0A12','#1E1A24','#3E3A40','#6A6058','#A08E70','#D4BC8C')
    rampa('desp_metal','#0A0910','#191820','#33323A','#5E5852','#A08A66','#F4D898')
def porta_de_correr(S,x,z,larg=1.96,alto=2.2,nome='porta'):
    """x = o meio, z = a face da frente. estado={nome: dict(x=0..1.9)} corre para a direita; o puxador fica à esquerda."""
    def folha(q):
        f=q.face=='frente'; b=.10; q.pinta(f&((np.abs(q.u-b)<q.fu*.6)|(np.abs(q.u-(q.w-b))<q.fu*.6))&(q.v>b)&(q.v<q.h-b),nivel=-1); q.pinta(f&((np.abs(q.v-b)<q.fv*.6)|(np.abs(q.v-(q.h-b))<q.fv*.6))&(q.u>b)&(q.u<q.w-b),nivel=-1)
    with S.nome(nome): S.caixa(x,.02,z+.02,larg,alto,.04,'desp_porta',tex=folha); S.caixa(round(x-larg/2+.10,6),.92,z-.012,.035,.30,.025,'desp_metal')
def estante_de_potes(S,x,z,larg=2.7,alturas=(.12,.58,1.04,1.50,1.96),potes=9,vira=False,nome='prateleiras'):
    """Uma fileira de potes por altura, a 0,29 m um do outro. vira=True põe a frente para o fundo, para quem olha de lá (câmera com giro=180). Num grupo com nome: estado={nome: dict(visivel=False)} tira tudo."""
    d=1 if vira else -1
    with S.nome(nome):
        S.caixa(x,0,z-d*.22,larg,2.5,.04,'desp_prat',.20,sombra=False)
        for y in alturas:
            S.caixa(x,y-.035,z,larg-.02,.035,.40,'desp_prat',.06,sombra=False)
            for k in range(potes):
                c=x-.145*(potes-1)+.29*k; h=.25; S.cilindro(c,y,z+d*.04,.078,h,'desp_pote',.20,sombra=False,tex=lambda q:(q.pinta((q.face=='lado')&(q.v>.07)&(q.v<.16),nivel=1),q.pinta((q.face=='lado')&(q.v>.11)&(q.v<.11+q.fv),nivel=-2))); S.cilindro(c,y+h,z+d*.04,.082,.045,'desp_tampa',.14,sombra=False)
        for a in(-1,1): S.caixa(x+a*round(larg/2-.02,6),0,z,.03,2.5,.40,'desp_prat',-.02,sombra=False)
def lata_de_mantimento(S,x,z,alto=.28,nome='lata'):
    with S.nome(nome): S.cilindro(x,0,z,.115,alto,'desp_metal',-.30,tex=lambda q:(q.pinta((q.face=='lado')&((q.v<.03)|(q.v>q.h-.03)),nivel=-1),q.pinta((q.face=='lado')&(q.v>.07)&(q.v<.19),nivel=1)))
