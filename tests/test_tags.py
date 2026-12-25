import pytest

from clipleser.tags import find_hashtags, find_topics, make_title


@pytest.mark.parametrize(
    ("description", "title"),
    [
        ("Vögel füttern! So geht es. #vogelhaus @erika", "Vögel füttern! So geht es."),
        ("Sauerteig ansetzen ohne Stress. Mit zwei Zutaten.", "Sauerteig ansetzen ohne Stress."),
        ("#fyp #viral\nDrei #Excel Tricks\nMehr im Profil", "Drei Excel Tricks"),
        ("#fyp", "Video von erika"),
        ("", "Video von erika"),
    ],
)
def test_title(description, title):
    assert make_title(description, "erika") == title


def test_long_title_ends_at_a_word():
    title = make_title("Wort " * 50, None)

    assert title.endswith("Wort …")
    assert len(title) <= 92
    assert make_title("", None) == "Video ohne Beschreibung"


@pytest.mark.parametrize(
    ("description", "spoken", "topics"),
    [
        ("Vögel füttern #solarvogelhaus", "Kamera, WLAN und App", ["Tiere", "Technik"]),
        ("Ist das tiefgekühlt? #food #steak", "das Fleisch schmeckt", ["Essen & Trinken"]),
        ("VS Code rebuilt in Rust #opensource", "extensions", ["Programmieren"]),
        # One word in passing is no topic, two are.
        ("Schönen Tag", "ich war im Garten", []),
        ("Schönen Tag", "im Garten blühen die Blumen", ["Garten"]),
        # Not every "ki" and "auto" is one.
        ("Kinoabend und Skizzen, Autor gesucht", "", []),
        ("Danke @gartenfreund", "", []),
        ("", "", []),
    ],
)
def test_topics(description, spoken, topics):
    assert find_topics(description, spoken) == topics


def test_hashtags_without_noise():
    description = (
        "#fyp #Viral #fürdich #Steak #steak #garten #tiktokgermany #2026 #a1 #b1 #c1 #d1 #e1"
    )

    # "garten" is already a topic.
    assert find_hashtags(description) == ["steak", "a1", "b1", "c1", "d1"]
