import pytest

from library.contract import item
from library.search import newest, search, stem


def ids(cards):
    return [c["id"].split("/", 1)[1] for c in cards]


CARDS = [
    item("a", "object", "balcao", "balcao", summary="balcão de atendimento"),
    item("b", "object", "bar_counter", "Bar counter"),
    item("b", "element", "data.counter-metric", "Número com unidade"),
    item("a", "action", "acenar", "acenar", summary="acena com a mão"),
    item("a", "action", "acender", "acender", summary="acende a luz"),
    item("a", "character", "padeira", "padeira", summary="dona de padaria"),
    item("a", "place", "padaria", "padaria", summary="sala com balcão e luz"),
    item("a", "object", "roteador", "roteador", summary="aparelho de Wi-Fi"),
    item("t", "track", "noite", "Noite, lo-fi"),
    item("t", "track", "festa", "Festa"),
]


@pytest.mark.parametrize("one, other", [("balcao", "balcoes"), ("cadeira", "cadeiras"), ("luz", "luzes"), ("cor", "cores"), ("papel", "papeis"),
                                        ("acena", "acenar"), ("acenando", "acenar"), ("calma", "calmo"), ("jardim", "jardins")])
def test_two_forms_of_a_word_share_the_stem(one, other):
    assert stem(one) == stem(other)


@pytest.mark.parametrize("text", ["balcão", "balcao", "BALCÕES", "o balcão"])
def test_accent_plural_and_small_words_do_not_matter(text):
    found, only = search(CARDS, text)
    assert ids(found) == ["object/balcao", "object/bar_counter", "place/padaria"] and only == ""     # the English code of an element is not translated


def test_every_word_counts_when_some_item_has_them_all():
    assert ids(search(CARDS, "balcão com luz")[0]) == ["place/padaria"]


def test_a_kind_is_also_a_word():
    assert ids(search(CARDS, "trilha")[0]) == ["track/festa", "track/noite"]
    assert ids(search(CARDS, "trilha calma")[0]) == ["track/noite"]


def test_without_an_item_with_every_word_the_word_that_says_more_decides():
    assert (ids(search(CARDS, "personagem que acena")[0]), search(CARDS, "personagem que acena")[1]) == (["action/acenar"], "acena")
    without_tracks = [c for c in CARDS if c["kind"] != "track"]
    assert search(without_tracks, "trilha calma") == ([], "")


def test_nothing_to_look_for_is_an_error_and_nothing_found_is_not():
    with pytest.raises(ValueError):
        search(CARDS, "de para com")
    assert search(CARDS, "helicóptero") == ([], "")


def test_only_the_last_version_shows_and_ten_comes_after_nine():
    cards = [item("a", "element", "caption", "x", version=v) for v in ("9", "10", "2")] + [item("a", "element", "chip", "x")]
    assert [c["id"] for c in newest(cards)] == ["a/element/caption@10", "a/element/chip"]


def test_the_portuguese_name_of_an_icon_finds_the_piece_before_the_scene_and_never_before_the_kind_asked():
    icons = [item("m", "template", "metric", "A cena", tags=["ship", "person"]), item("m", "element", "ghost-icon", "Ícone fantasma", tags=["ship", "person"]),
             item("m", "character", "padeira", "padeira")]
    assert ids(search(icons, "navio")[0]) == ["element/ghost-icon", "template/metric"]
    assert ids(search(icons, "pessoas")[0]) == ["character/padeira", "element/ghost-icon", "template/metric"]
