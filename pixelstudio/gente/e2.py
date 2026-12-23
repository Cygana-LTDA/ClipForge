"""Os seis personagens da casa como foram aprovados (estilo 2), numa pose só. É a referência: motor.personagem usa nas salas e gente.py
redesenha as mesmas formas com esqueleto. python e2.py saida.png [id ...]"""
import sys, numpy as np
from motor import hexs
from io_ import write
from traco import blur, fill, line
from heads2 import H2
W,H=88,136
BG,SH=hexs('#A5936F','#6F644D')
R={'black':hexs('#08090D','#111219','#1B1D27','#292B36','#403C40'),'pants':hexs('#07080B','#0F1117','#181B22','#242830','#34363A'),
 'slate':hexs('#0B0E14','#171C25','#26303B','#374450','#505A5C'),'brown':hexs('#120C12','#2A1A22','#452B28','#5C3D2B','#7A5932'),
 'white':hexs('#38333F','#665F68','#9A9189','#C2B89E','#DAD0B0'),'grey':hexs('#201F28','#3C3B45','#5C5B60','#7F7C76','#9C9682'),
 'navy':hexs('#090B16','#141A30','#212B49','#34426A','#4C5B7A'),'jacket':hexs('#0C0A10','#1A161E','#2A2429','#3D3532','#574A3A'),
 'fair':hexs('#3A2430','#74483F','#A06E55','#C49A78','#D9B592'),'tan':hexs('#33202B','#643B34','#90583F','#B5805A','#CC9C72'),'browns':hexs('#2B1A26','#54302C','#7C4933','#9E6A47','#B88659'),
 'shoe':hexs('#050608','#0D0E12','#1A1B21','#2B2C31','#45433F'),'sneak':hexs('#45404A','#7A737A','#ACA496','#CFC5AA','#E0D7B8'),'red':hexs('#2C0A12','#56111A','#8A1B23','#B02C2A','#C9493A')}
HC={'blond':dict(h='#33241F',H='#56402A',y='#80633A',b='#5E4830',B='#7A5F3C'),'black':dict(h='#0C0B11',H='#1C1A22',y='#34313A',b='#16141A',B='#282428'),'red':dict(h='#2A1A18',H='#6A4427',y='#8C6236',b='#3A231B',B='#553420'),'curly':dict(h='#100C10',H='#231A1C',y='#43332C',b='#17120F',B='#2C211E')}
C={'lotus':dict(skin='fair',hair='blond',iris='#5F7F70',top='black',pants='pants',shoe='shoe',sleeve='short',pose='belt',kind='polo'),
 'pixel':dict(skin='tan',hair='curly',iris='#201018',top='white',pants='slate',shoe='sneak',sleeve='short',pose='laptop',kind='open'),
 'atomx':dict(skin='tan',hair='black',iris='#3A2218',top='black',pants='slate',shoe='brown',sleeve='short',pose='cross',kind='vest'),
 'shiva':dict(skin='fair',hair='red',iris='#6A8C94',top='black',pants='grey',shoe='shoe',sleeve='long',pose='tool',kind='hood'),
 'irisac':dict(skin='browns',hair='curly',iris='#2C1810',top='jacket',pants='navy',shoe='brown',sleeve='long',pose='cross',kind='jacket'),
 'lotus_b':dict(skin='fair',hair='black',iris='#2E1C14',top='black',pants='pants',shoe='shoe',sleeve='short',pose='belt',kind='tee')}
def draw(who,fundo=BG,sombra=SH):
    c=C[who]; g=np.random.default_rng(11); img=np.zeros((H,W,3),np.float32)+fundo; yy,xx=np.mgrid[0:H,0:W]
    noise=blur(g.random((H,W)),1); noise=(noise-noise.mean())/noise.std()
    img[((xx-44.5)/25.5)**2+((yy-127)/5.2)**2<1]=sombra
    def part(pts,ramp,shade=0.,folds=(),lift=0.,cuts=(.12,.36,.66,.90)):
        """Flat shape lit from the left; folds are short dark strokes with a light edge above them."""
        m=fill(pts,W,H); r=R[ramp]
        any_=m.any(1); xl=np.where(any_,m.argmax(1),0)[:,None]; xr=np.where(any_,W-m[:,::-1].argmax(1),1)[:,None]
        u=(xx-xl)/np.maximum(xr-xl,1); t=.86-.68*u-shade+lift+noise*.045
        for f in folds:
            b=np.zeros((H,W),bool); line(b,f); t=t-.34*b; t=t+.20*(np.roll(b,(-1,-1),(0,1))&~b)
        img[m]=r[np.digitize(t,cuts)][m]; return m
    def px(pts,col):
        for x,y in pts: img[int(y),int(x)]=col
    S=R[c['skin']]
    top=c['top']; sl=c['sleeve']; pose=c['pose']; pa=c['pants']
    # legs, the far one in shadow; boots point outwards
    part([(45,72),(56,72),(57,90),(56.5,104),(56,120),(47.5,120),(47.5,104),(45,88)],pa,.24,[[(49,96),(53,94)],[(49,99),(54,98)],[(50,113),(54,112)],[(49,117),(54,117)],[(47,80),(52,77)]])
    part([(33,72),(46,72),(46,86),(43,104),(41,120),(32.5,120),(32,104),(32.5,90)],pa,0,[[(34,95),(38,97)],[(35,99),(40,98)],[(34,113),(38,114)],[(33,117),(39,117)],[(40,80),(44,77)],[(44,78),(45,86)]])
    part([(48,120),(56,120),(58.5,124),(59,128),(47,128),(47,124)],c['shoe'],.12); part([(33,120),(41,120),(41.5,128),(26,128),(26,126),(31,123)],c['shoe'],0)
    for a,b in ((26,42),(47,59)): img[127,a:b]=R['shoe'][0] if c['shoe']!='sneak' else R['red'][2]
    long=sl=='long'
    def arm_r_down():
        if long:
            part([(55,41),(60,42),(64,46),(65,50),(66.5,62),(66,76),(60,76),(59,62),(57,52)],top,.34,[[(60,58),(65,56)],[(60,61),(66,61)],[(61,70),(65,69)]]); hy=76
        else:
            part([(59,54),(65,54),(66,64),(64.5,76),(60.5,76),(59.5,66)],c['skin'],.34); part([(55,41),(60,42),(64,46),(65.5,50),(66,57),(58,57)],top,.34,[[(60,50),(65,49)]]); hy=76
        part([(60,hy),(65,hy),(65.5,hy+4),(64,hy+8),(61,hy+8),(59.5,hy+4)],c['skin'],.18); img[hy+4:hy+8,63]=S[1]
    def arm_l_belt():
        if long: part([(32,40),(37,42),(35,52),(30,60),(40,66),(40,72),(28,68),(23.5,61),(26,50)],top,-.02,[[(26,58),(31,61)],[(27,62),(32,63)],[(33,66),(34,70)]])
        else:
            part([(26,54),(32,55),(31,60),(41,66),(40,71),(28,67),(24,61)],c['skin'],-.04,[[(27,64),(33,66)]]); part([(32,40),(37,42),(35,52),(33,58),(24.5,56),(27,48)],top,-.02,[[(27,51),(32,52)]])
        part([(38,65),(44,66),(45,70),(43,73),(38,72)],c['skin'],-.05); img[71,40:44]=S[1]
    def arm_l_down():
        part([(25,54),(31,55),(30.5,66),(29,76),(25,76),(24,66)],c['skin'],-.04); part([(32,40),(37,42),(34,52),(32,58),(23.5,57),(26,48)],top,-.02,[[(27,51),(32,52)]]) if not long else None
        part([(25,76),(29.5,76),(30,81),(28,84),(25,83)],c['skin'],0)
    if pose in('belt','laptop','tool'): arm_r_down()
    # neck and chest
    part([(39,34),(49,34),(50,41),(38,41)],c['skin'],.30)
    body=[(40,38.5),(48,38.5),(57,41),(60,48),(59,60),(57.5,74),(32,74),(31.5,60),(30,48),(33,41)]
    k=c['kind']
    f0=[[(36,58),(41,62)],[(34,66),(40,69)],[(52,56),(56,60)],[(50,68),(56,66)],[(44,71),(50,72)]]
    if k in('polo','tee'):
        part(body,top,.04,f0)
        if k=='polo':
            part([(39,37),(44.5,46),(41,48),(36,40)],top,-.18); part([(49,37),(44.5,46),(48,48),(52,40)],top,-.02)
            part([(41,37.5),(48,37.5),(44.6,45)],c['skin'],.16); b=np.zeros((H,W),bool); line(b,[(36,41),(41,48),(44,45)]); line(b,[(52,41),(48,48),(45,45)]); img[b]=R['red'][3]
            img[46:52,44]=R[top][0]; px([(43,41),(44,41),(45,41),(44,40),(43,39),(45,39)],hexs('#3F4C50')[0]); px([(41,42),(42,44),(43,47),(44,50),(46,44),(45,47)],hexs('#B5923F')[0]); px([(44,51)],hexs('#E0C268')[0])
            for x,y in ((51,50),(52,49),(53,50),(52,50),(50,51),(54,51),(51,51),(52,51),(53,51)): img[y,x]=R['red'][3]
            for x in range(25,33):
                if img[57,x,0]<.2: img[57,x]=R['red'][2]
            for x in range(58,66): img[56,x]=R['red'][1]
        else:
            part([(40,37),(48,37),(47,41),(44,42.5),(41,41)],c['skin'],.12)
            for x,y in [(44,51),(44,52),(43,53),(44,53),(45,53),(41,54),(43,54),(44,54),(45,54),(47,54),(41,55),(42,55),(43,55),(44,55),(45,55),(46,55),(47,55),(42,56),(43,56),(44,56),(45,56),(46,56),(43,57),(44,57),(45,57)]: img[y,x]=R['red'][3 if x<45 else 2]
    if k=='open':
        part(body,'black',.0,[[(42,58),(47,60)],[(42,66),(46,64)]]); part([(40,37),(48,37),(47,42),(44,44),(41,42)],c['skin'],.10)
        part([(40,38),(37,40),(40,56),(39.5,77),(31.5,77),(31.5,60),(30,48),(33,41)],'white',.02,[[(33,60),(37,63)],[(34,69),(38,68)],[(38,44),(39,52)]]); part([(48,38),(51,40),(48.5,56),(49,77),(58,77),(59,60),(60,48),(57,41)],'white',.18,[[(52,57),(57,60)],[(51,68),(56,66)],[(49,46),(48,55)]])
        part([(39,37),(36,40),(38,48),(41,43)],'white',-.1); part([(49,37),(52,40),(50,48),(47,43)],'white',.05); img[52:55,54]=R['red'][3]; img[52:55,53]=R['red'][2]; px([(42,45),(43,46),(44,47),(45,46),(46,45)],hexs('#6E6A68')[0])
    if k=='vest':
        part(body,'black',0,[]); part([(41,37.5),(48,37.5),(44.6,44)],c['skin'],.14); part([(39,37),(44,46),(40,47),(36,40)],'black',-.22); part([(49,37),(45,46),(49,47),(52,40)],'black',-.05)
        part([(36,40),(41,49),(43,56),(43,75),(31.5,75),(31.5,60),(31,48),(33.5,42)],'grey',-.06,[[(33,70),(41,70)]]); part([(52,40),(48,49),(46,56),(46,75),(58,75),(59,60),(59,48),(56,42)],'grey',.12,[[(48,70),(56,70)]])
    if k=='hood':
        part([(33,41),(37,34),(44,38),(51,34),(56,41),(50,46),(39,46)],top,.22); part(body,top,.03,f0); part([(34,41),(38,36),(40,42),(44.5,47),(48,42),(51,36),(55,41),(49,50),(44.5,52),(39,50)],top,-.16); part([(41,38),(48,38),(47,42),(44.5,45),(42,42)],'black',.35)
        part([(37,61),(52,61),(55,71),(34,71)],top,-.12); img[61,37:52]=R[top][0]; img[71,34:55]=R[top][0]; img[48:58,41]=hexs('#B8AE96')[0]; img[48:56,47]=hexs('#8E8674')[0]
    if k=='jacket':
        part(body,'navy',.02,[]); part([(41,37.5),(48,37.5),(44.6,45)],c['skin'],.10); part([(40,37),(44.5,47),(41,48),(37,40)],'navy',-.2); part([(49,37),(44.5,47),(48,48),(51,40)],'navy',-.02); img[48:74,44]=R['navy'][0]
        part([(38,38),(41,56),(40.5,77),(31,77),(31,60),(30,48),(33,41)],top,-.04,[[(33,60),(38,63)],[(34,69),(39,68)]]); part([(51,38),(47.5,56),(48,77),(58.5,77),(59.5,60),(60,48),(57,41)],top,.14,[[(52,57),(57,60)]])
        part([(38,36),(34,41),(37,49),(41,45)],top,-.3); part([(50,36),(54,41),(51,49),(48,45)],top,-.08); px([(54,51),(55,51),(54,52),(55,52)],hexs('#C24A5C')[0])
    # belt
    if k in('polo','tee'): img[74:76,33:57]=np.where((np.arange(33,57)<36)[:,None],R['shoe'][3],R['shoe'][1]); img[74:76,43:46]=hexs('#8A8069')[0]
    if pose=='belt': arm_l_belt()
    if pose=='tool':
        part([(32,40),(37,42),(35,52),(32,61),(27,66),(22,62),(25,50)],top,-.02,[[(26,52),(32,54)],[(25,58),(31,60)]]); part([(23,62),(29,66),(27,54),(25,48),(20,49),(21,56)],top,-.10,[[(21,55),(26,55)]])
        img[31:43,21]=hexs('#C9C4B0')[0]; img[31:43,22]=hexs('#8A877C')[0]; part([(20,42),(24,42),(24,48),(20,48)],'red',-.1); part([(19,44),(25,43.5),(26,49),(20,50)],c['skin'],-.08); img[46,20:25]=S[1]; part([(20.5,50),(23.5,50),(23.5,53),(20.5,53)],'red',.1)
    if pose=='laptop':
        part([(20,58),(38,55),(39,69),(21,72)],'grey',-.08); part([(21.5,59.5),(36.8,57),(37.5,67.5),(22.5,70)],'slate',.1); px([(29,62),(30,62),(29,63),(30,63)],R['red'][3])
        part([(26,54),(32,55),(30,66),(36,69),(35,74),(25,71),(23.5,62)],c['skin'],-.04); part([(32,40),(37,42),(35,52),(33,58),(24.5,56),(27,48)],'white',-.02,[[(27,51),(32,52)]]); part([(33,68),(38,67),(39,71),(36,74),(33,73)],c['skin'],-.1)
    if pose=='cross':
        lt=top if long else c['skin']
        part([(55,41),(60,42),(63,45),(65,52),(65,60),(60,64),(54,63),(55,54)],top if long else 'black',.28,[[(60,56),(64,58)]]); part([(35,41),(30,42),(27,45),(25,52),(24.5,60),(29,64),(36,63),(35,54)],top if long else 'black',-.02,[[(26,55),(31,57)]])
        part([(33,58),(52,53),(56,56),(55,60),(36,64)],lt,.16,[[(40,60),(50,57)]]); part([(28,57),(33,56),(52,60),(58,59),(59,63),(54,66),(34,66),(27,63)],lt,-.02,[[(34,63),(44,65)],[(48,62),(55,63)]])
        part([(33,54.5),(37,53.5),(39,58),(35,60)],c['skin'],-.12) ; part([(56,57),(61,54),(63,57),(61,62),(57,63)],c['skin'],.02); img[58,58:61]=S[1]; img[60,58:61]=S[1]
        if not long: b=np.zeros((H,W),bool); line(b,[(28,64),(36,66),(54,66)]); img[b]=S[1]
    # marcas pequenas no braço
    ink=hexs('#4A4A4C')[0]
    if who=='lotus': px([(61,59),(62,60),(63,59),(61,62),(62,63),(63,64),(64,61),(61,66),(63,67),(62,69),(61,71),(63,71),(62,73)],ink); img[74:76,60:65]=hexs('#A9A595')[0]; img[74:76,62]=R['shoe'][1]
    if who=='lotus_b':
        for x,y in g.integers([60,58],[65,76],(26,2)): img[y,x]=ink*.8
        for x,y in ((28,62),(29,64),(31,64),(33,66),(35,66),(30,66),(37,68),(32,63)): img[y,x]=ink
    if who=='pixel': px([(26,60),(27,62),(25,63),(27,65),(26,67),(28,68)],ink)
    # head
    hc={a:hexs(v)[0] for a,v in HC[c['hair']].items()}; pal={**hc,'S':S[4]*.35+S[3]*.65,'s':S[2],'d':S[1],'D':S[0],'r':S[2]*.8+np.array([.12,.0,.0]),'k':hexs('#120C10')[0],'i':hexs(c['iris'])[0],'w':hexs('#C9C2AA')[0],'g':hexs('#2A2022')[0],'G':hexs('#7A3F3C')[0],'o':hexs('#2A1418')[0],'c':S[2]*.6+hexs('#6E6460')[0]*.4}
    if who=='lotus': pal['b']=hexs('#5A4030')[0]; pal['B']=hexs('#7E6038')[0]; pal['y']=hexs('#96753F')[0]
    if who=='irisac': pal['w']=hexs('#DDD5BC')[0]
    rows=H2[who].strip('\n').split('\n'); y0=37-len([1 for q in rows]) if who!='shiva' else 14
    if who=='shiva': y0=14
    for j,row in enumerate(rows):
        for i,ch in enumerate(row):
            if ch!='.': img[y0+j,35+i]=pal[ch]
    return img
def mascara(who):
    """Onde há personagem, sem olhar a cor: o que não muda quando o fundo muda. Um pixel dele da cor do fundo continua dentro."""
    return (np.abs(draw(who)-draw(who,1-BG,1-SH)).max(-1)<1e-5)
if __name__=='__main__':
    ims=[draw(q) for q in sys.argv[2:] or C]; ims+=[np.zeros_like(ims[0])]*(-len(ims)%3); write(sys.argv[1],np.vstack([np.hstack(ims[i:i+3]) for i in range(0,len(ims),3)]),6)
