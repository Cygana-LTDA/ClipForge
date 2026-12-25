"""As cinco salas de marca na tela horizontal: a mesma lente, a pessoa inteira na tela e nenhuma borda sem parede. Só os raios da câmera, sem desenhar; o vertical é de test_vertical.py."""
import os,subprocess,sys
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# noutro processo: o formato é decidido na primeira importação, e os outros testes são verticais
CODIGO='''import sys; sys.path.insert(0,sys.argv[1])
import estudio,numpy as np
from estudio import sala
lentes=set()
for n in ('lotus','pixel','atomx','shiva','irisac'):
    S=sala(n); c=S.abertura; lentes.add((c.f,c.z)); assert S.deitada,n
    pe,topo=c.ve((0,0,3.6))[1],c.ve((0,1.75,3.6))[1]; assert topo>40 and pe<256 and .55<(pe-topo)/270<.65,(n,topo,pe)
    for d in (0,-.4,.4):      # parado e com a câmera andando de lado
        S._olho(c.mais(x=d).O); I=S._raios(c.mais(x=d))[3].reshape(270,480); borda=np.concatenate([I[0],I[-1],I[:,0],I[:,-1]]); assert (borda>=0).all(),(n,d,'borda sem parede')
        if d==0: vistos={g for g,G in S.grupos.items() if {id(p) for p in G.pecas}&{id(S.pecas[i]) for i in np.unique(I) if i>=0}}
    assert not vistos&{'armario','porta_vidro_grupo'},(n,vistos)      # o armário da atomx e a porta da irisac entrariam cortados
assert len(lentes)==1,lentes
'''
def test_salas_de_marca_cabem_na_tela_deitada():
    r=subprocess.run([sys.executable,'-X','utf8','-c',CODIGO,P],capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL,env={**os.environ,'PIXELSTUDIO_FORMATO':'horizontal'}); assert r.returncode==0,r.stderr[-2000:]
