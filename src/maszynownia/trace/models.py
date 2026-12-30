"""Is the reviewer's model the author's, however its name is written (ADR 0021)?

There is no list of models: a name is split into words and a version. The first word (the brand, as in `claude-opus`)
tells nothing when another one follows, so what counts is the other words and the version. In doubt the answer is yes:
the reviewer is asked to write the whole name.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_SPLIT = re.compile(r"[^\w.:/@\-\u2010-\u2015\u2212]+")
_DATE = re.compile(r"(?<!\d)20\d\d[-.]?\d\d[-.]?\d\d(?!\d)")
_SIZE = re.compile(r"(?<![a-z\d])\d+[kmb](?![a-z\d])")  # a context or model size: 1m, 32k, 32b
_VENDOR = re.compile(r"^(?:[a-z]+\.)+(?=[a-z])")  # us.anthropic.<model>
_TOKEN = re.compile(r"[^\W\d_]+|\d+")

SAME, UNCLEAR = "same", "unclear"


@dataclass(frozen=True)
class _Name:
    words: tuple[str, ...]
    version: str  # the first run of numbers, joined: 5.5, 5-5 and 55 are one version

    @property
    def line(self) -> set[str]:
        return set(self.words[1:] or self.words)


def _normal(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(char for char in text if unicodedata.category(char) != "Cf").lower()


def _parse(part: str) -> _Name:
    part = _VENDOR.sub("", _SIZE.sub("", _DATE.sub("", part)))
    words: list[str] = []
    runs: list[list[str]] = []
    after_number = False
    for token in _TOKEN.findall(part):
        if token.isdigit():
            if not after_number:
                runs.append([])
            runs[-1].append(token)
        elif len(token) > 1:
            words.append(token)
        after_number = token.isdigit()
    run = runs[0] if runs else []
    while len(run) > 1 and not run[-1].strip("0"):
        run.pop()  # 5.0 is 5
    return _Name(tuple(words), "".join(run))


def _names(text: str) -> list[_Name]:
    """Every part of every word of the text; what stands around `/` too, so a suffix cannot hide the model."""
    parts = [part for word in _SPLIT.split(_normal(text)) for part in word.split("/")]
    return [name for name in map(_parse, parts) if name.words]


def _same(author: _Name, other: _Name) -> bool:
    if author.version and other.version and author.version != other.version:
        return False
    return bool(author.line & set(other.words))


def _mixed(word: str) -> bool:
    """Latin and other letters in one word: a look-alike letter would make the name differ."""
    latin = {unicodedata.name(char, "").startswith("LATIN") for char in word if char.isalpha()}
    return len(latin) > 1


def _exactly(author: _Name, other: _Name) -> bool:
    """Both names have the same version, so nothing is left to guess."""
    return bool(author.version) and other.version == author.version


def names_model(text: str, author: str) -> str | None:
    """Does `text` (who accepts) name the model `author` (`<provider>/<model>`)?

    `SAME` when it does, `UNCLEAR` when the name is too vague to tell, None when it names nobody or another model.
    """
    if any(_mixed(word) for word in _normal(text).split()):
        return UNCLEAR
    own, others = _parse(_normal(author).rpartition("/")[2]), _names(text)
    # Next to the author's line of models: only her brand, `claude-5-5` or a bare `claude`.
    brand = [other for other in others if set(other.words) <= set(own.words)]
    alike = [other for other in others if _same(own, other)]
    if any(_exactly(own, other) for other in alike + brand):
        return SAME
    if alike or (any(not other.version for other in brand) and not any(other.version for other in others)):
        return UNCLEAR
    return None
