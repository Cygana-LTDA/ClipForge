"""As pastas do estúdio: um módulo por arquivo, os nomes de sempre para os vídeos e o que cada pasta faz com o cache."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

BASE = Path(__file__).resolve().parents[1]


def filho(codigo, *a, cwd=None):
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", codigo, *map(str, a)], capture_output=True, text=True, encoding="utf8", stdin=subprocess.DEVNULL, timeout=120, cwd=cwd)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_pastas_do_caminho_nao_sao_pacotes():
    """Com __init__.py, `import motor` acharia a pasta motor/ em vez de motor/motor.py, e um arquivo teria dois módulos."""
    for p in ("motor", "gente", "comandos"):
        assert not (BASE / p / "__init__.py").exists(), p
    soltos = [f.stem for p in (".", "motor", "gente", "comandos") for f in (BASE / p).glob("*.py")]
    assert len(soltos) == len(set(soltos)), "dois arquivos com o mesmo nome: só um deles seria importado"


def test_nenhum_teste_poe_comandos_na_frente_do_estudio():
    """Vários arquivos de teste rodam no mesmo processo, em grupos que mudam. Um que só pusesse no caminho o que falta deixaria comandos/ na frente quando outro já pôs a base,
    e `import acervo` acharia comandos/acervo.py: falha que aparece ou não conforme o grupo."""
    P, achou = str(BASE), 0
    for f in (BASE / "tests").glob("test_*.py"):
        for linha in re.findall(r"^sys\.path\[:0\]=.*$", f.read_text("utf8"), re.M):
            for ja in ([], [P], ["x", P]):
                falso = SimpleNamespace(path=list(ja))
                exec(linha, dict(sys=falso, os=os, P=P))
                assert falso.path[0] == P or falso.path == ["x", P], (f.name, ja, falso.path)
            achou += 1
    assert achou >= 4


ANTIGO = """import sys,os; AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,{base!r}]
from salas import *
from estudio import *
import motor,moveis,telas,efeitos,cartelas,fonte,logo,io_,render_,salas
import gente,gente_poses as gp,gente_objetos as go,gente_elenco,gente_cabeca,gente_tela,rosto,rosto_traco
from voz import falas_atual
import cartaz
@ambiente('meu_lugar')
def meu_lugar(): S=Sala(); S.comodo(-2,2,6,3,mat='papel'); balcao(S,0,4); return S
v=Video('cafe',falas=[dict(id='a',quem='zelador',texto='Oi',dur_s=1.)]); v.plano('meu_lugar',falas=['a'],atores=Ator('zelador',pos=(0,3.6)))
if __name__=='__main__':
    assert cartaz.MEU and salas.AMBIENTES['meu_lugar'] is estudio_ambientes()['meu_lugar']; v.main()
"""


def test_video_escrito_para_o_estudio_de_uma_pasta_so(tmp_path):
    """Os nomes soltos de sempre, e o arquivo do vídeo na frente de um da base com o mesmo nome."""
    (tmp_path / "cartaz.py").write_text("MEU=True\n", encoding="utf8")
    t = ANTIGO.format(base=str(BASE)).replace("estudio_ambientes()", "__import__('estudio').AMBIENTES")
    (tmp_path / "video.py").write_text(t, encoding="utf8")
    r = subprocess.run([sys.executable, "-X", "utf8", str(tmp_path / "video.py"), "quadros", "procs=2"], capture_output=True, text=True, encoding="utf8", stdin=subprocess.DEVNULL, timeout=120)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "cafe-quadros.png").exists()


def test_nome_antigo_das_pecas():
    """`from pecas import padaria` traz o lugar e os objetos dele, como antes da divisão."""
    assert "['padaria_pronta'] True True True" in filho(
        "import sys; sys.path.insert(0,sys.argv[1]); from estudio import *; from pecas import padaria,efeitos_extra,poses_extra; import gente,efeitos\n"
        "print([n for n in AMBIENTES if n=='padaria_pronta'],callable(padaria.forno),'contra' in efeitos.EFEITOS,'varrer' in gente.ACOES)", BASE)


# o que os vídeos recebem de estudio.py, além dos móveis de motor/moveis.py: há história fora do repositório que usa estes nomes, então nenhum sai, nem o que o estúdio deixou de usar
PORTA = """A AMBIENTES ANDAM Ator Balao Caminho Close Efeito FPS Fala MARCA Movimento NEUTRO Plano QPS SUAVE Sobre Solto Texto Tremor Video ambiente bisect caixas cartao_final claro corpo
curva_de curvas efeitos estilo_de hashlib inspect json math nome_acao os re sala silabas subprocess tempfile time valor""".split()


def test_os_nomes_que_o_video_recebe():
    """Nem de menos, que quebra vídeo pronto, nem de mais, que troca em silêncio um nome dele. `_gente` não vai no *, mas o script de som de um vídeo já feito o pede pelo nome."""
    saida = filho("import sys; sys.path.insert(0,sys.argv[1]); from estudio import _gente; N={}; exec('from estudio import *',N); import moveis,gente; assert _gente() is gente; print(*sorted(set(N)-set(vars(moveis))))", BASE)
    assert saida.split() == PORTA


def test_qualquer_arquivo_pode_ser_o_primeiro(tmp_path):
    """A base e o acervo se importam um ao outro: nenhuma ordem de import pode deixar uma lista pela metade."""
    for m in ("gente_poses", "gente_objetos", "rosto", "gente_elenco", "cartelas", "acervo.personagens.casa", "acervo.acoes.andar", "acervo.efeitos.cartelas", "acervo.objetos.na_mao_papel"):
        assert filho(
            f"import sys; sys.path.insert(0,sys.argv[1]); import estudio,{m},gente,rosto,efeitos\n"
            "print(len(gente.ELENCO),len(gente.QUEM),len(gente.ACOES),len(gente.OBJETOS),len(efeitos.EFEITOS),len(efeitos.TRANSICOES),'cliente_e' in rosto.GENTE,'correr' in gente.PASSO['mae'])", BASE).strip() == "17 18 59 38 20 10 True True", m


def test_um_modulo_por_arquivo():
    saida = filho(
        "import sys,json,os; sys.path.insert(0,sys.argv[1]); import salas,estudio,gente,rosto,cartelas,render_,novo,voz,pecas,acervo as p; from comandos import acervo; p.todas(); pecas.todas(); estudio.sala('pixel')\n"
        "[acervo.modulo(d) for d in acervo.itens()]\n"
        "print(json.dumps([[n,os.path.normcase(os.path.abspath(m.__file__))] for n,m in {id(m):(n,m) for n,m in sys.modules.items() if getattr(m,'__file__',None)}.values()]))", BASE)
    aqui = os.path.normcase(str(BASE))
    arquivos = [a for _, a in json.loads(saida) if a.startswith(aqui)]
    assert len(arquivos) > 40 and len(arquivos) == len(set(arquivos)), sorted(a for a in arquivos if arquivos.count(a) > 1)


# cache: a base inteira, só o que o vídeo importou do acervo, e nunca um comando
MUDA = ("estudio.py", "motor/movimento_.py", "motor/atuacao_.py", "motor/letreiro_.py", "motor/legenda_.py", "motor/fonte.py", "motor/moveis.py", "gente/gente_poses.py", "gente/rosto_gente.py", "acervo/lugares/sala_pixel.py", "acervo/lugares/padaria.py",
        "acervo/objetos/padaria.py", "acervo/objetos/rede.py", "acervo/personagens/casa.py", "acervo/acoes/andar.py", "acervo/efeitos/clima.py")
NAO_MUDA = ("comandos/acervo.py", "comandos/folha.py", "comandos/novo.py", "comandos/voz.py", "motor/render_.py", "demo.py", "exemplo_ambiente.py", "acervo/lugares/galpao.py", "acervo/objetos/galpao.py", "acervo/efeitos/extras.py")


def test_cache_por_pasta(tmp_path):
    copia = tmp_path / "pixelstudio"
    shutil.copytree(BASE, copia, ignore=shutil.ignore_patterns("tests", "historias", "__pycache__", "*.md"))
    (tmp_path / "v").mkdir()
    (tmp_path / "v" / "video.py").write_text("from estudio import *\nfrom pecas import padaria\nv=Video('cafe')\nv.plano('padaria_pao',dur=.5)\nv.plano(dur=.5)\n", encoding="utf8")
    saida = filho(
        "import sys,json; sys.path.insert(0,sys.argv[1]); import estudio,render_; v=render_.carrega(sys.argv[2])\n"
        "def k(): render_._COD=v._K=None; return render_.chaves(v)\n"
        "antes=k(); R={}\n"
        "for f in sys.argv[3:]:\n"
        "    a=sys.argv[1]+'/'+f; b=open(a,'rb').read(); open(a,'ab').write(b'\\n# outro desenho\\n'); R[f]=[x!=y for x,y in zip(antes,k())]; open(a,'wb').write(b)\n"
        "assert k()==antes; print(json.dumps(R))", copia, tmp_path / "v" / "video.py", *MUDA, *NAO_MUDA)
    r = json.loads(saida)
    assert {f: r[f] for f in MUDA} == {f: [True, True] for f in MUDA}
    assert {f: r[f] for f in NAO_MUDA} == {f: [False, False] for f in NAO_MUDA}


def test_chave_de_funcao_que_usa_modulo_e_numpy(tmp_path):
    """`ob.flor()` e `np` na mesma função: a chave não percorre o numpy (que quebrava com AttributeError) e ainda vê a flor mudar, também por um módulo no meio."""
    (tmp_path / "desenhos.py").write_text("import numpy as np\nTAM=3\ndef flor(): return np.zeros(TAM)\n", encoding="utf8")
    (tmp_path / "ob.py").write_text("import numpy as np\nimport desenhos\ndef caule(): return np.ones(2)\n", encoding="utf8")
    (tmp_path / "video.py").write_text(
        "from estudio import *\nimport numpy as np, ob\ndef f(t): return np.zeros((4,4,3))+ob.caule().sum()+ob.desenhos.flor().sum(),np.ones((4,4),bool)\n"
        "v=Video('cafe')\nv.plano('pixel',dur=.5,sobre=[Sobre(f)])\nv.plano(dur=.5)\n", encoding="utf8")
    fala = "import sys; sys.path.insert(0,sys.argv[1]); import estudio,render_; print(*[k if isinstance(k,str) else k.hex() for k in render_.chaves(render_.carrega(sys.argv[2]))])"
    chaves = []
    for tam in ("3", "3", "4"):
        (tmp_path / "desenhos.py").write_text(f"import numpy as np\nTAM={tam}\ndef flor(): return np.zeros(TAM)\n", encoding="utf8")
        chaves.append(filho(fala, BASE, tmp_path / "video.py").split())
    assert chaves[0] == chaves[1]
    assert [a != b for a, b in zip(chaves[1], chaves[2])] == [True, False]


# citações -------------------------------------------------------------------------------------------------------------------
def test_comandos_citados_existem():
    """Todo caminho `pixelstudio/x.py` escrito no README, nos modelos, nos próprios comandos e na Skill."""
    raiz = BASE.parent
    textos = [*BASE.glob("*.md"), *(BASE / "modelos").glob("*.*"), *(BASE / "comandos").glob("*.py"), *(raiz / "skills" / "clipforge-story-animation").rglob("*.md")]
    for t in textos:
        for a in re.findall(r"pixelstudio/([\w/]+\.(?:py|md))", t.read_text(encoding="utf8")):
            assert (BASE / a).exists(), f"{t.name}: pixelstudio/{a}"
        for a in re.findall(r"(?<![\w/])((?:comandos|motor|gente|acervo|modelos)/[\w/]*\.(?:py|md))", t.read_text(encoding="utf8")):
            assert (BASE / a).exists(), f"{t.name}: {a}"
