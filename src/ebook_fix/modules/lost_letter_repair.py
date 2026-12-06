"""
ebook_fix.modules.lost_letter_repair

Puts back an "l" lost before a final "s" ("hil s" becomes "hills"), using
the English word list. See ebook_fix.lost_letters for what qualifies.

A badly damaged book, where every "ll" became "l " (BrokenSentences), is
recognised from the whole book and repaired everywhere: "fol owed", "smal  ",
"I'l  be". In any other book only the narrow "word s" case is touched. Two
more things must be true of the whole book: it is written in English ("the"
appears at least 100 times), and the piece is not a name the book writes
with a capital in the middle of a sentence three times or more.

Headings, code and style blocks are never touched, and a fix is only made
inside one piece of text, never across two elements.
"""
from __future__ import annotations

from ebook_fix.config import LostLetterConfig
from ebook_fix.lost_letters import (
    LOST_L,
    SPLIT,
    damaged_fix,
    is_damaged,
    lost_letters_for,
    repaired_word,
)
from ebook_fix.name_stats import MIDDLE
from ebook_fix.report import Report
from ebook_fix.text_lines import hyphen_slots
from ebook_fix.word_stats import word_stats_for

MIN_THE_COUNT = 100
MAX_NAME_USES = 2


class LostLetterRepair:
    name = "Lost Letter Repair"

    def __init__(self, config: LostLetterConfig | None = None):
        self.config = config or LostLetterConfig()

    def analyze(self, book, analysis=None) -> Report:
        report = Report(self.name)
        for chapter in self._damaged_pages(book, analysis):
            for _owner, _kind, text in hyphen_slots(chapter.document):
                for before, after in self._fix_damaged(text)[1]:
                    report.add(chapter.href, "Lost letter", f'{chapter.href}: "{before}" will become "{after}"')
        if report.count:
            return report
        for chapter, allowed in self._targets(book, analysis):
            for _owner, _kind, text in hyphen_slots(chapter.document):
                for match in LOST_L.finditer(text):
                    if match.group(1).lower() in allowed:
                        report.add(
                            chapter.href,
                            "Lost letter",
                            f'{chapter.href}: "{match.group(0)}" will become "{repaired_word(match.group(1))}"',
                        )
        return report

    def repair(self, book, analysis=None) -> Report:
        report = Report(self.name)
        damaged = self._damaged_pages(book, analysis)
        for chapter in damaged:
            for owner, kind, text in list(hyphen_slots(chapter.document)):
                new_text, changes = self._fix_damaged(text)
                if not changes:
                    continue
                setattr(owner, kind, new_text)
                chapter.modified = True
                for before, after in changes:
                    report.add(chapter.href, "Lost letter restored", f'{chapter.href}: "{before}" became "{after}"')
        for chapter, allowed in ([] if damaged else self._targets(book, analysis)):
            for owner, kind, text in list(hyphen_slots(chapter.document)):
                changes = []

                def swap(match):
                    if match.group(1).lower() not in allowed:
                        return match.group(0)
                    word = repaired_word(match.group(1))
                    changes.append((match.group(0), word))
                    return word

                new_text = LOST_L.sub(swap, text)
                if not changes:
                    continue
                if kind == "text":
                    owner.text = new_text
                else:
                    owner.tail = new_text
                chapter.modified = True
                for before, after in changes:
                    report.add(
                        chapter.href,
                        "Lost letter restored",
                        f'{chapter.href}: "{before}" became "{after}"',
                    )
        if report.count and hasattr(book, "mark_modified"):
            book.mark_modified()
        return report

    def _damaged_pages(self, book, analysis):
        """The pages to repair throughout, when the whole book is damaged."""
        if not self.config.enabled or not is_damaged(list(lost_letters_for(book, analysis))):
            return []
        return [
            chapter for chapter in book.chapters
            if chapter is not book.nav_chapter and getattr(chapter, "document", None) is not None
        ]

    @staticmethod
    def _fix_damaged(text):
        """(repaired text, [(before, after)]). Repeats so a word that lost
        two letters is finished in one run."""
        changes = []
        while True:
            parts, done, found = [], 0, False
            for match in SPLIT.finditer(text):
                new = damaged_fix(match)
                if new is None or match.start() < done:
                    continue
                parts += [text[done:match.start()], new]
                done = match.end()
                found = True
                rest = match.group(3)
                changes.append((match.group(0) + rest, new + rest))
            if not found:
                return text, changes
            text = "".join(parts) + text[done:]

    def _targets(self, book, analysis):
        """(chapter, pieces allowed to change) for each page with a fix."""
        if not self.config.enabled:
            return []
        records = list(lost_letters_for(book, analysis))
        if not any(record.pieces for record in records):
            return []

        the = 0
        mid_capital: dict = {}
        for page in word_stats_for(book, analysis):
            for word, counts in page.words.items():
                if word == "the":
                    the += sum(counts)
                if counts[MIDDLE]:
                    mid_capital[word] = mid_capital.get(word, 0) + counts[MIDDLE]
        if the < MIN_THE_COUNT:
            return []

        targets = []
        for chapter, record in zip(book.chapters, records):
            if chapter is book.nav_chapter or getattr(chapter, "document", None) is None:
                continue
            allowed = {p for p in record.pieces if mid_capital.get(p, 0) <= MAX_NAME_USES}
            if allowed:
                targets.append((chapter, allowed))
        return targets
