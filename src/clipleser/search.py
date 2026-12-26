"""Full-text search over the archive, in memory and without any service.

Every word of the query has to occur. Endings, umlauts and parts of compounds do not matter, and
a word that occurs nowhere is taken as a typing error.
"""

import math
import re
import threading
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

MAX_QUERY_CHARS = 200
MAX_TERMS = 12
MAX_SNIPPETS = 2
SNIPPET_CHARS = 140

# How much a word counts, depending on where it is found.
WEIGHTS = {"title": 4.0, "tags": 4.0, "account": 3.0, "description": 2.0, "spoken": 1.0}

_WORD = re.compile(r"[^\W_]+")
_QUOTED = re.compile(r'["„“”]([^"„“”]+)["“”]')
_ENDINGS = ("chen", "ern", "er", "en", "es", "em", "e", "n", "s")
# Left out of a query, unless it has nothing else. In the folded spelling.
_FILLERS = frozenset(
    re.findall(
        r"\w+",
        "der die das den dem des ein eine einen einem einer eines und oder in im am an auf aus mit "
        "von vom zu zum zur fur bei ist sind war wie was wo wer ich du er sie es man wir ihr sich "
        "nicht video videos the a an and or of to in on for with is are how what i you it",
    )
)

Part = tuple[str, bool]


def fold(word: str) -> str:
    """One spelling for Vögel, VOGEL and Voegel."""
    plain = unicodedata.normalize("NFKD", word.casefold())
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    return plain.replace("ae", "a").replace("oe", "o").replace("ue", "u")


def words(text: str) -> list[str]:
    return [fold(word) for word in _WORD.findall(unicodedata.normalize("NFC", text))]


def stem(word: str) -> str:
    """Cut off a German ending. Rough, but the same for texts and queries."""
    for ending in _ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= (5 if ending == "chen" else 4):
            return word[: -len(ending)]
    return word


def distance(a: str, b: str, limit: int) -> int:
    """Typing errors between two words, swapped letters count once. Stops above the limit."""
    before, previous = [], list(range(len(b) + 1))
    for i, char in enumerate(a, 1):
        current = [i]
        for j, other in enumerate(b, 1):
            cost = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (char != other))
            if i > 1 and j > 1 and char == b[j - 2] and a[i - 2] == other:
                cost = min(cost, before[j - 2] + 1)
            current.append(cost)
        if min(current) > limit:
            return limit + 1
        before, previous = previous, current
    return previous[-1]


@dataclass(frozen=True)
class Document:
    description: str
    segments: list[dict]
    counts: dict[str, Counter[str]]
    # The folded words of each field in their order, for quoted phrases.
    texts: list[str]


@dataclass(frozen=True)
class Snippet:
    """A place that matches. Without a second it is from the description."""

    parts: list[Part]
    second: float | None = None
    segment: int | None = None


@dataclass(frozen=True)
class Result:
    """What a query found: the videos with their score, and the words to highlight."""

    scores: dict[str, float] = field(default_factory=dict)
    # False: no video has all the words, these have at least some of them.
    complete: bool = True
    terms: list[frozenset[str]] = field(default_factory=list)

    def is_hit(self, word: str) -> bool:
        folded = fold(word)
        return any(folded in term for term in self.terms)

    def mark(self, text: str) -> list[Part]:
        """Split a text into parts, and tell which of them are found words."""
        if not self.terms:
            return [(text, False)]
        parts, end = [], 0
        for match in _WORD.finditer(text):
            if self.is_hit(match[0]):
                parts += [(text[end : match.start()], False), (match[0], True)]
                end = match.end()
        return [part for part in [*parts, (text[end:], False)] if part[0]]


class Index:
    def __init__(self) -> None:
        self._documents: dict[str, Document] = {}
        self._vocabulary: dict[str, set[str]] = {}
        # Videos are added from the thread that processes them.
        self._lock = threading.Lock()

    def add(
        self,
        tiktok_id: str,
        title: str,
        description: str,
        account: str,
        tags: list[str],
        segments: list[dict],
    ) -> None:
        spoken = " ".join(segment["text"] for segment in segments)
        fields = {
            "title": words(title),
            "tags": words(" ".join(tags)),
            "account": words(f"{account} {tiktok_id}"),
            "description": words(description),
            "spoken": words(spoken),
        }
        document = Document(
            description=description,
            segments=segments,
            counts={name: Counter(found) for name, found in fields.items()},
            texts=[f" {' '.join(found)} " for found in fields.values()],
        )
        with self._lock:
            self._remove(tiktok_id)
            self._documents[tiktok_id] = document
            for word in set().union(*fields.values()):
                self._vocabulary.setdefault(word, set()).add(tiktok_id)

    def remove(self, tiktok_id: str) -> None:
        with self._lock:
            self._remove(tiktok_id)

    def _remove(self, tiktok_id: str) -> None:
        document = self._documents.pop(tiktok_id, None)
        if document is None:
            return
        for word in set().union(*document.counts.values()):
            self._vocabulary[word].discard(tiktok_id)
            if not self._vocabulary[word]:
                del self._vocabulary[word]

    def search(self, query: str) -> Result:
        query = query[:MAX_QUERY_CHARS]
        phrases = [found for part in _QUOTED.findall(query) if (found := words(part))]
        loose = list(dict.fromkeys(words(_QUOTED.sub(" ", query))))
        if not phrases:
            loose = [word for word in loose if word not in _FILLERS] or loose
        else:
            loose = [word for word in loose if word not in _FILLERS]
        loose = loose[:MAX_TERMS]
        if not loose and not phrases:
            return Result()

        with self._lock:
            # A term is a word of the query with all the words it stands for, and how well.
            terms = [self._matches(word) for word in loose]
            terms += [{word: 1.0} for word in dict.fromkeys(w for p in phrases for w in p)]
            wanted = [f" {' '.join(phrase)} " for phrase in phrases]
            found = [
                set().union(*(self._vocabulary.get(word, ()) for word in term)) for term in terms
            ]
            candidates = {
                tiktok_id
                for tiktok_id in set().union(*found)
                if all(
                    any(phrase in text for text in self._documents[tiktok_id].texts)
                    for phrase in wanted
                )
            }
            full = {i for i in candidates if all(i in ids for ids in found)}
            scores = {
                tiktok_id: self._score(self._documents[tiktok_id], terms, found, loose)
                for tiktok_id in full or candidates
            }
        return Result(scores, bool(full) or not candidates, [frozenset(term) for term in terms])

    def _matches(self, term: str) -> dict[str, float]:
        """The words of the archive that a word of the query stands for."""
        if len(term) < 3:
            if term in self._vocabulary:
                return {term: 1.0}
            # "KI" does not mean "Kinder", but the first letters of a word may find something.
            return {w: 0.5 for w in self._vocabulary if len(term) > 1 and w.startswith(term)}
        base = stem(term)
        matches = {}
        for word in self._vocabulary:
            if word == term:
                matches[word] = 1.0
            elif word.startswith(base):
                same = stem(word) == base
                matches[word] = 0.9 if same else 0.7 if word.startswith(term) else 0.6
            elif len(base) >= 4 and base in word:
                matches[word] = 0.5
        if matches or len(term) < 4 or term.isdigit():
            return matches
        limit = 1 if len(term) < 8 else 2
        letters = set(base)
        close = {}
        for word in self._vocabulary:
            if len(letters.difference(word)) > limit:
                continue
            # Also compared without endings, so that "vogelhuas" finds "Vogelhäuschen".
            pairs = ((term, word), (base, stem(word)))
            errors = min(
                (distance(a, b, limit) for a, b in pairs if abs(len(a) - len(b)) <= limit),
                default=limit + 1,
            )
            if errors <= limit:
                close[word] = errors
        # Only the closest ones, otherwise a typing error finds half the archive.
        best = min(close.values(), default=0)
        return {word: 0.4 for word, found in close.items() if found == best}

    def _score(
        self,
        document: Document,
        terms: list[dict[str, float]],
        found: list[set[str]],
        loose: list[str],
    ) -> float:
        total, matched = 0.0, 0
        for term, ids in zip(terms, found, strict=True):
            score = 0.0
            for name, weight in WEIGHTS.items():
                counts = document.counts[name]
                hits = [(term[word], count) for word, count in counts.items() if word in term]
                if hits:
                    quality = max(quality for quality, _ in hits)
                    # The tenth mention says little more than the third.
                    score += weight * quality * (1 + math.log(sum(count for _, count in hits)))
            matched += score > 0
            # Rare words say more than those in every video.
            total += score * math.log(1 + len(self._documents) / max(len(ids), 1))
        if len(loose) > 1 and any(f" {' '.join(loose)} " in text for text in document.texts):
            total *= 1.5
        return total * matched / len(terms)

    def snippets(self, tiktok_id: str, result: Result) -> list[Snippet]:
        """The places that show best why a video was found."""
        document = self._documents.get(tiktok_id)
        if document is None:
            return []
        rated = []
        for number, segment in enumerate(document.segments):
            present = set(words(segment["text"]))
            count = sum(not present.isdisjoint(term) for term in result.terms)
            if count:
                rated.append((-count, number))
        if rated:
            return [
                Snippet(
                    _shorten(result.mark(document.segments[number]["text"])),
                    document.segments[number]["second"],
                    number,
                )
                for number in sorted(number for _, number in sorted(rated)[:MAX_SNIPPETS])
            ]
        parts = result.mark(" ".join(document.description.split()))
        return [Snippet(_shorten(parts))] if any(hit for _, hit in parts) else []


def _shorten(parts: list[Part]) -> list[Part]:
    """Cut a long text so that its first found word stays in sight."""
    first = next((i for i, (_, hit) in enumerate(parts) if hit), 0)
    lead = "".join(text for text, _ in parts[:first])
    if len(lead) > SNIPPET_CHARS // 3:
        lead = "… " + lead[-SNIPPET_CHARS // 3 :].split(" ", 1)[-1]
    short, left = [(lead, False)] if lead else [], SNIPPET_CHARS - len(lead)
    for text, hit in parts[first:]:
        if len(text) > left:
            short.append((text if hit else text[:left].rsplit(" ", 1)[0] + " …", hit))
            break
        short.append((text, hit))
        left -= len(text)
    return short
