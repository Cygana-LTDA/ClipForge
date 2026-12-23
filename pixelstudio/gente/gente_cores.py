"""A tabela de cores de gente: a mesma para o corpo inteiro e para o close.

Cada cor de pano e de pele tem 5 tons, da sombra à luz. O corpo lê em RAMPA; o close, em PANO e PELE, que são esta mesma tabela.
Cor nova: `rampa('nome', '#', '#', '#', '#', '#')` (gente_tela) ou `cabelo('nome', ...)` aqui; as duas valem nos dois tamanhos.
Os tons que diferem entre corpo e close foram aprovados assim e ficam escritos lado a lado, em NO_CLOSE e nas duas tabelas de cabelo: não os iguale.
"""
import numpy as np
def hexs(*h): return np.array([[int(x[i:i+2],16) for i in (1,3,5)] for x in h],np.float32)/255
CORES={'black':('#08090D','#111219','#1B1D27','#292B36','#403C40'),'pants':('#07080B','#0F1117','#181B22','#242830','#34363A'),
 'slate':('#0B0E14','#171C25','#26303B','#374450','#505A5C'),'brown':('#120C12','#2A1A22','#452B28','#5C3D2B','#7A5932'),
 'white':('#38333F','#665F68','#9A9189','#C2B89E','#DAD0B0'),'grey':('#201F28','#3C3B45','#5C5B60','#7F7C76','#9C9682'),
 'navy':('#090B16','#141A30','#212B49','#34426A','#4C5B7A'),'jacket':('#0C0A10','#1A161E','#2A2429','#3D3532','#574A3A'),
 'fair':('#3A2430','#74483F','#A06E55','#C49A78','#D9B592'),'tan':('#33202B','#643B34','#90583F','#B5805A','#CC9C72'),'browns':('#2B1A26','#54302C','#7C4933','#9E6A47','#B88659'),
 'shoe':('#050608','#0D0E12','#1A1B21','#2B2C31','#45433F'),'sneak':('#45404A','#7A737A','#ACA496','#CFC5AA','#E0D7B8'),'red':('#2C0A12','#56111A','#8A1B23','#B02C2A','#C9493A'),
 # elenco de apoio e objetos
 'escura':('#1C1018','#3A2022','#5A3429','#7A4C36','#966548'),'rosada':('#40242E','#824B46','#B0745F','#D3A184','#E6C2A0'),
 'azulclaro':('#2B3044','#4E5A74','#7788A0','#A3B2BC','#C6CEC6'),'vinho':('#1C0912','#3A101E','#5C1A2B','#7E2C38','#A04A48'),
 'lilas':('#2A2036','#4B3D5A','#71607E','#978499','#B8A6AC'),'mostarda':('#38201C','#6A4020','#9C6726','#C28F36','#D9B257'),
 'verde':('#0E1A1A','#1B322C','#2E4E3E','#486B4F','#6E8A62'),'oliva':('#16160F','#2C2C1C','#46452A','#64623A','#86824F'),
 'creme':('#4A3C40','#83706A','#B9A48A','#D8C7A2','#E8DDBC'),'terra':('#2A1218','#552423','#83402E','#AB623E','#C98855'),
 'papelao':('#2E1E20','#5A3D2E','#8A6340','#B08856','#CCAA74'),'metal':('#1E212A','#3C424D','#666D76','#979B99','#C6C4B4'),
 'ambar':('#3A1C10','#7A4412','#B87318','#E0A030','#F2CB66'),'azul':('#0C1530','#182B58','#28488A','#3F6CB4','#6E9AD0'),'coral':('#3A0C20','#7A1C38','#B4304C','#DE5262','#EE7E7C'),
 # quem é de cada história
 'amarelo':('#3E2A1A','#80581E','#BE8E2C','#E2B646','#F2D578'),'palha':('#3C2A1E','#7A5A34','#B08A4E','#D0AC68','#E8CD90'),
 'capa':('#25343A','#466458','#739A7C','#A2C29A','#C8DCB8'),'oriental':('#3C2630','#7C5042','#B08058','#D6AC82','#E8C8A0'),'petroleo':('#081A20','#0F3138','#1B4E54','#2F7270','#5C9A8E'),
 'dino':('#1A2A1C','#32502C','#55803A','#7DA64C','#A8C66E'),'pelegato':('#3A1C14','#7A4020','#B86E2E','#DC9A4A','#F0C27C'),
 'xadrez':('#1C1210','#3E261C','#694430','#8E6444','#B08A60'),'pijama':('#22263C','#40486A','#66749A','#92A0B8','#BCC4CC'),'claro':('#34343E','#5C5E68','#8A8D90','#B2B3AC','#CFCBBB'),
 'amareloclaro':('#4E4038','#94804E','#CDB86A','#E6D68E','#F2E8B4'),'macacao':('#0A0E1C','#141E38','#22305A','#354A7C','#55709A'),
 # panos que nasceram no close
 'cinzac':('#33313C','#5A5862','#85838A','#AEABA6','#CBC7BA'),'musgo':('#141C18','#2A3626','#465234','#647046','#879060'),'bege':('#3C2E30','#6E5648','#A0836A','#C4A888','#DCC6A4'),
 'azulesc':('#0A0E1C','#141E38','#20305A','#32487C','#52699A'),'paleto':('#120F16','#231E26','#3A3138','#54464A','#70605C')}
# o mesmo nome com outro tom no close
NO_CLOSE={'terra':('#2E1C1E','#4C2E26','#6E4632','#8C6042','#A98058'),'amarelo':('#4A2A1E','#8A5A22','#C08A2A','#E0B13C','#F0CF6A')}
# o mesmo tom com outro nome no close
APELIDO={'limao':'amareloclaro','menta':'capa','metal2':'cinzac'}
RAMPA={n:hexs(*c) for n,c in CORES.items()}
class _Close(dict):
    """O que o close tem de seu e, no resto, a cor do corpo com esse nome, inclusive a que um vídeo criou depois."""
    def __missing__(s,n): return RAMPA[APELIDO.get(n,n)]
PANO=_Close({n:hexs(*c) for n,c in NO_CLOSE.items()}); PELE=_Close()
# cabelo: no corpo, h H y = sombra, meio e luz do cabelo e b B = barba e sobrancelha; no close, 5 tons da sombra à luz
FIO_CORPO={'blond':dict(h='#33241F',H='#56402A',y='#80633A',b='#5E4830',B='#7A5F3C'),'black':dict(h='#0C0B11',H='#1C1A22',y='#34313A',b='#16141A',B='#282428'),
 'red':dict(h='#2A1A18',H='#6A4427',y='#8C6236',b='#3A231B',B='#553420'),'curly':dict(h='#100C10',H='#231A1C',y='#43332C',b='#17120F',B='#2C211E'),
 'castanho':dict(h='#221618',H='#43291F',y='#6E4A30',b='#3A2620',B='#553A2A'),'acaju':dict(h='#2A1418',H='#552A20',y='#8A4C30',b='#4A2A24',B='#6A3E2C'),
 'branco':dict(h='#8A8480',H='#BDB7AC',y='#E2DDCE',b='#B4AEA4',B='#DCD6C8'),'prata':dict(h='#5A5560',H='#8E888C',y='#C4BEB4',b='#6E6668',B='#8E888C'),'escuro':dict(h='#140E12',H='#2A1C1C',y='#4C342C',b='#1C1416',B='#33241F')}
FIO_CLOSE={'loiro':('#241617','#3E2A22','#5C442B','#80633A','#A07F48'),'loira_barba':('#4A3226','#5E4630','#7E6038','#96753F','#B8944F'),
 'preto':('#08070C','#111017','#1E1C25','#34313A','#4A4650'),'cacheado':('#0A070A','#1A1316','#2D2224','#4A3932','#5E4A3C'),
 'careca':('#3A2430','#74483F','#8A6A60','#A08070','#B09080'),'ruiva_barba':('#24130F','#3A231B','#553420','#6E4828','#8F6636'),'barba_preta':('#08070C','#131118','#26232B','#34313A','#4A4650'),
 'grisalho':('#2E2A34','#4E4852','#7A747A','#A49E9C','#C8C2B8'),'branco':('#5A5560','#8A858A','#B8B2AE','#D8D2C6','#ECE6D8'),'acaju':('#1C0C10','#38181A','#5E2A20','#8A4430','#AC6440'),'castanho':('#170E10','#2C1A18','#4A2E22','#6E4A30','#8E6A46'),
 'negro':('#08070C','#121017','#201D28','#363240','#524C5C'),'cacheado2':('#0A070A','#181012','#2A1C1C','#46302A','#62483C'),'trancas':('#0B080B','#1C1214','#34221E','#523829','#745238'),
 'bigode_branco':('#5A5560','#A8A2A2','#D0CABF','#E6E0D2','#F4EFE2')}
# o cabelo do close de cada cabelo do corpo, para quem é cadastrado só com as cores do corpo
IRMAO={'blond':'loiro','black':'preto','red':'ruiva_barba','curly':'cacheado','prata':'grisalho','escuro':'cacheado2'}
def cabelo(nome,*tons):
    """Cor nova de cabelo e barba, em 5 tons da sombra à luz, para o corpo e para o close."""
    c=hexs(*tons); m=lambda a,b:'#'+''.join(f'{int(round(v*255)):02X}' for v in (c[a]+c[b])/2); FIO_CLOSE[nome]=tuple(tons); FIO_CORPO[nome]=dict(h=m(0,1),H=tons[2],y=tons[3],b=m(1,2),B=m(2,3))
def do_corpo(corpo):
    """As cores do close de quem só disse as do corpo: pele, cabelo, íris e batom."""
    h=corpo.get('hair'); r=dict(pele=corpo['skin'],cabelo=IRMAO.get(h,h),iris=corpo['iris'])
    if corpo.get('batom'): r['labio']=corpo['batom']
    return r
