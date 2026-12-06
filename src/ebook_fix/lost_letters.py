"""
ebook_fix.lost_letters

Finds an "l" lost before a final "s", leaving a space behind: "hil s" for
"hills", "wal s" for "walls". Found in BrokenSentences.

One record per page of the pieces that qualify, kept by the analysis store.
A piece qualifies only when it ends in "l", is at least three letters, is
not a word on its own, and becomes a word in the English word list with
"ls" in place of the final "l". Whether the book is English, and whether the
piece is really a name, is decided by the repair, which sees the whole book.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ebook_fix.text_lines import hyphen_slots
from ebook_fix.wordlist import is_word

# Not after an apostrophe, period, ampersand or hyphen, and the "s" must
# stand alone ("s'il", "s-shaped" and "so" are not matches).
LOST_L = re.compile(r"(?<![\w'’.&-])([A-Za-z][a-z]+l) s(?![\w'’-])")


def repaired_word(piece: str):
    """The word `piece` + " s" should be, or None if it should be left."""
    if len(piece) < 3 or is_word(piece):
        return None
    word = piece + "ls"
    return word if is_word(word) else None


# A damaged book is one where every "ll" was turned into "l ": it has next to
# no word holding "ll" (ordinary English: about 2 words in 100) and many
# places where putting the "l" back makes a word out of a non-word.
WORD = re.compile(r"[A-Za-z]+")
MIN_WORDS = 1000
MAX_LL_SHARE = 0.002
MIN_EVIDENCE = 20

# A piece ending in "l", the space where the second "l" was, and what follows:
# more space (the "l" ended the word), then either letters or punctuation.
SPLIT = re.compile(
    r"(?<![\w'\u2019])([A-Za-z]+(?:['\u2019][A-Za-z]*)?l)(?<!\.l)(\s+)"
    r"(?=([a-z]*)([.,;:!?\u201d)\-\u2014])?)"
)


CONTRACTED = frozenset("i you we he she it they that there who what".split())


def damaged_fix(match):
    """(text to put in place of the piece and its space, rest word or "")
    for one SPLIT match in a damaged book, or None to leave it."""
    piece, space, rest, mark = match.group(1), match.group(2), match.group(3), match.group(4)
    longer = piece + "l"
    if piece.lower() == "il" and not match.group(3):
        return None  # French "il"
    if piece[-2:] in ("'l", "\u2019l"):
        # "I'l" is only ever "I'll" cut short.
        # "li'l" and "bar'l" are dialect, not a lost letter.
        if piece[:-2].lower() not in CONTRACTED and not piece[0].isupper():
            return None
        if mark and not rest:
            return longer
        return longer + (space[1:] if len(space) > 1 else space)
    # A capitalized piece may be a name ("Cal as", "Del !").
    name = piece[0].isupper()
    if len(space) > 1:
        # The "l" ended the word and the book's own space is still there.
        return (longer + space[1:]) if is_word(longer) else None
    if rest:
        # The "l" was inside the word. "a" and "I" can stand alone.
        if rest not in ("a", "i") and is_word(longer + rest) and not (
            name and len(rest) > 1 and is_word(rest)
        ):
            return longer
    elif mark and is_word(longer) and not name:
        return longer
    return None


def is_damaged(records) -> bool:
    words = sum(r.words for r in records)
    return (
        words >= MIN_WORDS
        and sum(r.ll_words for r in records) <= words * MAX_LL_SHARE
        and sum(r.evidence for r in records) >= MIN_EVIDENCE
    )


@dataclass
class PageLostLetters:
    href: str = ""
    loaded: bool = True
    pieces: tuple = ()          # lowercase pieces found on the page
    words: int = 0              # words on the page
    ll_words: int = 0           # words holding "ll"
    evidence: int = 0           # non-words that an "l" would turn into words


@dataclass
class BookLostLetters:
    chapters: list = field(default_factory=list)


def analyze_lost_letters_page(href, document) -> PageLostLetters:
    if document is None:
        return PageLostLetters(href=href, loaded=False)
    pieces = []
    words = ll_words = evidence = 0
    for _owner, _kind, text in hyphen_slots(document):
        for word in WORD.findall(text):
            words += 1
            ll_words += "ll" in word.lower()
        for match in SPLIT.finditer(text):
            piece, rest = match.group(1), match.group(3)
            if not is_word(piece) and (is_word(piece + "l") or (rest and is_word(piece + "l" + rest))):
                evidence += 1
        if " s" not in text:
            continue
        for match in LOST_L.finditer(text):
            if repaired_word(match.group(1)):
                pieces.append(match.group(1).lower())
    return PageLostLetters(
        href=href, pieces=tuple(pieces), words=words, ll_words=ll_words, evidence=evidence
    )


def analyze_book_lost_letters(book, cache=None) -> BookLostLetters:
    from ebook_fix.finding_cache import analyze_pages

    return analyze_pages(book, "lost_letters", analyze_lost_letters_page, BookLostLetters(), cache=cache)


def lost_letters_for(book, analysis=None) -> list:
    """The page records for `book` as it is now, in the order of
    `book.chapters`."""
    store = getattr(analysis, "store", None)
    if store is not None:
        return store.findings("lost_letters", book).chapters
    return analyze_book_lost_letters(book).chapters
