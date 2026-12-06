"""
ebook_fix.wordlist

The English word list (SCOWL, levels up to 70, American and British
spellings; its notice is in data/words_en_copyright.txt). It is read once,
the first time something asks, and answers "is this a word?" without
searching through the file.
"""

from __future__ import annotations

import gzip
from functools import lru_cache
from pathlib import Path

_PATH = Path(__file__).with_name("data") / "words_en.txt.gz"


@lru_cache(maxsize=1)
def english_words() -> frozenset:
    with gzip.open(_PATH, "rt", encoding="utf-8") as handle:
        return frozenset(handle.read().split())


def is_word(word: str) -> bool:
    return word.lower().replace("’", "'") in english_words()
