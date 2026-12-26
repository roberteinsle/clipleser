import pytest
from test_pages import DETAIL, FORM, TIKTOK_ID, open_web, page, store  # noqa: F401

from clipleser.search import SNIPPET_CHARS, Index, distance


def build(**videos):
    """Videos by name: a description, or description and spoken segments."""
    index = Index()
    for name, content in videos.items():
        description, *spoken = [content] if isinstance(content, str) else content
        segments = [{"second": 5.0 * i, "text": text} for i, text in enumerate(spoken)]
        index.add(name, description[:40], description, "erika", [], segments)
    return index


def found(index, query):
    scores = index.search(query).scores
    return sorted(scores, key=lambda name: -scores[name])


@pytest.mark.parametrize(
    "query",
    ["Vogelhäuschen", "vogelhaus", "VOGELHÄUSER", "Vogelhaeuser", "Vogelhauser", "häuschen"]
    + [
        "Vogel",
        "vogelhuas",
        "Vogelhäschen",
        "ein Vogelhaus aus Holz",
        '"aus altem Holz"',
        "@erika",
    ],
)
def test_finds_despite_endings_umlauts_parts_and_typing_errors(query):
    index = build(bird="Ein Vogelhäuschen aus altem Holz bauen", other=("Brot", "Der Teig ruht"))

    result = index.search(query)
    assert "bird" in result.scores
    assert query == "@erika" or "other" not in result.scores


def test_all_words_have_to_occur_but_in_any_field():
    index = build(a=("Brot backen", "Mit Sauerteig"), b="Brot schneiden", c="Sauerteig füttern")

    assert found(index, "sauerteig brot") == ["a"]
    assert index.search("sauerteig brot").complete

    partly = index.search("brot schneiden sauerteig")
    assert not partly.complete
    assert set(partly.scores) == {"a", "b", "c"}


def test_best_result_comes_first():
    index = build(
        spoken=("Mein Tag", "Der Garten ist schön"),
        title="Garten im Winter",
        part="Gartenzaun streichen",
    )
    assert found(index, "garten")[0] == "title"
    assert set(found(index, "garten")) == {"title", "spoken", "part"}


def test_quotes_need_the_exact_wording():
    index = build(a="Docker auf dem Server", b="Der Server braucht Docker")

    assert found(index, '"Docker auf dem Server"') == ["a"]
    assert found(index, "„server braucht“ docker") == ["b"]
    assert found(index, '"Server Docker"') == []


def test_short_words_stay_exact():
    index = build(ai="KI im Alltag", kids="Kinder im Alltag")

    assert found(index, "KI") == ["ai"]
    # Nothing is called "al", so it is the beginning of a word that is still being typed.
    assert set(found(index, "al")) == {"ai", "kids"}


@pytest.mark.parametrize(
    "query", ["", " ", "!?", '""', "#", "gibtesnicht", "\\", "(", "%", "' OR 1=1"]
)
def test_odd_queries_find_nothing(query):
    assert found(build(a="Brot backen"), query) == []


def test_removed_and_changed_videos():
    index = build(a="Brot", b="Brot")
    index.remove("a")
    index.remove("unknown")
    index.add("b", "Kuchen", "Kuchen", "", ["Backideen"], [])

    assert found(index, "brot") == []
    assert found(index, "backideen") == ["b"]


def test_snippets_show_the_place():
    index = build(a=("Tipps", "Hallo zusammen", "Nimm Schrauben", "Holz und Schrauben", "Tschüss"))
    result = index.search("holz schrauben")
    snippets = index.snippets("a", result)

    assert [(s.second, s.segment) for s in snippets] == [(5.0, 1), (10.0, 2)]
    assert snippets[1].parts == [("Holz", True), (" und ", False), ("Schrauben", True)]


def test_long_description_is_cut_around_the_word():
    index = build(a="Wort " * 100 + "Dübel " + "danach " * 100)
    [snippet] = index.snippets("a", index.search("dübel"))

    assert ("Dübel", True) in snippet.parts
    assert snippet.second is None
    assert len("".join(text for text, _ in snippet.parts)) <= SNIPPET_CHARS + 10


def test_marking_keeps_the_text():
    text = "  Vögel & Vögelchen,\nfüttern! "
    marked = build(a=text).search("vögel").mark(text)

    assert "".join(part for part, _ in marked) == text
    assert [part for part, hit in marked if hit] == ["Vögel", "Vögelchen"]


def test_distance():
    assert distance("hund", "hund", 2) == 0
    assert distance("hnud", "hund", 1) == 1
    assert distance("garten", "karte", 2) == 2
    assert distance("garten", "server", 2) == 3


def test_search_page(open_web, settings):  # noqa: F811
    store(settings, TIKTOK_ID, "Vögel füttern #vogelhaus", spoken="Das <b>Futter</b> ist wichtig")
    store(settings, "11111", "Brot backen #rezept", spoken="Mit Futter für Hefe", added=2)
    web = open_web()

    text = page(web, "/status?suche=futter+wichtig")
    assert "1 Treffer" in text
    assert f'href="{DETAIL}?suche=futter+wichtig#text-0"' in text
    assert "&lt;b&gt;<mark>Futter</mark>&lt;/b&gt;" in text
    assert 'id="text-0"' in text
    assert "2 Treffer" in page(web, "/status?suche=futter")
    assert "1 Treffer in Tiere" in page(web, "/status?suche=futter&tag=Tiere")
    assert "Diese passen teilweise" in page(web, "/status?suche=futter+hefe+vogelhaus")
    newest = page(web, "/status?suche=futter&sortierung=aelteste").split('<ul class="entries">')[1]
    assert newest.index("füttern") < newest.index("Brot")

    text = page(web, "/status?suche=<script>x")
    assert "Nichts gefunden für „&lt;script&gt;x“" in text
    assert "Brot" not in text.split('id="list"')[1]


def test_search_follows_changes(open_web, settings):  # noqa: F811
    store(settings, TIKTOK_ID, "Vögel füttern")
    web = open_web()
    web.post(DETAIL + "/tags", data={"tag": "Geschenkidee"}, headers=FORM)
    assert "1 Treffer" in page(web, "/status?suche=geschenk")

    web.post(DETAIL + "/loeschen", headers=FORM)
    assert "Nichts gefunden" in page(web, "/status?suche=geschenk")
