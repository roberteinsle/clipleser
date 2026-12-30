"""Titles and tags, derived from description and spoken text with plain word lists.

The derived tags are not stored: better word lists apply to the whole archive after the next start.
"""

import re

MAX_TOPICS = 2
MAX_HASHTAGS = 5
MAX_OWN_TAGS = 20
MAX_TAG_CHARS = 40
MAX_TITLE_CHARS = 90
# One mention in the description is enough, a word in the spoken text needs a second one.
DESCRIPTION_WEIGHT = 2
MIN_SCORE = 2

# Beginnings of words, German and English. A trailing "." means the word has to end there.
TOPICS: dict[str, str] = {
    "Essen & Trinken": "rezept recipe koch. kochen kocht gekocht cook back. backen bäck gebacken "
    "bake baking sauerteig brot. teig. zutat ingredient essen. food steak fleisch pizza pasta "
    "nudel kuchen cake salat gemüse soße sauce restaurant gastro küchen kaffee coffee wein. bier. "
    "lecker delicious airfryer ofen. grill dessert frühstück breakfast snack",
    "Garten": "garten gärt garden pflanz plant. plants. beet. beete. hochbeet blume blüh flower "
    "rasen. rasenm unkraut kompost dünge saatgut aussaat balkon terrasse hecke zaun. gartenzaun "
    "gewächshaus tomaten strauch",
    "Tiere": "tier. tiere. tieren. tierarzt haustier animal pets. hund. hunde hündin dog. dogs. "
    "puppy welpe katze kater. cat. cats. kitten vogel vögel bird pferd. pferde horse. meise "
    "hamster kaninchen aquarium",
    "Heimwerken": "diy. heimwerk handwerk werkzeug bohr schraub säge. sägen holz. holzwand "
    "holzbau hammer. dübel renovier baumarkt lackier streichen. fliesen. tapete möbelbau "
    "woodwork tools. drill löten 3ddruck 3dprint",
    "Haushalt": "haushalt putz reinig clean. cleaning cleanin wäsche waschmaschine staubsaug "
    "ordnung. aufräum flecken. lifehack hausmittel organizing organisier spülmaschine",
    "KI": "ki. künstliche. ai. aitools artificial chatgpt openai claude. claudeai anthropic "
    "gemini. copilot llm. llms. midjourney prompt neuronal machinelearning",
    "Programmieren": "programmier. programmieren programmierung programming coding coder. code. "
    "codes. entwickler developer github gitlab python javascript typescript laravel php. rust. "
    "vscode framework frontend backend opensource softwareentwick api. apis. sql. algorithm",
    "IT & Server": "docker server. servers. homelab selfhost linux ubuntu proxmox kubernetes "
    "netzwerk router. switch. vpn. nas. synology coolify cloudflare firewall windows. sysadmin "
    "raspberry backup dns. terminal. cybersec itsicherheit passwort password",
    "Technik": "technik. gadget smartphone handy. iphone android. laptop kamera. camera wlan. "
    "wifi. bluetooth akku. smarthome drohne. drone. kopfhörer headphone tech. technology "
    "technologie elektronik app. apps. homeassistant sensor",
    "Büro & Software": "excel. powerpoint outlook. microsoft notion. word. pdf. tabelle. "
    "spreadsheet produktiv productiv office. büro. teams. shortcut tastenkürzel",
    "Geld & Beruf": "geld. finanz finance money. aktie. aktien. etf. etfs. invest sparen. steuer. "
    "steuern. steuererklärung kredit gehalt. bewerbung karriere career job. jobs. business "
    "startup marketing selbstständig rente. budget",
    "Gesundheit & Fitness": "gesund health fitness workout training. trainier gym. muskel muscle "
    "abnehmen. ernährung protein yoga. dehn. dehnen. dehnung rücken. schlaf. arzt. ärzt doctor. "
    "vitamin medizin joggen. laufen. calisthenics",
    "Feuerwehr & Notfall": "feuerwehr firefight firefighter firedepartment löschfahrzeug "
    "löschzug rettungsdienst notarzt notruf ersthelfer erstehilfe brandschutz atemschutz "
    "drehleiter einsatzkräfte katastrophenschutz thw. rauchmelder",
    "Reisen": "reise. reisen. reisetipp urlaub travel vacation hotel. flug. flüge. flight. "
    "flughafen airport strand. beach. camping wohnmobil vanlife kreuzfahrt roadtrip "
    "sehenswürdigkeit airbnb",
    "Familie & Kinder": "familie family kinder. kindern. kind. kids. baby. babys. eltern. papa. "
    "mama. schwanger kita. kindergarten parenting montessori spielzeug",
    "Lernen": "lernen. lerntipp schule. schüler school. studium. student. studenten. students. "
    "studieren. uni. prüfung mathe vokabel nachhilfe learning. zertifikat certification "
    "klausur abitur",
    "Auto & Verkehr": "auto. autos. autofahr car. cars. fahrzeug. fahrzeuge. motorrad motorcycle "
    "führerschein elektroauto tesla. bmw. audi. mercedes. volkswagen reifen. motor. werkstatt. "
    "tuning. fahrrad ebike. wallbox",
    "Mode & Beauty": "mode. fashion outfit. outfits. makeup beauty skincare hautpflege frisur "
    "haare. hair. hairstyle nägel. nails. parfum parfüm brille. brillen. schmuck sneaker kleid.",
    "Spiele": "gaming gamer. minecraft fortnite roblox playstation xbox. nintendo videospiel "
    "zocken. steamdeck brettspiel boardgame lego. pokemon speedrun",
    "Sport": "fußball. fussball bundesliga football. soccer basketball tennis. handball "
    "olympia formel1 championsleague schwimmen. marathon. skifahren. snowboard",
    "Musik": "musik. music. song. songs. gitarre guitar. klavier piano. konzert concert. "
    "singen. sänger singer. album. playlist schlagzeug spotify",
    "Humor": "lustig witzig funny comedy humor. meme. memes. sketch prank. witz. witze. satire",
    "Wissen & Nachrichten": "wissenschaft science. geschichte. history. physik physics chemie. "
    "weltall astronomie nasa. dokumentation politik politics nachrichten news. wahl. "
    "bundestag psychologie psychology funfact",
}

# Hashtags that say something about reach, not about the video.
NOISE = re.compile(
    r"f+y+p+\w*|fy|fyi|fypシ\w*|foryou\w*|foru\w*|fürdich\w*|fuerdich\w*|dubistviral|viral\w*|"
    r"goviral|trend\w*|tiktok\w*|parati\w*|pourtoi\w*|xyzbca|xyz|explore\w*|reels?|shorts?|capcut|"
    r"follow\w*|like\w*|learnontiktok|lernenmittiktok|deutschland|germany|deutsch|german|"
    r"ad|ads|anzeige|werbung|sponsored|video|videos|creator\w*|duet|stitch|page|\d+"
)
_HASHTAG = re.compile(r"#(\w{2,40})")
_MENTION = re.compile(r"@[\w.]+")
_SENTENCE = re.compile(r".{15,}?[.!?…](?=\s)")


def clean_tag(text: str) -> str:
    """Take a tag as typed: with or without #, with any spaces."""
    return " ".join(text.replace("#", " ").split())


def _word_list(words: str) -> tuple[re.Pattern[str], re.Pattern[str]]:
    parts = words.split()
    alternatives = "|".join(
        re.escape(word[:-1]) + r"\b" if word.endswith(".") else re.escape(word)
        # Longest first, so that a longer word is not counted as its own beginning.
        for word in sorted(parts, key=len, reverse=True)
    )
    # Hashtags are often compounds (#solarvogelhaus), so longer words count anywhere in them.
    inside = "|".join(re.escape(word.rstrip(".")) for word in parts if len(word.rstrip(".")) >= 5)
    return re.compile(rf"\b(?:{alternatives})"), re.compile(inside)


_PATTERNS = {topic: _word_list(words) for topic, words in TOPICS.items()}


def make_title(description: str, uploader: str | None) -> str:
    """Most platforms have no titles, so the first sentence of the description becomes one."""
    for line in description.splitlines():
        # Hashtags at the end are left out, in the middle of a sentence they are words.
        text = re.sub(r"(?:\s*[#@][\w.]+)+\s*$", "", line).replace("#", "").strip()
        if not re.search(r"\w", text):
            continue
        if match := _SENTENCE.match(text):
            text = match[0]
        if len(text) > MAX_TITLE_CHARS:
            text = text[:MAX_TITLE_CHARS].rsplit(" ", 1)[0].rstrip(" ,;:-–") + " …"
        return text
    return f"Video von {uploader}" if uploader else "Video ohne Beschreibung"


def find_topics(description: str, spoken: str) -> list[str]:
    hashtags = " ".join(_HASHTAG.findall(description.lower()))
    plain = _MENTION.sub(" ", description.lower())
    spoken = spoken.lower()
    scores = {}
    for topic, (words, inside) in _PATTERNS.items():
        described = set(words.findall(plain)) | set(inside.findall(hashtags))
        said = set(words.findall(spoken)) - described
        score = DESCRIPTION_WEIGHT * len(described) + len(said)
        if score >= MIN_SCORE:
            scores[topic] = score
    ranked = sorted(scores, key=lambda topic: -scores[topic])
    # A weak second topic next to a strong one is mostly a coincidence.
    return [t for t in ranked[:MAX_TOPICS] if scores[t] * 3 >= scores[ranked[0]]]


def find_hashtags(description: str) -> list[str]:
    found = dict.fromkeys(_HASHTAG.findall(description.lower()))
    known = {topic.lower() for topic in TOPICS}
    return [tag for tag in found if not NOISE.fullmatch(tag) and tag not in known][:MAX_HASHTAGS]
