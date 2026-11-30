"""
ebook_fix.modules.opening_quote_repair

Puts back the opening quotation mark a conversion dropped from the first
paragraph of a chapter. Found in "Altered Carbon": Chapter Four opens with
`You seem ill at ease, Mr. Kovacs. Are you?”` and Chapter Twenty-One with
`You know anything about synamorphesterone?”`. Both have a closing curly
quote and no opening one, and the original MOBI already lacked it.

What this does, only in a book that uses curly quotes (at least 10 opening
and 10 closing ones):
- It looks only at the first paragraph after a chapter heading (blank gap
  paragraphs in between are skipped).
- The paragraph is fixed only when it starts with a letter, holds exactly
  one closing quote ” and no opening quote of any kind (“ ‘ or a straight
  ") and the closing quote ends the paragraph, right after . ? ! , or a
  dash or ellipsis. A chapter cannot open in the middle of a quotation, so
  the opening mark is certainly missing.
- “ is inserted at the very start of the paragraph's text. Nothing else
  changes, and the text of the page is checked to differ by exactly that
  one character.

Verse or quoted letters that open a chapter in italics with a closing mark
only at the end of a later paragraph are not touched, because the closing
quote must be in the first paragraph itself. Skipped on fixed-layout books.
A second run finds nothing left to fix.

Any paragraph (added 2026-11-30, from "Die Trying", where 381 paragraphs
end a quotation but never open one): a paragraph is also fixed anywhere in
the book when it starts with a capital letter or a digit and the first quote
mark in it is a closing one (curly: ” before any “; straight: right after
. ? ! , or a dash or ellipsis, then a space or the end). A quotation cannot
close in a paragraph that never opened it, so the opening mark was lost at
the start of the paragraph. Two kinds are told apart for the report: the
paragraph before has an unclosed opening quote (the speech simply goes on in
a new paragraph) or it does not (a line of dialogue lost its first quote).
A paragraph that starts with a lowercase letter is left alone, because it may
be a sentence that a stray line break cut off from the paragraph before.
The whole any-paragraph rule is skipped when the book has more of them than
30% of the paragraphs that do start with an opening quote, because that book
probably writes long quotations a different way.

After a speech tag (added 2026-11-30): in `"The last five frames," McGrath said.
That should just about cover it."` the second opening quote is missing as
well. When a paragraph (as it is after the fixes above) opens with a quote
mark, has exactly three quote marks (the opening one, a closing one followed by
a speech tag, and a closing one that ends the paragraph), the tag is one short
sentence of at most 8 words, and the speech after it starts with a capital
letter, the opening quote is added at the start of that speech.

Straight quotes (added 2026-11-30, from "Die Trying", where chapters 35 and 38
open with `I REFUSE TO BELIEVE IT," GENERAL GARBER SAID.`): in a book that
writes dialogue with straight quotes (at least 20 of them and fewer than 10
curly pairs), the first paragraph after a chapter heading is fixed when it
starts with a letter and its first quote mark is a closing one: it comes right
after . ? ! , or a dash or ellipsis and is followed by a space or the end of
the paragraph (an opening quote follows a space or the start). A straight " is
inserted at the very start. Text before the closing quote may still be missing
words (chapter 12 of the same book lost "WHAT THE"); only the quote is added.
"""
from __future__ import annotations

from ebook_fix.config import OpeningQuoteConfig
from ebook_fix.report import Report

MIN_CURLY = 10
MIN_STRAIGHT = 20
MAX_SHARE = 0.30
MIN_REAL_CONTINUATIONS = 5
REAL_TO_LOST = 3
SKIP_ANCESTORS = frozenset({"blockquote", "pre", "code", "li", "td", "th", "figcaption"})
MARKER_ATTR = "data-ebookfix-chapter"
_HEADINGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_BEFORE_CLOSE = set(".?!,…—–-")
_NBSP = "\xa0"


def _root(doc):
    return doc.getroot() if hasattr(doc, "getroot") else doc


def _local(el) -> str:
    tag = el.tag if isinstance(el.tag, str) else ""
    return tag.rsplit("}", 1)[-1].lower()


def _text(el) -> str:
    return "".join(el.itertext())


def _is_gap(el) -> bool:
    if "ebookfix-header-gap" in (el.get("class") or ""):
        return True
    return _local(el) in ("p", "div", "a", "span") and not _text(el).replace(_NBSP, "").strip() and len(el) == 0


def _first_paragraphs(root):
    """The first real paragraph after each chapter heading."""
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        if not (el.get(MARKER_ATTR) or _local(el) in _HEADINGS):
            continue
        nxt = el.getnext()
        while nxt is not None and (not isinstance(nxt.tag, str) or _is_gap(nxt)):
            nxt = nxt.getnext()
        if nxt is not None and _local(nxt) == "p" and not nxt.get(MARKER_ATTR):
            yield nxt


def _needs_quote(p, style: str = "curly") -> bool:
    text = _text(p).replace(_NBSP, " ").strip()
    if not text or not text[0].isalpha():
        return False
    if style == "straight":
        index = text.find('"')
        if index < 1 or any(c in text[:index] for c in "“”"):
            return False
        after = text[index + 1] if index + 1 < len(text) else " "
        return text[index - 1] in _BEFORE_CLOSE and after.isspace()
    if text.count("”") != 1 or any(c in text for c in "“‘\""):
        return False
    end = text.rstrip()
    if not end.endswith("”") or len(end) < 3:
        return False
    return end[-2] in _BEFORE_CLOSE


def _insert_quote(p, mark: str = "“") -> None:
    for el in p.iter():
        if el.text and el.text.strip():
            lead = len(el.text) - len(el.text.lstrip())
            el.text = el.text[:lead] + mark + el.text[lead:]
            return


def _quote_counts(book):
    opens = closes = straight = 0
    for chapter in book.chapters:
        doc = chapter.document
        if doc is None:
            continue
        text = "".join(_root(doc).itertext())
        opens += text.count("“")
        closes += text.count("”")
        straight += text.count('"')
    return opens, closes, straight


def _book_style(book):
    """("curly", "“"), ("straight", '"') or None for a book that uses neither
    often enough to be sure."""
    opens, closes, straight = _quote_counts(book)
    if opens >= MIN_CURLY and closes >= MIN_CURLY:
        return "curly", "“"
    if straight >= MIN_STRAIGHT and opens < MIN_CURLY and closes < MIN_CURLY:
        return "straight", '"'
    return None


def _first_quote(text: str, kind: str):
    """(index, is_closing) of the first quote mark in the text, or None."""
    marks = "“”" if kind == "curly" else '"'
    for index, ch in enumerate(text):
        if ch not in marks:
            continue
        if kind == "curly":
            return index, ch == "”"
        before = text[index - 1] if index else " "
        after = text[index + 1] if index + 1 < len(text) else " "
        return index, bool(index) and before in _BEFORE_CLOSE and after.isspace()
    return None


def _has_unclosed_opener(text: str, kind: str) -> bool:
    """The last quote mark in the paragraph opens a quotation that is not
    closed in the same paragraph."""
    marks = "“”" if kind == "curly" else '"'
    last = None
    for index, ch in enumerate(text):
        if ch in marks:
            last = index
    if last is None or last + 1 >= len(text):
        return False
    if kind == "curly":
        return text[last] == "“"
    before = text[last - 1] if last else " "
    after = text[last + 1]
    return (before.isspace() or before in "(—-–") and not after.isspace()


def _starts_with_opener(text: str, kind: str) -> bool:
    return text[:1] in (("“",) if kind == "curly" else ('"',))


def _body_paragraphs(root):
    """Every real paragraph of story text in reading order."""
    for el in root.iter():
        if not isinstance(el.tag, str) or _local(el) != "p" or el.get(MARKER_ATTR):
            continue
        if any(_local(a) in SKIP_ANCESTORS for a in el.iterancestors()):
            continue
        if _is_gap(el):
            continue
        yield el


def _previous_paragraph(p):
    """The paragraph right before p in the same parent, skipping blank gaps."""
    prev = p.getprevious()
    while prev is not None and (not isinstance(prev.tag, str) or _is_gap(prev)):
        prev = prev.getprevious()
    if prev is not None and _local(prev) == "p" and not prev.get(MARKER_ATTR):
        return prev
    return None


_ABBREVIATIONS = ("Mr.", "Mrs.", "Ms.", "Dr.", "St.", "Mt.", "Jr.", "Sr.", "Gen.", "Col.", "Capt.", "Lt.", "Sgt.", "Prof.")
_ENDS_SENTENCE = set('.?!…"”\':;—–-)]’')
MAX_CHAIN = 6
SHORT_LINE_CHARS = 40
SHORT_LINE_WORDS = 6


def _ends_sentence(text: str) -> bool:
    end = text.rstrip()
    if not end:
        return True
    if end.endswith(_ABBREVIATIONS):
        return False
    return end[-1] in _ENDS_SENTENCE


def _is_short_line(text: str) -> bool:
    """A running header, page number or caption rather than a paragraph."""
    return len(text) < SHORT_LINE_CHARS or len(text.split()) < SHORT_LINE_WORDS


def _quote_marks(text: str, kind: str) -> bool:
    return any(c in text for c in ("“”" if kind == "curly" else '"'))


DIALOGUE_TAG_REACH = 80
DIALOGUE_MAX_LENGTH = 300


def _dialogue_ok(text: str, index: int, previous: str) -> bool:
    """Is a paragraph that closes a quotation, with no speech open before it,
    really a line of dialogue that lost its first quote? It is when the
    closing quote comes early with something (a speech tag) after it and at
    most one sentence before it ("That may not be the best option," he said.),
    or when the whole paragraph is speech and the paragraph before it is also
    dialogue. A paragraph of narration with a quotation lost somewhere in the
    middle is left alone, because the quote does not belong at the start."""
    early = index <= DIALOGUE_TAG_REACH and index + 1 < len(text)
    if early:
        before = text[:index - 1]
        if sum(before.count(c) for c in ".?!…") <= 1:
            return True
    if index == len(text) - 1 and len(text) <= DIALOGUE_MAX_LENGTH:
        return previous.rstrip()[-1:] in ('"', "”")
    return False


def find_any_paragraph(book, kind: str, seen: set):
    """[(chapter, paragraph, why)] for every paragraph that closes a quotation
    it never opened, plus the quote-free paragraphs of the same speech between
    it and the paragraph that opened it. why is "dialogue" (a line of dialogue
    lost its opening quote), "continued" (the speech goes on from the paragraph
    before: add the opening quote) or "joined" (the line break is a mistake:
    join onto the paragraph before). Empty when the book has too many of them
    to be a lost-quote problem."""
    found = []
    opener_starts = real = lost = 0
    for chapter in book.chapters:
        doc = chapter.document
        if doc is None:
            continue
        previous = ""
        speech_open = False
        pending: list = []
        for p in _body_paragraphs(_root(doc)):
            text = _text(p).replace(_NBSP, " ").strip()
            if not text:
                continue
            mixed = kind == "curly" and '"' in text
            if mixed:
                pending, speech_open, previous = [], False, text
                continue
            if _starts_with_opener(text, kind):
                opener_starts += 1
                if speech_open:
                    real += 1
                pending = []
                speech_open = _has_unclosed_opener(text, kind)
            elif not _quote_marks(text, kind):
                if speech_open and len(pending) < MAX_CHAIN and text[0].isupper():
                    pending.append(p)
                else:
                    pending, speech_open = [], False
            else:
                first = _first_quote(text, kind)
                mid_break = bool(previous) and not _ends_sentence(previous)
                starts_ok = text[0].isupper() or text[0].isdigit() or mid_break
                if first is not None and first[1] and starts_ok and p not in seen:
                    if mid_break and _is_short_line(previous):
                        pass  # a running header or page break, not a line break
                    elif mid_break:
                        found.append((chapter, p, "joined"))
                    elif speech_open:
                        found.extend((chapter, q, "continued") for q in pending)
                        found.append((chapter, p, "continued"))
                        lost += 1
                    elif _dialogue_ok(text, first[0], previous):
                        found.append((chapter, p, "dialogue"))
                pending = []
                speech_open = _has_unclosed_opener(text, kind)
            previous = text
    if not opener_starts or len(found) > MAX_SHARE * opener_starts:
        return []
    real_speech = real >= MIN_REAL_CONTINUATIONS and real >= REAL_TO_LOST * lost
    result = []
    for chapter, p, why in found:
        if why == "continued" and not real_speech:
            if _previous_paragraph(p) is None:
                continue
            why = "joined"
        elif why == "joined" and _previous_paragraph(p) is None:
            continue
        result.append((chapter, p, why))
    return result


def find_missing_quotes(book):
    """[(chapter, paragraph, mark, kind)] for each paragraph missing its
    opening quote. kind is "chapter" (the first paragraph of a chapter),
    "continued" (the speech goes on from the paragraph before) or "dialogue"."""
    style = _book_style(book)
    if style is None:
        return []
    kind, mark = style
    found = []
    seen = set()
    for chapter in book.chapters:
        doc = chapter.document
        if doc is None:
            continue
        for p in _first_paragraphs(_root(doc)):
            if _needs_quote(p, kind):
                found.append((chapter, p, mark, "chapter"))
                seen.add(p)
    for chapter, p, why in find_any_paragraph(book, kind, seen):
        found.append((chapter, p, mark, why))
    return found


TAG_MAX_WORDS = 8


def _after_tag_offset(text: str, kind: str):
    """Where the lost second opening quote belongs in a paragraph shaped like
    `"Speech," he said. More speech."`, or None."""
    t = text.replace(_NBSP, " ")
    marks = "“”" if kind == "curly" else '"'
    spots = [i for i, ch in enumerate(t) if ch in marks]
    if len(spots) != 3 or spots[0] != 0 or spots[2] != len(t.rstrip()) - 1:
        return None
    if kind == "curly" and not (t[spots[0]] == "“" and t[spots[1]] == "”" and t[spots[2]] == "”"):
        return None
    first, last = spots[1], spots[2]
    if first < 2 or t[first - 1] not in _BEFORE_CLOSE or first + 1 >= len(t) or not t[first + 1].isspace():
        return None
    if t[last - 1] not in ".?!…,":
        return None
    gap = t[first + 1:last]
    end = gap.find(". ")
    if end < 0:
        return None
    tag = gap[:end].split()
    if not tag or len(tag) > TAG_MAX_WORDS:
        return None
    start = first + 1 + end + 2
    while start < last and t[start].isspace():
        start += 1
    if start >= last or not (t[start].isupper() or t[start].isdigit()):
        return None
    return start


def _slots(el):
    yield el, "text"
    for child in el:
        yield from _slots(child)
        yield child, "tail"


def _insert_at(p, offset: int, mark: str) -> bool:
    position = 0
    for el, which in _slots(p):
        piece = (el.text if which == "text" else el.tail) or ""
        if position <= offset < position + len(piece):
            cut = offset - position
            new = piece[:cut] + mark + piece[cut:]
            if which == "text":
                el.text = new
            else:
                el.tail = new
            return True
        position += len(piece)
    return False


def find_after_tag(book, virtual=()):
    """[(chapter, paragraph, mark, offset)] for each paragraph that lost its
    second opening quote after a speech tag. `virtual` holds paragraphs that
    are about to get an opening quote at the start (counted as if they had it)."""
    style = _book_style(book)
    if style is None:
        return []
    kind, mark = style
    found = []
    for chapter in book.chapters:
        doc = chapter.document
        if doc is None:
            continue
        for p in _body_paragraphs(_root(doc)):
            text = _text(p)
            lead = len(text) - len(text.lstrip())
            body = text[lead:]
            if p in virtual:
                body = mark + body
            offset = _after_tag_offset(body, kind)
            if offset is None:
                continue
            found.append((chapter, p, mark, lead + offset - (1 if p in virtual else 0)))
    return found


_REASONS = {
    "chapter": "Chapter opens without its opening quote",
    "continued": "Paragraph continues a speech without its opening quote",
    "dialogue": "Paragraph closes a quotation it never opened",
    "joined": "Speech cut by a line break",
    "after_tag": "Speech after a speech tag lost its opening quote",
}


def _join_into_previous(p) -> bool:
    """Append p onto the paragraph before it and remove p."""
    first = _previous_paragraph(p)
    if first is None:
        return False
    if len(first):
        last = first[-1]
        last.tail = (last.tail or "").rstrip() + " "
    else:
        first.text = (first.text or "").rstrip() + " "
    lead = (p.text or "").lstrip()
    if len(first):
        first[-1].tail = (first[-1].tail or "") + lead
    else:
        first.text += lead
    for child in list(p):
        first.append(child)
    parent = p.getparent()
    if p.tail and p.tail.strip():
        first.tail = (first.tail or "") + p.tail
    parent.remove(p)
    return True


class OpeningQuoteRepair:
    name = "Opening Quotes"

    def __init__(self, config: OpeningQuoteConfig | None = None):
        self.config = config or OpeningQuoteConfig()

    def analyze(self, book, analysis=None) -> Report:
        report = Report(self.name)
        if not self.config.enabled:
            return report
        for chapter, p, mark, why in find_missing_quotes(book):
            snippet = _text(p).strip()[:40]
            action = (
                "will be joined onto the paragraph before it"
                if why == "joined"
                else f"{mark} will be added at the start of it"
            )
            report.add(chapter.href, _REASONS[why], f"{snippet}: {action}")
        virtual = {p for _c, p, _m, why in find_missing_quotes(book) if why != "joined"}
        for chapter, p, mark, _offset in find_after_tag(book, virtual):
            report.add(chapter.href, _REASONS["after_tag"],
                       f"{mark} will be added after the speech tag in: {_text(p).strip()[:40]}")
        return report

    def repair(self, book, analysis=None) -> Report:
        report = Report(self.name)
        if not self.config.enabled:
            return report
        found = find_missing_quotes(book)
        for chapter, p, mark, why in found:
            if why == "joined":
                first = _previous_paragraph(p)
                before = "".join(_text(first).split()) + "".join(_text(p).split())
                tail = _text(p).strip()[:40]
                if first is None or not _join_into_previous(p):
                    continue
                if "".join(_text(first).split()) != before:
                    raise RuntimeError("Opening Quotes changed more than the paragraph break")
                chapter.modified = True
                report.add(chapter.href, "Speech paragraph joined",
                           f"Joined onto the paragraph before it: {tail}")
                continue
            before = _text(p)
            _insert_quote(p, mark)
            if "".join(_text(p).split()) != "".join((mark + before).split()):
                raise RuntimeError("Opening Quotes changed more than the one quote mark")
            chapter.modified = True
            report.add(chapter.href, "Opening quote restored",
                       f"Added the missing {mark} at the start of: {_text(p).strip()[:40]}")
        tagged = find_after_tag(book)
        for chapter, p, mark, offset in tagged:
            before = _text(p)
            if not _insert_at(p, offset, mark):
                continue
            if "".join(_text(p).split()) != "".join((before[:offset] + mark + before[offset:]).split()):
                raise RuntimeError("Opening Quotes changed more than the one quote mark")
            chapter.modified = True
            report.add(chapter.href, "Opening quote restored",
                       f"Added the missing {mark} after the speech tag in: {_text(p).strip()[:40]}")
        if (found or tagged) and hasattr(book, "mark_modified"):
            book.mark_modified()
        return report
