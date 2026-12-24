"""Todo lugar do acervo tem câmera própria na tela horizontal, com o adulto do palco inteiro em quadro e piso, parede ou móvel em toda a faixa do chão (acima dela, o vazio pode ser céu ou janela). As cinco salas de marca são de motor/salas_.py."""
import json,os,subprocess,sys
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDE='''
import sys,json; sys.path.insert(0,{p!r})
import numpy as np,estudio,acervo,salas,formato
acervo.todas('lugares'); R={{}}
y,x=np.meshgrid(np.r_[196:formato.H:9,formato.H-1],np.r_[0:formato.W:12,formato.W-1],indexing='ij'); y,x=y.ravel()+.5,x.ravel()+.5
for d in acervo.fichas():
    if d['tipo']!='lugar' or '/sala_' in d['arquivo']: continue
    S=salas.sala(d['id']); S._aplica({{}}); c=S.abertura; D=np.stack([(x-c.cx)/c.f,(c.hz-y)/c.f,np.ones(len(x))],-1); vazio=np.ones(len(x),bool)
    for p in S.pecas:
        if not p.some and vazio.any(): vazio[vazio]=~np.isfinite(p.hit(np.broadcast_to(c.O,D[vazio].shape),D[vazio])[0])
    R[d['id']]=dict(propria=S.deitada is not None,pes=c.ve((0,0,3.6))[:2],cabeca=c.ve((0,1.75,3.6))[1],vazio=[(int(a),int(b)) for a,b in zip(x[vazio],y[vazio])])
print(json.dumps(R))
'''

def test_cada_lugar_tem_camera_propria_e_nenhum_buraco():
    r=subprocess.run([sys.executable,'-X','utf8','-c',MEDE.format(p=P)],capture_output=True,text=True,encoding='utf-8',env={**os.environ,'PIXELSTUDIO_FORMATO':'horizontal'}); assert r.returncode==0,r.stderr[-2000:]
    R=json.loads(r.stdout.strip().splitlines()[-1]); assert len(R)>=30
    ruim={n:d for n,d in R.items() if not (d['propria'] and 170<d['pes'][0]<310 and 190<d['pes'][1]<250 and d['cabeca']>14)}; assert not ruim,ruim
    buraco={n:d['vazio'][:6] for n,d in R.items() if d['vazio']}; assert not buraco,buraco
