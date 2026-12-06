"""
gui.overview_view

Builds the data the Overview tab renders (Phase 1 of
the old GUI redesign plan in git history): a short summary of what the book contains
with anything bad marked red, then six categorized boxes that hold the
detail. Read-only. Nothing here changes a book.

Everything shown already exists elsewhere in the tool, so this module
only arranges it:

- Facts and the "Details" lines come from the same analysis_report the
  old Analysis tab reads, through gui.analysis_view's three builders.
- Fix counts come from each repair module's own analyze(), the same
  numbers the Repair tab shows beside its checkboxes. The caller passes
  them in as `module_reports` ({module attr: {"count", "issues"}}), so
  this file never has to run a module itself and the result can be
  cached.
- "Needs your review" counts come from the same lists the Review tab
  renders.

The result is a plain dict of strings, numbers and lists, so the whole
page can be cached as JSON in the session folder.

Red means "will cause trouble in a reader" (see the plan's red list).
Cosmetic untidiness is shown as a count without color.
"""
from __future__ import annotations

from gui import analysis_view

# Box order is display order. Each box lists the analysis sections that
# feed it, and the repair modules behind it (in the Repair tab's own
# pipeline order, so the two views read the same way).
BOXES = [
    {
        "key": "metadata",
        "title": "Metadata and Cover",
        "sections": ["Book Metadata", "Metadata Mismatches", "Cover Image"],
        "modules": ["title_cleanup", "metadata_repair", "identifier_repair", "author_initials", "cover_repair"],
    },
    {
        "key": "structure",
        "title": "Structure and Navigation",
        "sections": ["Book Structure", "Structure", "Table of Contents"],
        "modules": ["chapter_markup", "chapter_title_cleanup", "toc_cleanup", "dead_link_repair", "toc_generation", "contents_page_expand", "header_spacing_repair", "extra_page_break_repair"],
    },
    {
        "key": "text",
        "title": "Text and Typography",
        "sections": [
            "Typography", "Paragraphs", "Scene Breaks", "Whitespace", "Ellipsis",
            "Apostrophes", "Project Gutenberg Boilerplate",
            "Possessive Candidates", "Possible Truncation",
        ],
        "modules": [
            "gutenberg_repair", "running_title_repair", "linebreak_repair", "paragraph_repair",
            "div_paragraph_repair", "blockquote_paragraph_repair", "scene_break_repair", "scene_opener_repair", "scene_marker_repair", "lost_letter_repair", "hyphen_leftover_repair", "recurring_name_repair", "glued_word_repair", "ellipsis_repair", "apostrophe_repair", "quote_style_repair", "opening_quote_repair", "page_title_repair", "whitespace_repair",
        ],
    },
    {
        "key": "styling",
        "title": "Styling and Fonts",
        "sections": ["CSS", "Span Soup", "Possible Decorative Color", "Possible Decorative Font"],
        "modules": ["color_repair", "font_repair", "body_variant_repair", "paragraph_spacing_repair", "line_height_repair", "reader_settings_repair", "class_cleanup_repair", "span_cleanup_repair", "bold_text_repair", "unused_css_repair", "paragraph_indent_repair", "text_size_repair", "stylesheet_dedupe_repair"],
    },
    {
        "key": "images",
        "title": "Images",
        "sections": ["Images"],
        "modules": ["image_repair"],
    },
    {
        "key": "files",
        "title": "Files and Packaging",
        "sections": ["File Contents", "Files & Packaging"],
        "modules": ["epub3_upgrade", "junk_file_repair"],
    },
]

# Plain-language names for the repairs, so the main view never shows a
# module name like "Ellipsis Normalizer". The Advanced box shows the
# real names alongside.
PLAIN_NAMES = {
    "gutenberg_repair": "Remove Project Gutenberg boilerplate",
    "extra_content_removal": "Remove ads and other pages that are not part of the book",
    "running_title_repair": "Remove repeated page headers",
    "linebreak_repair": "Remove stray line breaks",
    "paragraph_repair": "Tidy paragraphs",
    "chapter_markup": "Mark up chapter headings",
    "chapter_title_cleanup": "Tidy chapter titles",
    "toc_cleanup": "Tidy the table of contents and empty pages",
    "dead_link_repair": "Fix dead links",
    "epub3_upgrade": "Upgrade to EPUB 3",
    "toc_generation": "Build a table of contents",
    "header_spacing_repair": "One blank line above and 2 to 5 below chapter headers, all styled alike",
    "scene_break_repair": "Standardize scene breaks",
    "scene_opener_repair": "Mark scene changes that open with capitals",
    "scene_marker_repair": "Show every scene break as a centered marker (the book's own, else * * *) with space around it",
    "body_variant_repair": "Give stray body paragraphs the same line height as the rest",
    "class_cleanup_repair": "Remove class names no style uses",
    "div_paragraph_repair": "Turn paragraphs written as div tags into real paragraphs",
    "opening_quote_repair": "Restore a dropped opening quote on a chapter's first paragraph",
    "contents_page_expand": "Add the missing chapters to the book's own contents page",
    "blockquote_paragraph_repair": "Turn story paragraphs written as blockquotes back into normal paragraphs",
    "unused_css_repair": "Remove style rules for classes no page uses",
    "span_cleanup_repair": "Remove span tags that do nothing",
    "bold_text_repair": "Remove bold from a book that is bold throughout",
    "reader_settings_repair": "Leave indents, spacing, justification, margins and hyphenation to the reading app",
    "line_height_repair": "Remove a tight fixed line height so your reader's spacing applies",
    "stylesheet_dedupe_repair": "Share one stylesheet instead of a copy in every page",
    "junk_file_repair": "Remove leftover junk files and duplicate pictures",
    "lost_letter_repair": "Put back a lost letter (\"hil s\" to \"hills\")",
    "hyphen_leftover_repair": "Join words split by a leftover hyphen",
    "recurring_name_repair": "Fix names a bad scan spelled wrongly in a few places",
    "glued_word_repair": "Put the space back in words a bad scan ran together",
    "paragraph_spacing_repair": "Remove the gap between indented paragraphs",
    "paragraph_indent_repair": "Add paragraph indents where the book has none",
    "text_size_repair": "Fix text that shows too large or small in some apps",
    "extra_page_break_repair": "Remove extra page breaks that cause blank pages before chapters",
    "image_repair": "Fix broken images",
    "cover_repair": "Fix the cover declaration",
    "color_repair": "Remove decorative text colors",
    "font_repair": "Remove decorative fonts",
    "ellipsis_repair": "Standardize ellipses",
    "apostrophe_repair": "Restore missing apostrophes",
    "page_title_repair": "Replace placeholder page titles such as Unknown",
    "quote_style_repair": "Make straight quotes curly in books that use curly quotes",
    "whitespace_repair": "Clean up spacing",
    "title_cleanup": "Clean up the title, author name and summary",
    "metadata_repair": "Sync metadata with Calibre",
    "identifier_repair": "Standardize identifiers",
    "author_initials": "Fix author initials",
}

# Which box a "bad" fact belongs to, so the box header can show it.
FACT_BOX = {
    "cover": "metadata",
    "toc": "structure",
    "chapters": "structure",
    "names": "metadata",
    "calibre": "metadata",
    "dead_links": "structure",
    "empty_pages": "structure",
    "images": "images",
    "truncation": "text",
    "encoding": "text",
}


# A fix with thousands of findings (every missing apostrophe in a long
# novel) would make the page enormous, so each "What's being fixed?"
# list shows the first few and says how many more there are. The full
# list is still on the Repair tab and in the CLI's --details output.
MAX_LISTED = 25


def _listed(issues: list) -> tuple[list, int]:
    shown = [{"location": i["location"], "description": i["description"]} for i in issues[:MAX_LISTED]]
    return shown, max(0, len(issues) - MAX_LISTED)


def _plural(n: int, word: str, plural: str | None = None) -> str:
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def _issues_in(report: dict, *categories_starting_with: str) -> list:
    """Cached module findings whose category starts with any given text."""
    found = []
    for issue in (report or {}).get("issues", []):
        category = issue.get("category", "")
        if any(category.startswith(prefix) for prefix in categories_starting_with):
            found.append(issue)
    return found


def _fact(key, label, value, bad=False):
    return {"key": key, "label": label, "value": value, "bad": bad}


# The page labels that mean "not part of the book itself", with the words
# used for them on the Overview (singular, plural).
_EXTRA_PAGE_NAMES = (
    ("advertisement", "advertisement", "advertisements"),
    ("newsletter sign-up", "newsletter sign-up", "newsletter sign-ups"),
    ("books by the author", "\"Also by\" page", "\"Also by\" pages"),
    ("teaser chapter", "teaser chapter", "teaser chapters"),
)


def extra_page_counts(ar) -> list:
    """[(singular, plural, count)] for each kind of extra page the
    front/back matter analysis found in this book, in a fixed order."""
    chapters = getattr(getattr(ar, "frontmatter", None), "chapters", None) or []
    out = []
    for label, singular, plural in _EXTRA_PAGE_NAMES:
        count = sum(1 for m in chapters if m.label == label)
        if count:
            out.append((singular, plural, count))
    return out


def extra_page_summary(ar) -> str:
    """One line for the Overview, such as "2 advertisements, 1 newsletter
    sign-up". Empty when the book has none."""
    return ", ".join(_plural(count, singular, plural) for singular, plural, count in extra_page_counts(ar))


def build_extra_content(kinds, needed_rank: int) -> dict:
    """The Overview's "Extra content" box, as plain data: one entry per
    kind of page that is not part of the book that this book has.
    `kinds` is modules.extra_content_removal.survey(); `needed_rank` is
    the confidence a page needs to be removed without a person looking
    (2 high, 1 medium). "sure" counts the pages that reach it; the rest
    are only suggestions, decided on the Review tab. Whether a kind is
    switched on is worked out when the page is shown (a person's own
    choices live in the session, not in this cached data)."""
    from ebook_fix.modules.extra_content_removal import rank_of

    categories = []
    for kind in kinds:
        pages = [
            {
                "href": p["href"], "confidence": p["confidence"], "words": p["words"],
                "first_words": p["first_words"], "sure": rank_of(p["confidence"]) >= needed_rank,
            }
            for p in kind["pages"]
        ]
        categories.append({
            "switch": kind["switch"], "one": kind["one"], "many": kind["many"],
            "default_on": bool(kind["on"]), "count": len(pages),
            "sure": sum(1 for p in pages if p["sure"]), "pages": pages,
        })
    return {"categories": categories}


def _build_facts(ar, module_reports) -> list:
    s = ar.summary
    merged = ar.merged_core_fields
    facts = []

    # Cover
    cover = ar.cover
    if not cover.declared:
        facts.append(_fact("cover", "Cover", "none", True))
    elif cover.meta_id_dangling or not cover.exists_in_archive:
        facts.append(_fact("cover", "Cover", "declared, but the file is missing", True))
    elif cover.mismatched_declarations:
        facts.append(_fact("cover", "Cover", "present, but the declarations disagree", True))
    else:
        facts.append(_fact("cover", "Cover", "yes"))

    # Table of contents
    toc = ar.toc
    tidy = _issues_in(
        module_reports.get("toc_cleanup"),
        "Blank contents label", "Duplicate contents entry", "Contents entry",
    )
    if not toc.source:
        facts.append(_fact("toc", "Table of contents", "none", True))
    else:
        entries = _plural(s.toc_entry_count, "entry", "entries")
        problems = []
        if toc.broken_link_count:
            problems.append(_plural(toc.broken_link_count, "broken link"))
        if tidy:
            problems.append("needs tidying")
        facts.append(
            _fact("toc", "Table of contents", entries + (f" ({', '.join(problems)})" if problems else ""), bool(problems))
        )

    # Chapters
    seq = ar.chapters.best_sequence
    if seq:
        facts.append(_fact("chapters", "Chapters", f"{seq.length} found"))
    else:
        facts.append(_fact("chapters", "Chapters", "none found", True))

    # Extra pages: pages that are not part of the book itself. Shown only
    # when there are some. Not red: nothing is wrong, they are just labeled.
    extras = extra_page_summary(ar)
    if extras:
        facts.append(_fact("extra_pages", "Extra pages", extras))

    # Title and author
    name_problems = []
    if _issues_in(module_reports.get("title_cleanup"), "Filename-style title"):
        name_problems.append("title looks like a filename")
    if _issues_in(module_reports.get("title_cleanup"), "Series tag"):
        name_problems.append("title has the series written in it")
    if _issues_in(module_reports.get("title_cleanup"), "Author name"):
        name_problems.append("author is stored as \"Last, First\"")
    if name_problems:
        facts.append(_fact("names", "Title and author", ", ".join(name_problems), True))
    else:
        facts.append(_fact("names", "Title and author", "look right"))

    # Language
    language = merged.language.display_value
    facts.append(_fact("language", "Language", language or "not set"))

    # Fixed-layout pages (spec-declared). The engine skips its risky
    # repairs on these, so say so rather than leave it a surprise.
    if getattr(getattr(ar, "layout", None), "confirmed_fixed_layout", False):
        facts.append(_fact("layout", "Layout", "fixed-layout; some repairs are skipped to protect the pages"))

    # Series (only when set)
    series = merged.series.display_value
    if series:
        index = merged.series_index.display_value
        facts.append(_fact("series", "Series", series + (f", book {index}" if index else "")))

    # Library
    facts.append(
        _fact(
            "library", "Library",
            "Calibre-managed" if ar.calibre_context.is_calibre_managed else "standalone file",
        )
    )

    # Only shown when something is wrong.
    mismatches = analysis_view._metadata_mismatch_lines(merged, ar.merged_identifiers)
    if mismatches:
        facts.append(
            _fact("calibre", "Calibre record", f"disagrees with the book on {_plural(len(mismatches), 'item')}", True)
        )

    dead = (module_reports.get("dead_link_repair") or {}).get("count", 0)
    if dead:
        facts.append(_fact("dead_links", "Dead links", f"{dead} in the text", True))

    empty = _issues_in(module_reports.get("toc_cleanup"), "Empty page")
    if empty:
        facts.append(_fact("empty_pages", "Empty pages", f"{_plural(len(empty), 'file')} in the reading order", True))

    broken_images = ar.images.broken_image_count + ar.images.missing_manifest_image_count
    if broken_images:
        facts.append(_fact("images", "Images", f"{_plural(broken_images, 'broken reference')}", True))

    if ar.paragraphs.dangling_ending_count:
        facts.append(
            _fact("truncation", "Possible truncation", f"{_plural(ar.paragraphs.dangling_ending_count, 'spot')}", True)
        )

    if ar.typography.total_mojibake:
        facts.append(_fact("encoding", "Text encoding", f"{_plural(ar.typography.total_mojibake, 'garbled character group')}", True))

    return facts


def build_overview_page(book, ar, module_reports, module_labels, module_enabled, review_counts, filename, module_skipped=frozenset()) -> dict:
    """The whole Overview page as one JSON-friendly dict.

    module_reports: {attr: {"count": int, "issues": [{"location", "category", "description"}]}}
    module_labels:  [(attr, real module label)] in pipeline order
    module_enabled: {attr: bool} from the config file
    review_counts:  {"structure": n, "text": n, "styling": n} items a person has to decide
    module_skipped: repairs the engine will skip on this book (fixed-layout guard)
    """
    s = ar.summary
    merged = ar.merged_core_fields
    facts = _build_facts(ar, module_reports)

    # ---- header ----
    header = {
        "title": merged.title.display_value or filename,
        "author": merged.author.display_value or "",
        "line": " | ".join(
            part for part in (
                f"EPUB {s.epub_version}" if s.epub_version else "EPUB",
                f"{s.total_word_count:,} words",
            ) if part
        ),
    }

    # ---- findings by analysis section ----
    problems_by_section: dict = {}
    for section in analysis_view.build_issues(ar) + analysis_view.build_manual_review(ar):
        problems_by_section.setdefault(section.title, []).extend(section.lines)
    details_by_section: dict = {}
    for section in analysis_view.build_overview(ar):
        details_by_section.setdefault(section.title, []).extend(section.lines)

    labels = dict(module_labels)

    boxes = []
    ready_modules = 0
    ready_changes = 0
    for spec in BOXES:
        found = []
        for title in spec["sections"]:
            lines = problems_by_section.get(title, [])
            if lines:
                found.append({"title": title, "lines": lines})
        details = []
        for title in spec["sections"]:
            lines = details_by_section.get(title, [])
            if lines:
                details.append({"title": title, "lines": lines})

        fixes = []
        for attr in spec["modules"]:
            report = module_reports.get(attr) or {"count": 0, "issues": []}
            if not report["count"]:
                continue
            skipped = attr in module_skipped
            will_run = bool(module_enabled.get(attr, True)) and not skipped
            shown, more = _listed(report["issues"])
            fixes.append({
                "attr": attr,
                "name": PLAIN_NAMES.get(attr, labels.get(attr, attr)),
                "module_label": labels.get(attr, attr),
                "count": report["count"],
                "enabled": will_run,
                "skipped": skipped,
                "issues": shown,
                "more": more,
            })
            if will_run:
                ready_modules += 1
                ready_changes += report["count"]

        problems = sum(1 for f in facts if f["bad"] and FACT_BOX.get(f["key"]) == spec["key"])
        fix_changes = sum(f["count"] for f in fixes if f["enabled"])
        review = review_counts.get(spec["key"], 0)

        if problems:
            summary = _plural(problems, "problem")
        elif fix_changes:
            summary = _plural(fix_changes, "fix", "fixes")
        else:
            summary = "nothing found"
        if review:
            summary += f", {review} to review"

        boxes.append({
            "key": spec["key"],
            "title": spec["title"],
            "summary": summary,
            "red": problems > 0,
            "found": found,
            "details": details,
            "fixes": fixes,
            "review": review,
        })

    review_total = sum(review_counts.values())
    advanced = []
    for attr, label in module_labels:
        report = module_reports.get(attr) or {"count": 0, "issues": []}
        shown, more = _listed(report["issues"])
        advanced.append({
            "attr": attr,
            "label": label,
            "plain": PLAIN_NAMES.get(attr, label),
            "count": report["count"],
            "enabled": bool(module_enabled.get(attr, True)) and attr not in module_skipped,
            "skipped": attr in module_skipped,
            "issues": shown,
            "more": more,
        })

    return {
        "header": header,
        "facts": facts,
        "red_count": sum(1 for f in facts if f["bad"]),
        "ready_modules": ready_modules,
        "ready_changes": ready_changes,
        "review_total": review_total,
        "boxes": boxes,
        "advanced": advanced,
    }
