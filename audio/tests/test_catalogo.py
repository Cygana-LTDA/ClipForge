"""O catálogo de trilhas: o que a nota de licença diz de uma faixa."""
from audio.acervo import catalogo


def test_parse_note_origin_platforms_approval():
    lic = catalogo.parse_note('Faixa: "X", de Y\nLicença: Pixabay Content License\n')
    assert (lic["origin"], lic["platforms"], lic["approved"]) == ("licensed", None, None)
    gen = catalogo.parse_note('Faixa: "Tech Pulse 120 BPM (seed 1)", de ClipForge musicgen\n'
                        "Origem: gerada por código (ClipForge musicgen), uso livre em todas as plataformas e anúncios\n"
                        "Plataformas: instagram, facebook, tiktok, youtube, ads\nContent ID: sem registro\n"
                        "BPM: 120.0\nVirada: 5.000 s\nFinal: 26.000 s (cadência)\nAprovação: pendente (ouça)\n")
    assert gen["origin"] == "generated" and gen["platforms"] == ["instagram", "facebook", "tiktok", "youtube", "ads"]
    assert (gen["bpm"], gen["dropAt"], gen["outroAt"]) == (120.0, 5.0, 26.0)
    assert gen["approved"] is False and gen["contentIdFree"] is True and gen["sourceUrl"] is None
    ok = catalogo.parse_note("Origem: gerada por código\nAprovação: aprovada pelo usuário em 02/12/2026\n")
    assert ok["approved"] is True
