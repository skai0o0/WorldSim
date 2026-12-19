"""Small personal episode index. Cue aliases aid search, never establish a fact."""

import re
import unicodedata
from dataclasses import dataclass


def terms(text: str) -> str:
    value = unicodedata.normalize("NFC", text).casefold()
    return " " + " ".join(re.findall(r"\w+", value)) + " "


@dataclass(frozen=True)
class Episode:
    key: str
    owner: str
    source: str
    observed_at: int
    cues: frozenset[str]
    anchors: tuple[frozenset[str], ...] = ()
    contact: str | None = None
    private: bool = False
    minimum: int = 1

    def disclosable(self, listeners: set[str]) -> bool:
        return not self.private or (
            self.contact is not None and listeners == {self.contact}
        )


@dataclass(frozen=True)
class Recall:
    signals: tuple[str, ...]
    matches: tuple[Episode, ...]

    @property
    def keys(self):
        return [item.key for item in self.matches]


class MemoryIndex:
    """Partition before matching. The caller supplies only a *recognized* contact."""

    def __init__(self, episodes, vocabulary):
        self.by_owner = {}
        for item in episodes:
            self.by_owner.setdefault(item.owner, []).append(item)
        self.vocabulary = {
            concept: tuple(terms(alias) for alias in aliases)
            for concept, aliases in vocabulary.items()
        }

    def extract(self, heard):
        text = terms(heard)
        return {
            key
            for key, aliases in self.vocabulary.items()
            if any(alias in text for alias in aliases)
        }

    def retrieve(self, owner, now, heard, *, recognized=None, context=()):
        signals = self.extract(heard) | set(context)
        ranked = []
        for episode in self.by_owner.get(owner, ()):
            if episode.observed_at > now:
                continue
            if episode.contact is not None and episode.contact != recognized:
                continue
            overlap = len(episode.cues & signals)
            if overlap < episode.minimum:
                continue
            if episode.anchors and not any(a <= signals for a in episode.anchors):
                continue
            ranked.append(((-overlap, -episode.observed_at, episode.key), episode))
        ranked.sort(key=lambda pair: pair[0])
        return Recall(tuple(sorted(signals)), tuple(e for _, e in ranked[:3]))
