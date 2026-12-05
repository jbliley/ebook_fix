"""
ebook_fix.modules.toc_generation

Generates a table of contents from nothing, for a book that has
neither an NCX nor an EPUB3 nav document with any TOC entries at all
(book.toc_source == "" -- see docs/analysis_roadmap.md, "Next: TOC
generation when missing", and case 2 of Jacob's three-case framework
in the old XHTML recoder plan in git history: chapter markers exist, no TOC).

Every existing TOC-related module before this one only ever worked
with navigation that already existed: toc.py validates one,
crossref.py's generate_missing_ncx_entries only ever extends an NCX
document that's already there, and modules/epub3_upgrade.py's own
nav-document fallback (which now shares this feature's
ebook_fix.toc_generate building blocks) only ever runs as a side
effect of an EPUB2->3 version upgrade. This module is the one that
actually notices a book with no navigation at all and gives it one,
independent of whether it also needs a version upgrade this run.

Two independent things this can add, either or both depending on
what's missing:
- toc.ncx, if book.ncx_document is None -- every book benefits from
  this (an EPUB2-only reader can't use anything else, and a modern
  EPUB3 reader that gets one anyway is unaffected).
- nav.xhtml, if the book is (already, or was just upgraded to be)
  EPUB3 and has no manifest item with properties="nav" -- required
  for a valid EPUB3 package. modules/epub3_upgrade.py's own repair()
  already adds one, but only as a side effect of bumping the version;
  a book that was already EPUB3 all along and simply never had a nav
  document falls through that module's checks entirely, since nothing
  there needed upgrading.

Both draw their entries from the same place --
ebook_fix.toc_generate.build_toc_entries, which mirrors the book's
own detected chapter/Part structure rather than inventing anything;
see that module's docstring for how fragment anchors get assigned. A
book with nothing confirmed the normal (non-case3) way gets neither
addition, even if it's otherwise missing both documents -- see
Jacob's three-case framework in the old XHTML recoder plan in git history: case 3
books are always routed to manual review, never handed an
authoritative-looking generated TOC.

Runs after ChapterMarkupRepair (see engine.py's pipeline order) so
build_toc_entries can reuse the id chapter_markup already assigned to
each confirmed chapter's wrapper div, instead of stamping a second,
redundant one right next to it. Also runs after EPUB3UpgradeRepair,
since whether a nav document is still needed depends on book.version
and book.nav_item as they stand *after* any upgrade this run already
performed, not as the book started out.
"""

from __future__ import annotations

from pathlib import PurePosixPath

from lxml import etree

from ebook_fix.models import ManifestItem
from ebook_fix.report import Report
from ebook_fix.toc_generate import build_toc_entries, build_nav_bytes, build_ncx_document
from ebook_fix.toc_corroborated import build_corroborated_title_entries
from ebook_fix.toc_supplement import (
    add_missing_contents_links,
    contents_page_at_back,
    is_sparse_toc,
    merge_original_entries,
    missing_numbered_chapters,
    retarget_contents_links,
)

OPF_NS = "http://www.idpf.org/2007/opf"
NCX_NS_URI = "http://www.daisy.org/z3986/2005/ncx/"
NCX_MEDIA_TYPE = "application/x-dtbncx+xml"
NAV_MEDIA_TYPE = "application/xhtml+xml"


class TocGenerationRepair:
    name = "TOC Generation"

    def __init__(self, config=None):
        self.config = config

    # -----------------------------------------------------
    # Analysis
    # -----------------------------------------------------

    def analyze(self, book, analysis=None):
        report = Report(self.name)
        if self.config is not None and not getattr(self.config, "enabled", True):
            return report
        if not self._eligible(book, analysis):
            return report

        placeholder = self._is_placeholder_toc(book, analysis)
        location = book.package_path or "content.opf"
        confirmed = self._confirmed_count(analysis)
        boundaries = self._boundaries(analysis)
        original = getattr(book, "original_toc_count", -1)
        if placeholder and original > self._PLACEHOLDER_TOC_MAX_ENTRIES:
            if self._ncx_needs_generating(book, placeholder, confirmed, boundaries):
                missing = self._missing_chapters(book, analysis)
                if missing:
                    report.add(
                        location,
                        "Table of contents is missing chapters",
                        f"The book's own table of contents has {original} entries but "
                        f"does not list {self._names(missing)}. It will be rebuilt from the "
                        "detected chapters, keeping the original entries that have no match.",
                    )
                else:
                    report.add(
                        location,
                        "Table of contents lists only a few of the chapters",
                        f"The book's own table of contents has {original} entries but "
                        f"{confirmed} chapters were found. It will be rebuilt from the detected "
                        "chapters and Parts, keeping the original entries that have no match "
                        "(Acknowledgements, for example).",
                    )
        elif self._ncx_needs_generating(book, placeholder, confirmed, boundaries):
            report.add(
                location,
                "No table of contents at all",
                "This book has no NCX and no EPUB3 nav document with any TOC entries. "
                "A toc.ncx will be generated from the book's detected chapter structure.",
            )
        if self._contents_move_wanted(book, analysis):
            page = contents_page_at_back(book, analysis)
            report.add(
                page.href,
                "Contents page is at the end of the book",
                "The book's own contents page comes after the last chapter. It will be "
                "moved to the front of the book, before the first chapter.",
            )
        if self._needs_nav(book):
            report.add(
                location,
                "No EPUB3 navigation document",
                "This EPUB3 book has no nav.xhtml at all. One will be generated from "
                "the book's detected chapter structure.",
            )
        return report

    # -----------------------------------------------------
    # Repair
    # -----------------------------------------------------

    def repair(self, book, analysis=None):
        report = Report(self.name)
        if self.config is not None and not getattr(self.config, "enabled", True):
            return report
        if self._contents_move_wanted(book, analysis):
            self._move_contents_page(book, analysis, report)
        if not self._eligible(book, analysis):
            return report

        placeholder = self._is_placeholder_toc(book, analysis)
        chapter_summary = analysis.chapters if analysis is not None else None
        entries = build_toc_entries(book, chapter_summary=chapter_summary)
        alt = self._corroborated_entries(book)
        if alt and (not entries or self._looks_degenerate(entries, alt)):
            entries = alt
        if not entries:
            # Nothing confirmed the normal way or by the book's own
            # contents page -- see module docstring (case 3 books never
            # get a generated TOC from weak evidence alone).
            return report

        original = getattr(book, "original_toc_count", -1)
        if placeholder and original > self._PLACEHOLDER_TOC_MAX_ENTRIES:
            # Sparse (not placeholder) TOC: keep the original entries the
            # detected structure has no place for, e.g. Acknowledgements.
            entries = merge_original_entries(book, entries, list(book.toc or []))

        confirmed = max(self._confirmed_count(analysis), len(entries) if entries is alt else 0)
        rebuilt = False
        boundaries = self._boundaries(analysis)
        if self._ncx_needs_generating(book, placeholder, confirmed, boundaries):
            self._add_ncx(book, entries, report)
            rebuilt = True

        if self._needs_nav(book):
            self._add_nav(book, entries, report)
            rebuilt = True
        elif placeholder and self._nav_needs_regenerating(book, confirmed, boundaries):
            self._regenerate_nav(book, entries, report)
            rebuilt = True

        if rebuilt and placeholder and original > self._PLACEHOLDER_TOC_MAX_ENTRIES:
            fixed = retarget_contents_links(book, entries)
            if fixed:
                book.mark_modified()
                report.add(
                    book.package_path or "content.opf",
                    "Contents page links corrected",
                    f"Pointed {fixed} link(s) on the book's own contents page at the "
                    "places the rebuilt table of contents uses.",
                )
            left_out = {b.href for b in self._missing_chapters(book, analysis)}
            added = add_missing_contents_links(book, entries, left_out) if left_out else 0
            if added:
                book.mark_modified()
                report.add(
                    book.package_path or "content.opf",
                    "Contents page lines added",
                    f"Added {added} missing line(s) to the book's own contents page so it "
                    "lists the same chapters as the rebuilt table of contents.",
                )

        return report

    # -----------------------------------------------------
    # Contents page left at the end of the book
    # -----------------------------------------------------

    def _contents_move_wanted(self, book, analysis):
        if self.config is not None and not getattr(self.config, "move_contents_to_front", True):
            return False
        return contents_page_at_back(book, analysis) is not None

    def _move_contents_page(self, book, analysis, report):
        """Put the book's own contents page in the spine straight before the
        first page of the story. Only the reading order changes: the file,
        its links and the OPF guide's reference to it stay as they are."""
        page = contents_page_at_back(book, analysis)
        if page is None:
            return
        by_href = {c.href: c for c in book.chapters}
        matter = analysis.frontmatter
        first_main = next((m.href for m in matter.chapters if m.zone == "main"), None)
        target = by_href.get(first_main)
        if target is None or target.id not in book.spine or page.id not in book.spine:
            return
        opf = getattr(book, "opf_document", None)
        spine_el = opf.find(f"{{{OPF_NS}}}spine") if opf is not None else None
        if spine_el is None:
            return
        refs = {r.get("idref"): r for r in spine_el.findall(f"{{{OPF_NS}}}itemref")}
        if page.id not in refs or target.id not in refs:
            return
        book.spine.remove(page.id)
        book.spine.insert(book.spine.index(target.id), page.id)
        spine_el.remove(refs[page.id])
        refs[target.id].addprevious(refs[page.id])
        book.chapters.remove(page)
        book.chapters.insert(book.chapters.index(target), page)
        book.opf_modified = True
        book.mark_modified()
        report.add(
            page.href,
            "Contents page moved to the front",
            f"The book's own contents page {page.href!r} came after the last chapter. It now sits "
            f"before {target.href!r}, the first page of the story.",
        )

    # -----------------------------------------------------
    # Eligibility
    # -----------------------------------------------------

    # A TOC with this few entries (often a lone "Start" or "Cover" link
    # left by a converter) is a placeholder, not a real table of
    # contents, when the book clearly has many chapters.
    _PLACEHOLDER_TOC_MAX_ENTRIES = 2
    _PLACEHOLDER_TOC_MIN_CHAPTERS = 5

    @staticmethod
    def _count_entries(entries):
        return sum(1 + TocGenerationRepair._count_entries(e.children) for e in entries)

    def _corroborated_entries(self, book):
        """Entries from numbered-title chapters that the book's own
        contents page confirms (see ebook_fix.toc_corroborated), or []."""
        try:
            return build_corroborated_title_entries(book)
        except Exception:
            return []

    @staticmethod
    def _looks_degenerate(entries, alt):
        """True when the normal detection's entries mostly point at one
        file (a contents list read as chapters) while the corroborated
        list spreads across the book."""
        def distinct(es):
            return len({e.href.partition("#")[0] for e in es})
        return len(entries) >= 5 and distinct(entries) * 2 < len(entries) and distinct(alt) > distinct(entries)

    def _is_placeholder_toc(self, book, analysis):
        if not getattr(book, "toc_source", ""):
            return False
        original = getattr(book, "original_toc_count", -1)
        if original < 0:
            original = self._count_entries(book.toc or [])
        if original > self._PLACEHOLDER_TOC_MAX_ENTRIES:
            # A longer TOC is still treated as incomplete when it lists
            # only a small share of the chapters the analysis confirmed
            # (just the Parts of a forty-chapter novel, say).
            summary = getattr(analysis, "chapters", None) if analysis is not None else None
            confirmed = len(summary.confirmed_boundaries or []) if summary is not None else 0
            if is_sparse_toc(original, confirmed):
                return True
            # Or when it leaves out a few numbered chapters (a dedication
            # sharing a page with Chapter One, so the book's own list
            # starts at Two).
            return bool(self._missing_chapters(book, analysis))
        summary = getattr(analysis, "chapters", None) if analysis is not None else None
        if summary is not None and len(summary.confirmed_boundaries or []) >= self._PLACEHOLDER_TOC_MIN_CHAPTERS:
            return True
        return len(self._corroborated_entries(book)) >= self._PLACEHOLDER_TOC_MIN_CHAPTERS

    def _eligible(self, book, analysis=None):
        # book.toc_source is set once at parse time and never updated
        # afterward, so this stays a reliable "did this book start out
        # with nothing at all" check across every pass of a multi-pass
        # repair run -- a book with even a sparse or broken existing
        # TOC is left alone here (case 1 of Jacob's three-case
        # framework: preserve the book's own original structure
        # whenever real TOC entries already exist). Whether each
        # individual document still needs adding is checked separately,
        # right where that addition actually happens -- book.ncx_document/
        # book.nav_item DO reflect whatever this module (or
        # EPUB3UpgradeRepair) already added on an earlier pass.
        if self._is_placeholder_toc(book, analysis):
            return True
        return not getattr(book, "toc_source", "")

    def _needs_nav(self, book):
        return book.version.startswith("3") and book.nav_item is None

    @staticmethod
    def _boundaries(analysis):
        summary = getattr(analysis, "chapters", None) if analysis is not None else None
        return list(summary.confirmed_boundaries or []) if summary is not None else []

    def _missing_chapters(self, book, analysis):
        """Confirmed numbered chapters the book's own TOC leaves out (a small,
        clear gap only; see toc_supplement.missing_numbered_chapters)."""
        return missing_numbered_chapters(book.toc or [], self._boundaries(analysis))

    @staticmethod
    def _names(boundaries):
        names = [(getattr(b, "text", "") or "").strip() or f"chapter {getattr(b, 'number', '?')}" for b in boundaries]
        return ", ".join(names[:4]) + (" and more" if len(names) > 4 else "")

    @staticmethod
    def _confirmed_count(analysis):
        summary = getattr(analysis, "chapters", None) if analysis is not None else None
        if summary is None:
            return 0
        return len(summary.confirmed_boundaries or [])

    def _ncx_needs_generating(self, book, placeholder=False, confirmed=0, boundaries=None):
        # Not just "book.ncx_document is None" -- a book can ship an
        # NCX *file* that parses fine but whose navMap has no
        # navPoints in it at all (an empty shell some conversion tool
        # left behind). parser.py's own toc_source check already
        # treats that the same as "no NCX" (see _eligible above), so
        # this needs to as well, or a book like that would keep its
        # empty shell forever. The only way navMap already has real
        # navPoints while toc_source is still "" is this module having
        # added them itself on an earlier pass of this same repair run
        # (parser.py would have set toc_source="ncx" at load time
        # otherwise) -- so this doubles as the idempotency check across
        # a multi-pass run.
        ncx = book.ncx_document
        if ncx is None:
            return True
        nav_map = ncx.find(f"{{{NCX_NS_URI}}}navMap")
        if nav_map is None:
            return True
        # Count every navPoint, nested ones too.
        count = len(list(nav_map.iter(f"{{{NCX_NS_URI}}}navPoint")))
        if not placeholder:
            return count <= 0
        # A placeholder TOC may already have grown a few entries (for
        # example the ones a Review-tab split adds), so compare against
        # the detected chapter count. A generated TOC always has at
        # least that many entries, so this stays idempotent.
        if count < max(confirmed, self._PLACEHOLDER_TOC_MAX_ENTRIES + 1):
            return True
        # A TOC with extra entries (Acknowledgements) can reach the chapter
        # count and still leave a chapter out: check the targets too.
        targets = {
            (c.get("src") or "").partition("#")[0]
            for c in nav_map.iter(f"{{{NCX_NS_URI}}}content")
        }
        return any(not self._file_listed(b.href, targets) for b in self._unlisted_candidates(book, boundaries))

    def _unlisted_candidates(self, book, boundaries):
        """Boundaries worth checking against the NCX or nav targets: only when
        the book's own TOC had a small gap of numbered chapters."""
        missing = missing_numbered_chapters(book.toc or [], boundaries or [])
        return missing

    @staticmethod
    def _file_listed(href, targets):
        name = PurePosixPath(href).name
        return any(PurePosixPath(t).name == name for t in targets)

    def _nav_bytes(self, book, item):
        base = PurePosixPath(book.package_path).parent
        full = str(base / item.href)
        if full in book.new_files:
            return book.new_files[full]
        chapter = book.nav_chapter
        if chapter is not None and chapter.document is not None:
            return etree.tostring(chapter.document)
        return b""

    def _nav_needs_regenerating(self, book, confirmed, boundaries=None):
        item = book.nav_item
        if item is None:
            return False
        data = self._nav_bytes(book, item)
        links = data.count(b"<a ") + data.count(b"<a>")
        if links < max(confirmed, self._PLACEHOLDER_TOC_MAX_ENTRIES + 1):
            return True
        missing = self._unlisted_candidates(book, boundaries)
        return any(PurePosixPath(b.href).name.encode() not in data for b in missing)

    def _regenerate_nav(self, book, entries, report):
        item = book.nav_item
        data = build_nav_bytes(book, entries, generated=True)
        book.toc_generated = True
        base = PurePosixPath(book.package_path).parent
        chapter = book.nav_chapter
        if chapter is not None and chapter.document is not None:
            root = etree.fromstring(data)
            doc = chapter.document
            chapter.document = etree.ElementTree(root) if hasattr(doc, "getroot") else root
            chapter.modified = True
            book.new_files.pop(str(base / item.href), None)
        else:
            book.new_files[str(base / item.href)] = data
        report.add(
            book.package_path or "content.opf",
            "nav.xhtml regenerated",
            f"Rebuilt {item.href!r} from {len(entries)} detected top-level chapter/part entries.",
        )

    # -----------------------------------------------------
    # toc.ncx
    # -----------------------------------------------------

    def _add_ncx(self, book, entries, report):
        opf = getattr(book, "opf_document", None)
        if opf is None:
            return

        # A book can already have an NCX *manifest entry* pointing at
        # a file that parses fine but is just an empty shell (see
        # _ncx_needs_generating above) -- reuse that entry's own
        # href/id and overwrite its content, rather than leaving the
        # empty shell in place and adding a second, competing NCX
        # alongside it.
        existing_item = next((i for i in book.manifest if i.media_type == NCX_MEDIA_TYPE), None)
        if existing_item is not None:
            href, item_id = existing_item.href, existing_item.id
            verb = "regenerated"
        else:
            manifest = opf.find(f"{{{OPF_NS}}}manifest")
            if manifest is None:
                return
            existing_hrefs = {i.href for i in book.manifest}
            existing_ids = {i.id for i in book.manifest}
            href = self._unique(existing_hrefs, "toc.ncx", "toc{n}.ncx")
            item_id = self._unique(existing_ids, "ncx", "ncx{n}")

            item = etree.SubElement(manifest, f"{{{OPF_NS}}}item")
            item.set("id", item_id)
            item.set("href", href)
            item.set("media-type", NCX_MEDIA_TYPE)
            book.manifest.append(ManifestItem(id=item_id, href=href, media_type=NCX_MEDIA_TYPE))
            verb = "generated"

        spine = opf.find(f"{{{OPF_NS}}}spine")
        if spine is not None:
            spine.set("toc", item_id)
        book.opf_modified = True

        book.ncx_document = build_ncx_document(book, entries, generated=True)
        book.toc_generated = True
        book.ncx_href = href
        book.ncx_modified = True

        report.add(
            book.package_path or "content.opf",
            f"toc.ncx {verb}",
            f"{'Filled in' if verb == 'regenerated' else 'Created'} {href!r} "
            f"from {len(entries)} detected top-level chapter/part entries.",
        )

    # -----------------------------------------------------
    # nav.xhtml
    # -----------------------------------------------------

    def _add_nav(self, book, entries, report):
        opf = getattr(book, "opf_document", None)
        if opf is None:
            return
        manifest = opf.find(f"{{{OPF_NS}}}manifest")
        if manifest is None:
            return

        existing_hrefs = {i.href for i in book.manifest}
        existing_ids = {i.id for i in book.manifest}
        href = self._unique(existing_hrefs, "nav.xhtml", "nav{n}.xhtml")
        item_id = self._unique(existing_ids, "nav", "nav{n}")

        item = etree.SubElement(manifest, f"{{{OPF_NS}}}item")
        item.set("id", item_id)
        item.set("href", href)
        item.set("media-type", NAV_MEDIA_TYPE)
        item.set("properties", "nav")
        book.manifest.append(
            ManifestItem(id=item_id, href=href, media_type=NAV_MEDIA_TYPE, properties="nav")
        )
        book.opf_modified = True

        base = PurePosixPath(book.package_path).parent
        book.new_files[str(base / href)] = build_nav_bytes(book, entries, generated=True)
        book.toc_generated = True

        report.add(
            book.package_path or "content.opf",
            "nav.xhtml generated",
            f"Created {href!r} from {len(entries)} detected top-level chapter/part entries.",
        )

    def _unique(self, existing, first, template):
        if first not in existing:
            return first
        n = 1
        while template.format(n=n) in existing:
            n += 1
        return template.format(n=n)
