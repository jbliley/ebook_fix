"""
ebook_fix.garbled_text

Finds text a bad scan turned into nonsense, so a person can look at it. It
never changes anything: damage like the start of chapter 26 in Die Trying
('" " " " IS NAME IS JACK REACHER," ... "I guess they rem em-.1." and then
"Abered him.") cannot be worked out from the text, only noticed.

A paragraph is listed when it shows one clear sign of damage, or two weak
ones. Neighbouring damaged paragraphs are joined into one entry, and a short
paragraph right after one, holding a word the book never writes anywhere else
("Abered"), is taken to be the rest of the same damage.

Clear signs
    * a run of three or more loose quote marks
    * a hyphen, comma or period glued to a digit inside a word ("em-.1.")
    * the same lone letter twice in a row ("I I")

Signs that only count for the first paragraph after a chapter heading, where
a lost drop cap leaves a broken first line
    * the line starts with a lone letter ("E NEED TO TALK")
    * a closing quote mark comes before any opening one ("HELL IS THIS?")
    * a run of capitals is broken by an ordinary word and goes back to
      capitals ("His NAME is JACKSON")

Weak sign
    * a lone letter other than "a", "A", "I" or an initial with a period

Headings, code and style blocks are skipped. Nothing here is counted as an
issue, so the repair loop and the dirty check never see it.

Editing (added 2026-12-01): the finder itself still changes nothing, but each
finding also lists its paragraphs as editable segments, one per run of text
(the plain text of the paragraph and the text inside each italic, bold or
other inline tag). The Review tab lets a person correct the text of a
segment; `apply_garbled_edits` writes the corrected text back into exactly
that run of text, so the italics, bold and links around it stay as they are.
An edit is found again by the original text of the paragraph, so one that no
longer matches anything (the book changed, or it was already applied) is
skipped, and applying the same edits twice changes nothing more.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from ebook_fix.text_lines import hyphen_allowed

__all__ = ["GarbledFinding", "find_garbled_text", "garbled_text_for", "apply_garbled_edits"]

EXCERPT_LENGTH = 200

# A token made only of quote marks. Dots, dashes and asterisks are left out on
# purpose: spaced ellipses (". . .") and scene breaks ("* * *") are normal.
_MARK_ONLY = re.compile("^[\"'`\u201c\u201d\u2018\u2019\u00ab\u00bb]+$")
# Letters or hyphen glued to a punctuation mark and a digit: "em-.1.", "rn.1,".
_PUNCT_DIGIT = re.compile(r"[A-Za-z]-[.,;:]+\d")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")
_OPEN_QUOTES = "\"“"
_CLOSE_QUOTES = "\"”"
_SENTENCE_END = re.compile(r"[.?!]")


@dataclass
class GarbledFinding:
    href: str
    label: str
    reasons: list = field(default_factory=list)
    text: str = ""
    paras: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "href": self.href,
            "label": self.label,
            "reasons": list(self.reasons),
            "text": self.text,
            "paras": [
                {"id": p["id"], "segments": [dict(seg) for seg in p["segments"]]}
                for p in self.paras
            ],
        }


_TAG_NAMES = {
    "i": "italic", "em": "italic", "cite": "italic", "b": "bold", "strong": "bold",
    "u": "underline", "sup": "superscript", "sub": "subscript", "a": "link",
    "span": "styled", "small": "small", "s": "struck", "strike": "struck",
}


def _collapse(raw: str) -> str:
    return re.sub(r"\s+", " ", raw)


def _text_slots(paragraph):
    """[(element, "text" or "tail", owner)] for every run of text in the
    paragraph that holds something other than white space. owner is the tag
    the text sits in (the paragraph itself for plain text)."""
    slots = []

    def walk(el):
        if el.text and el.text.strip():
            slots.append((el, "text", el))
        for child in el:
            walk(child)
            if child.tail and child.tail.strip():
                slots.append((child, "tail", el))

    walk(paragraph)
    return slots


def _raw(slot) -> str:
    el, which, _owner = slot
    return (el.text if which == "text" else el.tail) or ""


def _segments(paragraph) -> list:
    out = []
    for slot in _text_slots(paragraph):
        owner = slot[2]
        tag = "" if owner is paragraph else _TAG_NAMES.get(_local(owner), _local(owner))
        out.append({"text": _collapse(_raw(slot)), "tag": tag})
    return out


def apply_garbled_edits(book, edits) -> int:
    """Write the corrected text a person chose on the Review tab. `edits` is a
    list of {"orig": [segment text, ...], "new": [segment text, ...]}: the
    paragraph whose runs of text read `orig` gets `new` in the runs that
    differ, and nothing else about it changes. A paragraph whose new text is
    all empty is removed. Returns the number of paragraphs changed."""
    changed = 0
    for edit in edits or []:
        orig, new = edit.get("orig"), edit.get("new")
        if not isinstance(orig, list) or not isinstance(new, list) or len(orig) != len(new) or not orig:
            continue
        if orig == new:
            continue
        done = False
        for chapter in book.chapters:
            document = getattr(chapter, "document", None)
            if document is None or done:
                continue
            for el, _text in _paragraphs(document):
                slots = _text_slots(el)
                if [_collapse(_raw(s)) for s in slots] != orig:
                    continue
                if not any(t.strip() for t in new):
                    parent = el.getparent()
                    if parent is None:
                        continue
                    if el.tail and el.tail.strip():
                        before = el.getprevious()
                        if before is not None:
                            before.tail = (before.tail or "") + el.tail
                        else:
                            parent.text = (parent.text or "") + el.tail
                    parent.remove(el)
                else:
                    for slot, old, text in zip(slots, orig, new):
                        if text == old:
                            continue
                        if slot[1] == "text":
                            slot[0].text = text
                        else:
                            slot[0].tail = text
                chapter.modified = True
                changed += 1
                done = True
                break
    if changed and hasattr(book, "mark_modified"):
        book.mark_modified()
    return changed


# ---------------------------------------------------------------------
# Reading paragraphs
# ---------------------------------------------------------------------


def _local(el) -> str:
    tag = el.tag if isinstance(el.tag, str) else ""
    return tag.rsplit("}", 1)[-1].lower()


def _paragraphs(document):
    """(element, text) for every non-empty paragraph of story text, in reading
    order. Code, style blocks and the like are skipped."""
    memo: dict = {}
    for el in document.iter():
        if not isinstance(el.tag, str) or _local(el) != "p":
            continue
        if not hyphen_allowed(el, memo):
            continue
        text = " ".join("".join(el.itertext()).split())
        if text:
            yield el, text


def _is_heading(el, text: str) -> bool:
    if el.get("data-ebookfix-chapter"):
        return True
    words = text.split()
    return len(words) <= 4 and not re.search(r"[.?!,;:\"“”]$", text)


_NUMBER_WORDS = (
    "one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty "
    "fifty sixty seventy eighty ninety hundred"
).split()
_CHAPTER_HEADING = re.compile(
    r"^(?:(?:chapter|part|book|section)\b.*|prologue|epilogue|interlude|"
    r"(?:" + "|".join(_NUMBER_WORDS) + r")(?:[\s-]+(?:" + "|".join(_NUMBER_WORDS) + r"))*|"
    r"\d{1,3}|[ivxlc]{1,7})\.?$",
    re.IGNORECASE,
)


def _is_chapter_heading(el, text: str) -> bool:
    """A real chapter heading, as opposed to a running page header such as
    "26 Mickey Zucker Reichert"."""
    if el.get("data-ebookfix-chapter") or _local(el) in ("h1", "h2", "h3"):
        return True
    return bool(_CHAPTER_HEADING.match(text.strip()))


def _page_label(paragraphs) -> str:
    for el, text in paragraphs:
        if _is_heading(el, text):
            return text[:40]
        break
    return ""


# ---------------------------------------------------------------------
# The signs
# ---------------------------------------------------------------------


def _clear_signs(text: str) -> list:
    reasons = []
    tokens = text.split()
    run = 0
    for token in tokens:
        if _MARK_ONLY.match(token):
            run += 1
            if run == 3:
                reasons.append("a run of loose quote marks")
                break
        else:
            run = 0
    if _PUNCT_DIGIT.search(text):
        reasons.append("punctuation glued to a digit inside a word")
    # "I I" with nothing between the two. "I, I" and "I? I?" are real speech.
    for a, b in zip(tokens, tokens[1:]):
        if len(a) == 1 and a == b and a.isalpha() and a.isascii() and a.lower() != "a":
            reasons.append(f'the lone letter "{a}" twice in a row')
            break
    return reasons


def _weak_signs(text: str) -> list:
    reasons = []
    for token in text.split():
        bare = token.strip("\"'“”‘’,;:?!()")
        if len(bare) == 1 and bare.isalpha() and bare not in "aAI":
            reasons.append(f'a lone letter "{bare}"')
            break
    return reasons


def _opening_signs(text: str) -> list:
    """Signs of a broken first line, for the first paragraph after a heading."""
    reasons = []
    words = _WORD.findall(text)
    if not words:
        return reasons
    first = text.split()[0].strip("\"'“”‘’")
    if len(first) == 1 and first.isalpha() and first.isascii() and first not in "aAI":
        reasons.append("the chapter opens with a lone letter (the drop cap may be damaged)")
    # A closing quote mark before any opening one.
    for index, ch in enumerate(text):
        if ch in _CLOSE_QUOTES or ch in _OPEN_QUOTES:
            before = text[index - 1] if index else " "
            after = text[index + 1] if index + 1 < len(text) else " "
            if ch == "”" or (ch == '"' and not before.isspace() and not after.isalnum()):
                reasons.append("a closing quote mark comes before any opening one")
            break
    # An ordinary word among the first few words of a line of capitals, with
    # more capitals right after it ("His NAME is JACKSON"). A normal opener
    # is capitals first and ordinary text after, so this does not fit it.
    sentence = _SENTENCE_END.split(text, 1)[0]
    sentence_words = _WORD.findall(sentence)
    for index, word in enumerate(sentence_words[:6]):
        if len(word) >= 2 and not word.isupper():
            later = sentence_words[index + 1:index + 5]
            if any(len(w) >= 4 and w.isupper() for w in later):
                reasons.append("a line of capitals is broken by an ordinary word")
                break
    return reasons


# ---------------------------------------------------------------------
# Whole book
# ---------------------------------------------------------------------


def _book_word_counts(book) -> dict:
    counts: dict = {}
    for chapter in book.chapters:
        document = getattr(chapter, "document", None)
        if document is None:
            continue
        for _el, text in _paragraphs(document):
            for word in _WORD.findall(text):
                key = word.lower()
                counts[key] = counts.get(key, 0) + 1
    return counts


def _continues_damage(text: str, counts: dict) -> bool:
    """A short paragraph holding a word the book never writes anywhere else."""
    if len(text.split()) > 8:
        return False
    return any(counts.get(w.lower(), 0) == 1 for w in _WORD.findall(text) if len(w) >= 4)


def find_garbled_text(book) -> list:
    """GarbledFinding for every stretch of text that looks like nonsense, in
    reading order. Nothing is changed."""
    counts = None
    serial = [0]
    findings: list = []
    for chapter in book.chapters:
        document = getattr(chapter, "document", None)
        if document is None:
            continue
        paragraphs = list(_paragraphs(document))
        if not paragraphs:
            continue
        label = _page_label(paragraphs)
        # The paragraph right after a chapter heading, where a lost drop cap
        # leaves a broken first line.
        opening_index = None
        for index, (el, text) in enumerate(paragraphs):
            if index and _is_chapter_heading(*paragraphs[index - 1]) and not _is_heading(el, text):
                opening_index = index
            if not _is_heading(el, text):
                break
        marks = []  # (index, reasons) for flagged paragraphs on this page
        for index, (el, text) in enumerate(paragraphs):
            if index != opening_index and _is_heading(el, text):
                continue
            reasons = _clear_signs(text)
            if index == opening_index:
                reasons += _opening_signs(text)
            if not reasons:
                weak = _weak_signs(text)
                if len(weak) >= 2:
                    reasons = weak
            if reasons:
                marks.append((index, reasons))
        if not marks:
            continue
        if counts is None:
            counts = _book_word_counts(book)
        flagged = {i for i, _ in marks}
        for i, _reasons in list(marks):
            nxt = i + 1
            while (
                nxt < len(paragraphs)
                and nxt not in flagged
                and _continues_damage(paragraphs[nxt][1], counts)
            ):
                marks.append((nxt, ["looks like the rest of the damage above"]))
                flagged.add(nxt)
                nxt += 1
        marks.sort(key=lambda m: m[0])
        group_indexes: list = []
        group_reasons: list = []

        def close_group():
            if not group_indexes:
                return
            joined = " ".join(paragraphs[i][1] for i in group_indexes)
            if len(joined) > EXCERPT_LENGTH:
                joined = joined[:EXCERPT_LENGTH].rstrip() + "..."
            unique = []
            for r in group_reasons:
                if r not in unique:
                    unique.append(r)
            paras = []
            for i in group_indexes:
                segments = _segments(paragraphs[i][0])
                if not segments:
                    continue
                key = hashlib.sha1("\x1f".join(seg["text"] for seg in segments).encode("utf-8")).hexdigest()[:8]
                serial[0] += 1
                paras.append({"id": f"{serial[0]}{key}", "segments": segments})
            findings.append(
                GarbledFinding(href=chapter.href, label=label, reasons=unique, text=joined, paras=paras)
            )

        for i, reasons in marks:
            if group_indexes and i != group_indexes[-1] + 1:
                close_group()
                group_indexes, group_reasons = [], []
            group_indexes.append(i)
            group_reasons.extend(reasons)
        close_group()
    return findings


def garbled_text_for(book) -> list:
    """The same findings as plain dicts, for the Review tab and the command
    line. A problem here never breaks either of them."""
    try:
        return [f.as_dict() for f in find_garbled_text(book)]
    except Exception:
        return []
