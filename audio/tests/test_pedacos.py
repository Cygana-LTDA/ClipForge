"""Som comprido aos pedaços: a mistura, a música e os filtros dão o mesmo que a conta inteira. Nada aqui dura dez minutos."""
import json
import numpy as np,pytest
from audio.analisar.volume import cortes,rms
from audio.base import fita as F,medida,sinal as B
from audio.comandos import sons
from audio.compor import partitura as C
from audio.compor.comum import _curva_eq,eq
from audio.compor.instrumentos import amplificador
from audio.editar import pista

def test_som_em_pedacos_e_o_mesmo(tmp_path):
    """O que se lê aos pedaços é igual ao inteiro, amostra por amostra; o volume de música longa, medido aos poucos, fica a menos de um milésimo de dB."""
    R=B.SR; rng=np.random.default_rng(0); x=(rng.standard_normal((2,25*R+777))*np.linspace(.01,.2,25*R+777)).astype(np.float32)
    assert rms(x.T)==rms(x.T[a:b] for a,b in cortes(x.shape[1]))
    assert abs(medida.lufs(x)-medida.lufs_aos_poucos(lambda i,j:x[:,i:j],x.shape[1],4))<1e-3 and medida.lufs_aos_poucos(lambda i,j:x[:,i:j],100)==-99.
    for de,ate in ((-.7,.4),(0,0),(1,-1)): assert np.array_equal(np.concatenate([pista._lado(de,ate,1001,i,min(1001,i+300)) for i in range(0,1001,300)]),np.linspace(de,ate,1001))
    T=pista.Tempos(dict(dur=12.,falas=[],planos=[dict(plano=1,ini=0.,dur=5.),dict(plano=2,ini=5.,dur=7.)])); n=12*R; som=rng.standard_normal((2,R))*.1
    E=pista.acerta([dict(arquivo='a',plano=1,em=.2,fundo=True,ate=dict(plano=2,fim=-1.),lado=[-1,1],cede_db=3),dict(arquivo='a',plano=1,em=4.5,corta=True,cede_db=6),dict(silencio=dict(plano=2),menos=['a']),dict(arquivo='a',plano=2,em=6.5)],T)
    (tmp_path/'a').write_bytes(b''); C=pista.camadas(E,T,n,str(tmp_path),lambda a:som); m=x[:,:n]; V=pista.presencas(C); K=[(0,70001),(70001,239999),(239999,n-100),(n-100,n)]
    assert np.array_equal(pista.soma(C,n),np.concatenate([pista.soma(C,n,i,j) for i,j in K],1)); y=pista.abaixa(m,E,C,T); assert np.array_equal(y,np.concatenate([pista.abaixa(m[:,i:j],E,C,T,i,V) for i,j in K],1)) and not np.array_equal(y,m)

@pytest.mark.parametrize('m,fica',[('cygana_assalto',('baixo',)),('irisac_orquestra',('violinos1',))])
def test_musica_longa_em_janelas_e_a_mesma(m,fica,monkeypatch):
    """O acorde final, em 4 s, composto em janelas de 1 s, como uma música de dez minutos em janelas de 30: o som é o da conta inteira."""
    def toca():
        p=json.loads(json.dumps(sons.modulo(m).tema(12.))); g='esqueleto' if 'esqueleto' in p else 'trechos'; u=p[g][-1]; u['de'],u['ate']={'plano':1,'em':0},{'fim_video':0}; p[g]=[u]
        for b in u['blocos'] if g=='trechos' else p['trechos'][u['id']]: b['notas']=[q for q in b['notas'] if q[0] in fica]
        T=pista.Tempos(dict(dur=4.,planos=[dict(plano=1,ini=0,dur=4.)],falas=[]))
        return C.compor(p,T,proc=1)
    a,fa,ia=toca()
    if m=='cygana_assalto': monkeypatch.setattr(F,'INTEIRO',4*F.SR); assert np.array_equal(toca()[0],a)      # no limite certo ainda é a conta inteira, também para a cauda da sala, que passa do fim
    lido=[]; le=F.Fita.le; monkeypatch.setattr(F,'INTEIRO',0); monkeypatch.setattr(F,'PASSO',F.SR); monkeypatch.setattr(F.Fita,'le',lambda s,i,j:(lido.append((s.canais,(j-i)/F.SR)),le(s,i,j))[1]); b,fb,ib=toca(); assert fa.keys()==fb.keys()=={*fica}
    for x,y in [(a,b)]+[(fa[i],fb[i]) for i in fica]: d=np.abs(x-y); assert d[:,F.SR:-F.SR//2].max()<1e-4 and d.max()<.05      # nas pontas, a conta inteira emenda o fim com o começo (audio/base/fita.py)
    assert abs(ia['lufs']-ib['lufs'])<.02 and [t['ini'] for t in ia['trechos']]==[t['ini'] for t in ib['trechos']]
    assert sum(c==2 and q>3.9 for c,q in lido)==len(fica)+1      # só a leitura final deste teste pede inteiras as faixas e a soma
def test_filtro_em_tamanho_rapido_e_a_conta_circular_de_sempre():
    """Um primo de amostras, com as pontas altas: emendado até um tamanho rápido, o filtro dá o mesmo som, também onde o fim encosta no começo."""
    n=100003; x=np.random.default_rng(1).standard_normal((2,n))*.1+np.linspace(-.3,.3,n); assert not B._so_pequenos(n) and B._tamanho(n)%64==0 and n<=B._tamanho(n)<n*1.02
    for y,g in ((medida._k(x),medida._curva_k(n)),(eq(x,3.,2.),_curva_eq(n,3.,2.)),(B.filtra(x[0],C._harmonicos_do_grave),C._harmonicos_do_grave(n))):
        z=np.fft.irfft(np.fft.rfft(x if y.ndim==2 else x[0],axis=-1)*g,n,axis=-1); assert y.shape==z.shape and np.abs(y-z).max()<10**(-100/20)
def test_limitador_e_cliques_em_pedacos_iguais_bit_a_bit():
    r=np.random.default_rng(3); n=F.SR*3+17; x=.3*r.standard_normal((2,n)); x[:,70000]+=5; le=lambda i,j:x[:,i:j]
    inteiro=medida.limiter(x*1.7,.8,release=.09); y=F.Limitador(le,n,19200)(1.7,.8); assert np.array_equal(np.concatenate([y(a,min(n,a+5000)) for a in range(0,n,5000)],1),inteiro)
    z=.1*np.sin(np.arange(n)/50)*np.ones((2,1)); z[:,60000]+=.5; assert medida.cliques(z)==medida.cliques_aos_poucos(lambda i,j:z[:,i:j],n,48*100)==[1.249,1.25]
    assert abs(F.pico_real(lambda i,j:z[:,i:j],n,n-1)-medida.true_peak(z))<1e-3
    w=x[0]; assert np.array_equal(amplificador(w[5000:9000],trem=.4,inicio=2.,pico=np.abs(w).max(),a=5000),amplificador(w,trem=.4,inicio=2.)[5000:9000])      # o tremolo não recomeça em cada janela
