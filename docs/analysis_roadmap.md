# Analysis Roadmap

The dated record of what was built or fixed, newest at the bottom, with
what was checked and what the results were. What is still open lives in
`docs/future_plans.md`.

## Where things stand

- **Chapter detection and splitting.** Follows three cases: a book with a
  contents list and chapter markers is left alone, a book with markers
  but no contents list gets a generated one and is split, and a book with
  neither gets best-effort candidates that go to the Review tab. A split
  needs a corroborated boundary. Omnibus books split into separate books.
- **Interface.** The browser tool has Overview, Metadata, Review (shown only
  when something needs a choice) and Before / After tabs, plus Browse,
  Fix This Book and the split page. Every repair is also available on the command line.
- **Conversions.** MOBI, AZW3/KF8, FB2 and HTML all become EPUB through
  one shared builder.

## Removed planning docs

The plan docs for finished work were removed once the work was done. The
full text stays in git history:

- Removed 2026-10-26 (see "Plan docs closed out"): `git show ba860ba:docs/<file name>`.
- Removed 2026-11-03: `gui_plan.md`, `xhtml_recoder_plan.md`,
  `CSS_ANALYZER.md` and `CSS_WORKFLOW.md`, via `git show 874c5c2:docs/<file name>`.
  The splitting design record is the most worth rereading in
  `xhtml_recoder_plan.md`.

Open ideas from those docs were moved to `docs/future_plans.md`.

## Done: Contents page detection and filtering (2026-09-15)

Detects in-body Contents/TOC listings (plain-text chapter name lists with
no links) to prevent false-positive chapter-split suggestions. Added
`_is_contents_page()` function to chapters.py using multi-signal detection:
filename hints (toc, contents, table, etc.), text pattern analysis (short
lines, no links, chapter-name-like patterns), and confidence gating. Tested
across all 18 sample books with zero false positives on narrative content.
Case 3 detection now correctly skips Contents pages, fixing MM21 false
positive that was triggering on its plain-text "One, Two, Three..." chapter
list.

## Done: Extended TOC corroboration to PART nodes (2026-09-15)

Previous TOC matching only checked CHAPTER nodes, leaving Part/Book/Volume
structures without corroboration signals. Extended `apply_toc_corroboration()`
and `apply_anchor_corroboration()` to match both CHAPTER and PART nodes against
TOC and anchor links. Added `_walk_structure_nodes()` helper to iterate over
both node types. Result: increased CORROBORATED boundaries across sample books
(now 102/374 have CORROBORATED confidence, up from 0).

## Done: Split verification module (2026-09-15)

Built comprehensive pre-split verification system in new `split_verification.py`
module. Performs 4 critical checks before applying chapter splits:
1. Boundary confidence - ensures 80%+ CORROBORATED (SAFE), 50-80% (REVIEW), <50% (UNSAFE)
2. Word count preservation - detects false-positive chapters (under 10 words)
3. No orphaned elements - checks for tables/lists/blockquotes split across boundaries
4. Chapter completeness - verifies contiguous chapter sequence with no gaps

Produces detailed `SplitVerification` reports with overall level (SAFE/REVIEW/UNSAFE)
and per-check pass/fail status. Results across 18 sample books: 8 SAFE, 8 REVIEW, 
2 UNSAFE. SAFE books can auto-split without review; REVIEW books should have human
check; UNSAFE books need investigation. Verification results guide user decisions
on whether to auto-split or require review before applying changes.

## Done: Improved structural cleanliness check (2026-09-15)

Modified `apply_structural_cleanliness_check()` to avoid false positives when a
chapter marker element's own CSS class contains footnote keywords (e.g.,
`<span class='footnote_number'>`). The fix: only check parent ancestors for
footnote/endnote blocks, not the marker element itself. A formatted chapter
number styled with "footnote_number" class is common and safe; only an actual
chapter marker INSIDE a footnote block should fail this check. Result:
OmnibusExample jumped from 23 NEEDS_REVIEW to 23 CORROBORATED. Overall impact:
+23 CORROBORATED, -23 NEEDS_REVIEW (40 → 17).

## Done: Heading tag hierarchy consistency detection (2026-09-15)

Detects and boosts confidence for boundaries that use semantic heading tags
(h1-h6) in a consistent pattern. Added `heading_level` field to `ChapterCandidate`
to extract the heading tag number (1-6). New `apply_heading_hierarchy_consistency()`
function checks if 80%+ of confirmed boundaries have heading tags AND form coherent
transitions (e.g., all h1, or h1→h2→h1, but not random jumps like h1→h5).
Result: GutenbergText-ChapterSplit jumped from all SEQUENCE_ONLY to all CORROBORATED
(35 boundaries). Wired into confidence pipeline after CSS hint check.

## Done: Context-aware content length checking (2026-09-15)

Modified `apply_content_length_check()` to recognize short-chapter books vs.
stray headings. If 80%+ of chapters are under the minimum word threshold,
the check is relaxed from "must meet minimum" to "must have some content"
to avoid falsely flagging intentionally-brief chapters. Result: MM5_Complete
went from 28 NEEDS_REVIEW (all flagged as "too short") to 28 SEQUENCE_ONLY
(correct - they're in sequence, just without external corroboration).

## Done: Anchor link specificity scoring (2026-09-15)

Boundaries referenced by 3+ internal cross-reference links receive implicit
corroboration credit (indexes, "see Chapter X" links, etc.). Added `anchor_link_count`
field to `BoundaryEvidence` to track link multiplicity. New `apply_anchor_specificity_boost()`
function marks boundaries with 3+ links as having synthetic anchor corroboration.
Wired into pipeline after anchor matching. Useful for books with extensive internal
referencing but not currently moving many boundaries (CrossReferences-Synthetic
only gained 5, likely needing more reference links).

## Done: CSS hint consistency detection (2026-09-15)

Added confidence signal for boundaries whose CSS hints (class/id containing
'chapter', 'title', 'heading') are consistent across a detected sequence.
If 80%+ of confirmed boundaries have matching CSS hints, all are marked
`css_hint_consistent=True`, boosting confidence even without TOC/anchor
matches. Useful for well-formed HTML books with systematic class names on
chapter markers. Wired into the confidence pipeline as a corroboration signal
alongside TOC and anchor matching. New field `css_hint_consistent` added to
`BoundaryEvidence`, and `has_corroboration` property updated to include it.

## Done: Front/back matter classification

First item off this list, picked up right after this doc was written.

- New `ebook_fix/frontmatter.py`, feeding into the same single
  analyzer pass (`analyzer.py` now runs chapter and frontmatter
  analysis before its per-chapter loop instead of after, since the
  loop's thin-chapter check needed the zone/label answer).
- Zones (front/back/main) are anchored on `chapters.py`'s own
  confirmed chapter sequence -- if no sequence was confirmed at all,
  every entry falls back to zone "unknown" rather than guessing from
  position alone, on purpose (see the module's own docstring on why).
- Labels (title page, copyright page, dedication, epigraph, table of
  contents, acknowledgments, afterword, about-the-author, colophon)
  come from two independent signals per spine entry: the page's own
  text (trusted first) and its filename (a fallback hint, since
  filename conventions vary by conversion tool). Falls back to a
  zone-only label ("front matter" / "back matter") when neither
  signal fires but a zone is known.
- Immediate payoff realized: `AnalysisReport` now carries both
  `thin_chapters` (unchanged, still every thin chapter) and
  `unexplained_thin_chapters` (thin chapters NOT explained by being
  classified front/back matter). `engine.py`'s "Thin/Empty Chapters"
  issue count now uses the unexplained list, with the explained count
  called out separately instead of silently dropped. Verified across
  all five sample books: BrokenSentences, GutenbergText-ChapterSplit,
  RunTogetherText, and Watermarks-SmallChapterNumbers each went from
  reporting 1-2 "thin chapters" that were actually just a title page
  and/or copyright page, to reporting 0 unexplained (with the
  explained ones still visible in `--details`). ChaptersMisaligned
  correctly still flags its 3 genuinely thin main-content chapters as
  unexplained, while its title page and 5 back-matter pages are
  explained.
- `book.chapters` loads in manifest order, not spine order (the same
  bug noted under "physical chapter splitting" below) -- this module
  builds its own spine-ordered list locally via `book.spine` rather
  than waiting on that fix, since zone detection needs real reading
  order.
- Not done yet: no repair module built on top of this -- it's
  analysis only for now, per the "picked up next" plan. TOC/nav
  consistency (above) is the natural next consumer of this data.

## Done: confidence improvements for frontmatter labeling and CSS class-mapping (2026-08-27)

Picked up as part of a broader "make the tool more automatic" push --
Jacob named three areas: chapter detection, CSS mapping, and
front/back matter labeling. This pass covers the second two; chapter
detection confidence is scoped separately below, under "Next."

**Front/back matter (`frontmatter.py`):**
- New `PUBLISHER` label (publisher/imprint pages -- "published by",
  "an imprint of", "a division of", or an exact match against the
  book's own `metadata.publisher`), plus href hints for
  "publisher"/"imprint" filenames.
- Filename-hint confidence is no longer flatly "medium" -- an exact
  filename match (`titlepage.xhtml`, stem == hint) is now "high";
  a hint merely appearing inside a longer/irregular filename stays
  "medium".
- New title-page corroboration: a short page whose text contains
  words from the book's own metadata title AND creator is "high"
  confidence; either alone is "medium". Catches title pages a
  conversion tool didn't name helpfully and gave no copyright-style
  boilerplate either (previously fell through to a generic, low-value
  "front matter" label).
- Bug fix along the way: `_chapter_text` (this module's own text
  extraction, not shared with other modules) was pulling in
  `<style>`/`<script>` text via `itertext()`, which could
  accidentally satisfy the new metadata-word match against ordinary
  CSS property values (a book titled "...Op Center" false-matched
  "text-align: center"). Now skips both tags' own text.
- Verified across all ten sample books: no label regressed, several
  upgraded from a generic zone-only label or a "medium" guess to a
  specific, high-confidence one (e.g. `BrokenSentences.epub`'s
  garbled-but-real title page, `Watermarks-SmallChapterNumbers.epub`'s
  publisher/imprint page).

**CSS class-mapping (`class_map.py`):**
- New "dominant class" signal for body-text: a class covering at
  least half of every `<p>` in the whole book (`DOMINANT_P_SHARE`) is
  now "high" confidence regardless of raw usage count, replacing a
  flat "20+ uses = medium" threshold that penalized short books with
  an otherwise completely clear single body-text class.
- chapter-heading promoted to "high" (from "medium") when a
  paragraph-tag candidate is centered AND oversized AND bold all at
  once, rather than any one of the three alone.
- Verified against all ten sample books plus a full `repair` pass on
  each: the obvious single body-text class in
  `RunTogetherText.epub`/`BrokenSentences.epub`/etc. now reads "high"
  while genuine minor variants (a 1-use `.calibre2`, `War and
  Peace`'s `.footnote`/`.poem`) correctly stayed low/medium. No
  existing high/medium guess changed, and `map-css --write-mapping`
  output was re-checked to confirm the new "high" guesses flow
  through into the generated mapping file correctly.

**Noted but not fixed this pass:** while checking `WarPeace-GoodCopy.epub`
for regressions, `map-structure`/frontmatter zoning showed its
"FIRST EPILOGUE" section (which restarts chapter numbering at
"CHAPTER I") landing in the back-matter zone, since it falls after
`chapters.py`'s last confirmed chapter. That's real main content
mis-zoned, not a frontmatter labeling bug -- it's a chapter-detection
gap (multi-part books that restart numbering), and belongs with the
chapter-detection confidence work below rather than being patched
here.

## Done: map-css cross-referenced with chapters.py/frontmatter.py (2026-08-28)

Follow-up to the Part/Book/Volume sequence validation work in
`xhtml_recoder_plan.md` the same day -- Jacob asked what else could
raise confidence across the detection/mapping modules, picked this
one next. Until now, `class_map.py`'s role-guessing ran completely
blind to two other analyses this same tool already runs -- it guessed
"chapter-heading" or "body-text" purely from a class's tag/style
footprint, never checking whether chapters.py or frontmatter.py had
already settled the same question from independent evidence.

**`build_class_profiles` now takes `chapter_summary`/`frontmatter_summary`**
(optional, matching `analyze_book_frontmatter`'s own existing
lazy-compute-if-not-given convention) and uses them for two checks:

- **Chapter-heading corroboration.** New `ClassProfile.confirmed_chapter_marker_count`/
  `chapter_marker_coverage`: how many of chapters.py's own confirmed
  chapter-start markers a class's elements directly coincide with. A
  class covering at least `CHAPTER_MARKER_COVERAGE_THRESHOLD` (60%) of
  the book's confirmed chapters is promoted straight to "chapter-heading"
  (high confidence), checked in `_guess_role` ahead of every tag/style
  heuristic, since it's strictly stronger evidence -- it comes from a
  sequence chapters.py already validated, not a guess about how a
  heading is likely to be styled. Guarded by dominant_p_share (below)
  so a class that's already the book's dominant body-text class isn't
  promoted just because a handful of its many uses happen to land on a
  chapter's opening paragraph.
- **Body-text share restricted to main-content zone.** New
  `ClassProfile.main_zone_p_count`, and `_guess_role`'s `dominant_p_share`
  check (a class covering at least half of every `<p>` in the book,
  see `DOMINANT_P_SHARE`) is now computed only over pages
  frontmatter.py classified as main content, not the whole book --
  so a front/back-matter page styled differently from the real body
  text (title page, copyright page, acknowledgments) can't dilute or
  skew which class reads as "the" body-text class. Falls back to the
  whole book automatically when frontmatter.py couldn't confirm any
  zones at all (nothing reliable to exclude).

engine.py's `auto-fix` and `repair --class-mapping` paths (both of
which already run the full analyzer first) now pass their existing
`analysis_report.chapters`/`.frontmatter` straight through instead of
letting `build_class_profiles` redundantly recompute either -- one
analysis pass, shared, per this project's core philosophy. The
standalone `map-css` command still has no analyzer pass to reuse, so
it keeps calling `build_class_profiles(book)` with nothing extra to
pass; the new lazy-compute fallback covers it.

**Verified against all ten sample books** (diffed exactly against
each command's own prior-session baseline):
- `map-css`: two real, previously-impossible corrections.
  `RunTogetherText.epub`'s chapter titles turned out to be wrapped in
  `<span class="calibre3">` rather than any heading tag -- a common
  lossy-conversion artifact no tag/style heuristic could ever have
  caught, since spans never trigger the heading checks. 100% chapter-marker
  coverage promoted it correctly from "inline-span" (low) straight to
  "chapter-heading" (high). Six other books picked up a supplementary
  "chapter markers: matches N of..." note on their already-correct
  chapter-heading guess, pure confirmation with no guess change.
  `ChaptersMisaligned.epub` surfaced one interesting edge case worth
  a person's eye later: its dominant body-text class also happens to
  coincide with 92% of confirmed chapter markers (chapters there may
  just be plain paragraphs with no distinct heading class of their
  own) -- correctly *not* promoted, since dominant_p_share caught it,
  but worth a look if that book comes up again.
  `CrossReferences-Synthetic.epub` has no classed elements at all, so
  nothing to check either way.
- `auto-fix`: no crashes on any book; word counts after repair
  byte-for-byte matched the pre-change baseline on every book (a
  class rename doesn't touch text content), and `RunTogetherText.epub`'s
  newly-corrected `.calibre3` class flowed through the whole pipeline
  correctly -- renamed to `chapter-header` throughout, text intact.

**Not done, on purpose:** only a class's *own* elements are checked
against chapters.py's confirmed markers (direct identity match) --
a wrapping element one level up (e.g. `<div class="chapter">` around
an unclassed heading) isn't walked for this, since chapters.py's own
candidate extraction already excludes `div`s and most real-world
books that use a distinct class for the heading put it directly on
the heading-ish tag itself. Worth revisiting if a real book needs it.

## Done: whole-book content coverage check (2026-08-29)

Third item picked off the same "raise confidence" menu from the
`map-css` cross-referencing work above -- this closes
`split_safety_bar.md`'s requirement 6, the one proposal item that
called for a book-wide check rather than a per-boundary one: "before
every boundary, the book's total content has to be accounted for --
nothing silently dropped between confirmed boundaries."

**What it checks (`structure.py`'s new `apply_coverage_check`):** sums
front matter + every confirmed chapter's span (reusing
`apply_content_length_check`'s own `_content_word_count` walk rather
than re-deriving it) + back matter, and compares that total against
the book's actual total word count (every file in `book.chapters`,
summed once). A mismatch sets a new `BookStructure.coverage_ok = False`
and blocks *every* boundary in the book from being split-eligible
(`has_any_split_eligible_boundary` now checks this first) rather than
flagging only the node nearest the gap -- a coverage mismatch is a
finding about the book's underlying *analysis* (a duplicate or
mismatched href somewhere in `book.chapters`, a chapter whose document
failed to parse, or some other quiet inconsistency), not about one
boundary's own evidence, so nothing in the book should be trusted to
split until it's investigated.

New `BookStructure` fields: `coverage_ok` (`None` until checked, or
until there are no confirmed chapters to check coverage of at all),
`coverage_gap_words`, `coverage_notes`. Surfaced in
`format_structure_report`'s output (the `map-structure` command)
right under the existing sequence-margin line.

**Verified:**
- All ten sample books: `coverage_ok` reads `True` ("every word
  accounted for"), confirmed by diffing full `map-structure` output
  before/after -- exactly one new line added per book, nothing else
  changed.
- Two synthetic failure cases built by hand, since no sample book
  currently has a real gap to exercise this against: an href mismatch
  between a confirmed chapter's own href and `book.chapters`'s href
  for that file (the kind of thing a fragment identifier left
  unstripped, or an encoding difference, could cause) and a duplicate
  href in `book.chapters` (two entries claiming the same file, one
  shadowing the other's content in every href-keyed lookup). Both were
  caught correctly -- `coverage_ok` went `False` with an accurate word
  count and gap size, and `has_any_split_eligible_boundary` correctly
  went `False` too.
- Full ten-book regression across `analyze`, `map-structure`,
  `map-css`, `repair`, `auto-fix`, and `split-structure`: no crashes.

**Not done, on purpose:** this verifies *total* coverage, not that
each zone's content is geographically correct -- a bug that
*misplaces* a whole file into the wrong zone (e.g. sweeping an
orphaned middle file into back matter it doesn't belong in) would
currently balance to zero and pass, since nothing is actually lost or
duplicated in aggregate, only misattributed. Requirement 6 as written
is specifically about dropped/duplicated content, which this catches;
correct zone placement would need its own, separate check. Also not
done: `split_chapters`/`apply_split` (the `split-structure` command)
doesn't consume `has_any_split_eligible_boundary` yet -- it's
documented as explicitly out of scope until Phase 5 builds real
split-safety-bar gating, so this pass only makes the signal available
and correct, ready for whenever that gate is built.

## Done: NCX/nav label parsing, reuse, and TOC link validation

Found while investigating a bug report (real-world book, `Deathwatch`
by Robb White, libgen conversion) -- it turned out to be two bugs with
the same root cause, and Jacob confirmed the fix should go further
than just patching those two bugs (see the three goals below).

**Bug report:** running `repair` on a book whose EPUB reader showed
correct chapter names in its table of contents (Cover, Title Page,
Copyright, Dedication, Contents, Chapter 1...17, pulled straight from
the book's `toc.ncx`) resulted in every single entry showing the
same generic label ("Deathwatch," the book title) after repair.

**Root cause, confirmed against the actual file:**

1. `book.toc` was never populated -- `parser.py` had no code anywhere
   that read a book's `toc.ncx` or nav document, so none of a book's
   real, already-correct labels were available in memory for anything
   else to reuse.
2. `epub3_upgrade.py`'s `_chapter_label()` -- which builds the labels
   for the brand-new `nav.xhtml` an EPUB2->3 upgrade generates --
   checked a chapter's own `<head><title>` text FIRST, before checking
   its headings. `Deathwatch`'s converter (a common pattern) stamped
   the same generic `<title>Deathwatch</title>` into every single
   page, cover through chapter 17, so step 1 always found *something*
   and never got to step 2, which would have actually found the right
   answer (every chapter has its own numbered `<h1>` in the body).

**What shipped, covering all three goals confirmed at the planning
stage (reuse first, validate when present, generate when missing --
that last one still open, see "Next" below):**

- `models.py` gained a real `TocEntry` (label, href, nested children)
  and `Book.toc: list[TocEntry]` plus `Book.toc_source` ("ncx", "nav",
  or "" for neither).
- `parser.py` now actually parses the NCX (`navMap`/`navPoint`,
  recursively) and/or the EPUB3 nav document's `<nav epub:type="toc">`
  list (also recursively, for nested `<ol>` sub-sections), preferring
  the NCX when both exist and both parse to something -- an NCX
  navLabel is usually hand-authored or carried over from a real
  source, where a per-page `<title>` is frequently just the book
  title stamped onto every file by a conversion tool. Every href gets
  resolved to the same OPF-relative form the rest of the codebase
  already uses (matching `Chapter.href`), regardless of which
  directory the NCX/nav file itself lives in.
- Fixed the other latent bug this depended on: `book.chapters` loaded
  in manifest order, not spine (reading) order, which `frontmatter.py`
  had already worked around locally rather than waiting on. Chapters
  now load in real spine order directly in `parser.py`; any xhtml file
  the manifest declares but the spine doesn't read (an out-of-flow nav
  document, an orphaned page) still loads, just after every real
  chapter, so nothing silently disappears. Verified this was a
  no-op on all six sample books (manifest order already happened to
  match spine order in each), but it's now correct regardless.
- **Reuse:** `epub3_upgrade.py`'s nav-document generator now checks
  the book's own NCX/nav label for a chapter FIRST, ahead of that
  chapter's own `<head><title>`. Verified against `RunTogetherText`:
  its NCX has exactly one real entry ("Start" -> titlepage.xhtml,
  everything else undetailed), and the repaired `nav.xhtml` now
  carries that exact label through instead of overwriting it, while
  every other chapter (not covered by the source NCX) still falls
  back to the old per-page-title/heading logic same as before --
  confirms the fix reuses real data without fabricating labels that
  don't exist.
- **Validate:** new `ebook_fix/toc.py`, same "analysis, not repair"
  pattern as `css.py`/`paragraphs.py`/`whitespace.py`. Flattens the
  parsed TOC (all nesting levels) and checks each entry's href against
  real chapter hrefs (a "missing file" issue) and, if it has a
  `#fragment`, against the actual `id` attributes present in that
  chapter's document (a "missing anchor" issue). Also reports which
  main-content chapters (per `frontmatter.py`'s zone) aren't
  referenced by the TOC at all. Wired into the single analyzer pass
  (`AnalysisReport.toc`) and into `analyze`'s CLI output: real
  "TOC entries: N (from ncx/nav)" in `[File Contents]` (previously
  always read 0), plus a new `[Table of Contents]` findings section
  for broken links / missing coverage / no-TOC-at-all.
- Regression-verified across all six sample EPUBs: word counts,
  paragraph counts, and chapter-detection results are all unchanged
  from before this work (confirmed by diffing against the old
  manifest-order parser output directly). Ran a full `repair` on all
  six with no failures, and confirmed the already-EPUB3 Cthulhu book
  (which has its own nav document) doesn't get a second one generated.
  None of the sample books' own NCX data has broken links, so the
  "broken TOC links" path is implemented but not yet exercised against
  a real broken example -- worth testing against a book that actually
  has one, next time a good candidate turns up.

## Done: Project Gutenberg boilerplate detection

New `ebook_fix/gutenberg.py`, same "analysis, not repair" pattern as
`frontmatter.py`/`toc.py`. Picked up after looking into two example
books already in `examples/` and finding the two Gutenberg conversion
eras don't look alike at all:

- **Modern "Ebookmaker" format** (`The Call of Cthulhu by H. P.
  Lovecraft.epub`) -- the front disclaimer is a `<header
  class="pg-boilerplate" id="pg-header">` with a `*** START OF THE
  PROJECT GUTENBERG EBOOK ... ***` marker inside it, the back license
  is a `<footer class="pg-boilerplate" id="pg-footer">` with a
  matching `*** END OF ... ***`. The footer is its own whole spine
  file; the header sits at the top of the same file as the real title
  page and story.
- **Older plain-text style** (`GutenbergText-ChapterSplit.epub`, a Tom
  Sawyer text) -- same marker text, but as ordinary untagged `<p>`
  text, and the back matter isn't confined to one file either: the
  `*** END OF...` marker lands mid-file, and the "Small Print" legal
  text carries on into further spine files with no marker of their
  own at all.

What shipped:

- Detection keys off the marker TEXT first (`*** START OF [THIS|THE]
  PROJECT GUTENBERG EBOOK ... ***` / `*** END OF ... ***`, tolerant of
  asterisk/spacing variation), since that's the only signal the older
  conversions have. The modern semantic tags (`pg-header`/`pg-footer`
  ids, `pg-boilerplate` class) are checked as a fast path, and each
  tagged candidate is still classified by the marker text found inside
  it rather than by the class alone -- Ebookmaker stamps the same
  class value on both the header and the footer, so the class by
  itself can't tell front from back.
- `BookGutenbergSummary` records a `front`/`back` `GutenbergMarker`
  (href, detection method, matched marker text, and a live element
  reference for a future repair module to anchor on) plus
  `trailing_back_matter_hrefs` -- every spine entry after the file
  containing the `*** END OF...*** ` marker, folded in as more back
  matter even with no marker of its own. Safe to assume for a
  PG-sourced book: PG's own plain-text source never puts anything but
  its own license after that line.
- Wired into the single analyzer pass (`AnalysisReport.gutenberg`) and
  a new `[Project Gutenberg Boilerplate]` findings section in
  `analyze`'s CLI output (front/back href + detection method,
  `--details` adds the matched marker text and the trailing-file
  list).
- Deliberately does NOT anchor on `frontmatter.py`'s zone
  classification -- confirmed while investigating that Cthulhu is an
  un-chaptered short story, so `frontmatter.py` reports "not
  classified" for it (no confirmed chapter sequence to anchor zones
  on) and would never have caught this on its own.
- Verified across all six sample EPUBs: correctly detects both
  Gutenberg books (front/back, right href, right method for each
  era) and stays silent -- no false positives -- on the four
  non-Gutenberg ones. Confirmed the JSON analysis cache round-trips
  clean (the live `element` reference is dropped by serialize.py the
  same way chapters.py's candidates already are).
- Not covered: the very old (pre-1997) "*END*THE SMALL PRINT!" style
  header some early PG texts use -- noted in the module's own
  docstring as a deliberate scope cut, not an oversight.
- Repair module built on top of this in the next session -- see
  "Done: Project Gutenberg boilerplate removal" below.

## Done: Project Gutenberg boilerplate removal

New `ebook_fix/modules/gutenberg_repair.py`, reading the front/back
`GutenbergMarker` the detector above already found rather than
re-scanning. Also picked up two things the writer/model layer needed
that didn't exist yet, and one correctness fix in the detector itself.

Bug fixed in the detector first: `trailing_back_matter_hrefs` was
sweeping up `toc.xhtml` on the Cthulhu book, treating the book's own
EPUB3 nav document as leftover Gutenberg license text. Cause: the nav
document isn't in `book.spine` at all (manifest-only), but the local
spine-ordering helper still tacks manifest-only entries onto the end
of its list, and the trailing-matter sweep didn't know the difference.
Fixed by restricting that sweep to hrefs that are actually in
`book.spine`.

Removal logic, by case:

- **Front matter** -- always a subtree cut, since both eras put it at
  the top of a file that also holds real content. Walks up from the
  marker/wrapper element to whichever ancestor is a direct child of
  `<body>`, removes that ancestor and everything before it under
  `<body>`. One deliberate guard: if a heading (h1-h6) shows up in
  that leading run, the sweep stops there and leaves it alone. Needed
  because of what turned up testing against the Tom Sawyer example --
  calibre stamps a real `<h1>` book title in from the OPF metadata
  *before* the Gutenberg boilerplate paragraphs even start, and a
  blind "everything before the marker" sweep would have deleted the
  actual book title along with the license text. Verified: the title
  survives, every boilerplate paragraph around it doesn't.
- **Back matter** -- whole-file drop when the marker's file is
  nothing but the license (checked directly: does `<body>` have any
  non-whitespace content besides the marker/wrapper element), subtree
  cut in the other direction otherwise (marker's ancestor and
  everything AFTER it under `<body>`, no heading guard needed since
  nothing legitimate follows an END marker by definition).
  `trailing_back_matter_hrefs` are always whole-file drops.
- Verified against a real edge case worth knowing about: Tom Sawyer's
  back-matter file has the real "CONCLUSION" chapter sitting *before*
  the END marker in the same file. Subtree cut correctly preserved it
  and only removed the trailing "Small Print" text after the marker.

What the writer/model layer needed (didn't exist before this):

- `book.removed_files` (a new field on `Book`) plus matching support
  in `EPUBWriter.save()` -- previously there was no way to drop a file
  from the saved EPUB at all. Editing `book.manifest`/`book.spine` to
  no longer reference a file did nothing to stop the writer from
  copying that file's bytes through untouched, since it iterates the
  *source* zip's own file list. Caught this by inspecting the output
  zip directly rather than trusting a clean `repair` exit code.
- Whole-file removal now also cleans up: the live OPF `<manifest>`/
  `<spine>` elements, `book.manifest`/`book.spine`/`book.chapters`,
  and any `<a href>` in the book's own EPUB3 nav document pointing at
  the removed file (verified: Cthulhu's `toc.xhtml` no longer
  references the dropped footer file after repair).

Verified across both Gutenberg example books: `repair` completes
clean, `validate_epub` passes on both outputs, a word-count diff on
Tom Sawyer shows ~2,367 words removed (matches the size of the
stripped boilerplate), and re-running `analyze` on each repaired book
confirms `gutenberg.detected` is now `False`. Also reran the full
`analyze`/`repair` pass across all six sample EPUBs -- no regressions,
no crashes.

Known, deliberate limitation, not a bug: a legacy NCX (`toc.ncx`)
isn't cleaned up. Confirmed on both repaired books -- `analyze`
correctly reports a "Broken TOC links" entry for each removed file,
always the NCX entry (`THE FULL PROJECT GUTENBERG™ LICENSE` on
Cthulhu, both trailing Tom Sawyer files), never the nav document,
which is cleaned. Cause: `toc.ncx` isn't loaded as an editable
document anywhere in the project yet (only `application/xhtml+xml`
manifest items become `Chapter` objects with a `.document` to edit --
see `parser.py`'s `_load_resources`), so there's nothing to edit
against without adding raw-bytes NCX parsing/editing support, which
is bigger than this module's job. Worth its own follow-up if legacy
NCX books turn out to matter for the collection this gets run against.

## Done: Project Gutenberg boilerplate -- pre-1997 "Small Print" era (2026-09-13)

Raised by Jacob against a new sample he uploaded,
`GutenbergText-HRule.epub`: the existing detector correctly found
nothing wrong with it, but the boilerplate was still there. This
book's conversion era predates the "*** START/END OF ... PROJECT
GUTENBERG EBOOK ***" marker line entirely -- exactly the gap the
original detection docstring already flagged as future work ("the
very old (pre-1997) '*END*THE SMALL PRINT!' style header some early
texts use is NOT covered here"). Jacob's own instinct going in --
keyword scanning near the beginning and end of the book -- turned out
to be exactly right, and is what every piece of this build leans on.

**The shape of the problem, once dug into:** three files. The first
two are ENTIRELY boilerplate front matter with no real content at all
(a disclaimer page, then a donation appeal) -- but each has its own
heading (`calibre_pb_0`, `calibre_pb_1`), because this particular
conversion stamps a heading at every physical page-break, not just at
a real title/chapter start, so the existing single-file heading guard
(designed around one specific observed case -- a real calibre-
injected book title -- see the removal section above) isn't enough on
its own to tell a real title apart from a boilerplate section heading
here. The third file holds the full "Legal Small Print" license text,
immediately followed by the real title and the actual story, ending
with a plain-prose "End of this Project Gutenberg Etext of ..." line
instead of an asterisked one.

**New detection (`ebook_fix/gutenberg.py`):**
- Two new regexes, tried last, only if the modern tag/text tiers found
  nothing: `_SMALL_PRINT_END_RE` (front side -- the small-print
  block's own end, tolerant of the asterisk-placement inconsistency
  PG's own texts don't agree on) and `_OLD_ETEXT_END_RE` (back side --
  "End of [this/the] Project Gutenberg['s] Etext/EBook").
- `leading_front_matter_hrefs` (new field, mirrors the existing
  `trailing_back_matter_hrefs` on the back side): whole spine files
  strictly before the front marker's own file. A file only qualifies
  if it clears two bars, not one -- no heading AND mentions Project
  Gutenberg by name, or its only heading is ITSELF boilerplate-labeled
  ("Information about Project Gutenberg" -- new `_BOILERPLATE_HEADING_RE`,
  matches "project gutenberg"/"small print" in a heading's own text).
  A real-looking title heading ("Goldsmiths Friend Abroad Again")
  fails both, correctly keeping that file out of a blind whole-file
  drop.
- `leading_front_matter_partial` (new field): the case a whole-file
  drop can't handle on its own -- a leading file that HAS a real-
  looking title heading, immediately followed by more boilerplate in
  the same file, with no marker of its own. Only added if the text
  after that heading itself still mentions Project Gutenberg, same
  "confirm before trimming" restraint as everywhere else here rather
  than assuming so just because the file precedes the marker's own.

**New repair (`ebook_fix/modules/gutenberg_repair.py`):**
- `leading_front_matter_hrefs` drops reuse the existing whole-file
  removal mechanism unchanged.
- `leading_front_matter_partial` gets a new forward sweep,
  `_remove_after_heading` -- same mechanics as the back-matter forward
  sweep, just keeping the anchor (the title heading) instead of
  removing it too.
- The single-file heading guard (front-matter backward sweep) got the
  same real-title-vs-boilerplate-heading refinement as the new
  whole-file check above: a heading whose own text matches
  `_BOILERPLATE_HEADING_RE` ("The Legal Small Print") no longer stops
  the sweep, since it isn't a real title the way the guard was
  designed to protect -- confirmed the Tom Sawyer example's real title
  still survives untouched, since "Adventures of Tom Sawyer, By Twain,
  Complete" doesn't match either keyword.

**A real, separate bug this surfaced along the way:** the "End of this
Project Gutenberg Etext..." line, and a good deal of this book's other
boilerplate, turned out to be bare text sitting directly under
`<body>` with no wrapping tag at all -- an `<hr/>`'s tail, in lxml's
text model, not part of any element's own subtree. `_find_marker_element`
only ever searched elements' own `itertext()`, so the best it could do
was match on `<body>` itself, which is useless as a removal anchor
(nothing to walk up further from). Fixed by also checking each
element's own `.tail` and returning the owning element directly when
that's where the match lives.

Finding the right anchor wasn't the whole fix, though: the existing
`_remove_keep_tail` helper's whole job is preserving an removed
element's tail text elsewhere rather than losing it -- exactly wrong
once a sweep has already established everything in that direction is
confirmed boilerplate (both the back-matter forward sweep and the new
leading-partial one already work under that assumption), since it was
actively *rescuing* boilerplate tail text ("Title: Goldsmiths Friend
Abroad Again", hanging off an `<hr/>`) into the surviving document
instead of discarding it. Added `_remove_discard_tail` for exactly
those two sweeps (and the refined single-file heading-guard sweep,
once it started being able to remove a heading too) -- `_remove_keep_tail`
stays as-is for the one case it was always right for (the modern
tag-format wrapper removal, and nav-link cleanup), where the removed
node truly is just a wrapper and its tail is real adjacent content.

**Verified:** `GutenbergText-HRule.epub` end to end -- the disclaimer
file and donation-appeal file both gone entirely, the title-bearing
leading file keeps its title and nothing else, the small-print block
and its own boilerplate-labeled heading are gone from the third file,
the real story is untouched start to finish, and the plain-prose
"End of this Project Gutenberg Etext..." line and everything after it
(a repeated title, a converter credit, a manybooks.net link) are gone
too. Valid XML throughout. Idempotent -- a second `repair` pass makes
zero further changes, byte-identical at the extracted-content level.
Confirmed both existing Gutenberg books (`GutenbergText-ChapterSplit.epub`,
`The Call of Cthulhu`) are completely unaffected -- their real titles
still survive the refined heading guard, their existing removals are
untouched. Full `analyze`/`repair`/`auto-fix` regression across all 14
sample books afterward, no crashes, no regressions.

## Done: split-title TOC entries merged during parsing

Found from a real bug report (Jacob's own book, `Strike Force 11` by
Forest Getter, a calibre conversion). He ran `repair` on a book whose
`toc.ncx` had a real chapter number and a real chapter title, and the
repaired book's table of contents only kept the number ("1.") and
dropped the title ("Tennessee") entirely.

**Root cause:** this book's `toc.ncx` doesn't write one navPoint per
chapter the way `Deathwatch` (the earlier NCX bug report) did -- it
writes TWO consecutive navPoints per chapter, both pointing at the
exact same target: one with just the number ("1."), the next with
just the title ("Tennessee"). Calibre does this whenever a chapter
heading was originally two visual lines in the source (the number on
its own line, the title on the next). `parser.py`'s NCX reader loaded
both as separate, unrelated `TocEntry` objects, so
`epub3_upgrade.py`'s `_toc_label_by_href()` -- which keeps the first
entry it sees per target file -- kept whichever one came first (always
the bare number, since calibre writes it before the title) and
silently threw the other away.

**Fix:** `parser.py._read_toc()` now runs every parsed TOC (NCX or
nav, whichever was used) through a new `_merge_split_labels()` pass
before storing it on `book.toc`. It walks the entries (recursively,
so nested sub-sections aren't skipped) and collapses adjacent
siblings that share the identical href -- same file, same fragment --
into one entry, joining their label text with a space. Only applies
to siblings with no children of their own, so a real structural
parent entry (a Part/Book heading with actual sub-chapters under it)
can never get folded into a neighbor by mistake. This runs once, at
parse time, so every consumer of `book.toc` (the NCX-reuse fix in
`epub3_upgrade.py`, `toc.py`'s link validation, anything built on top
of this later) sees the correct merged label without needing its own
special case for this pattern.

Verified against the actual book: `1.` + `Tennessee` -> `1. Tennessee`,
`II.` + `Notes from the Author` -> `II. Notes from the Author`, and so
on, all the way through the book's 55 numbered chapters. Confirmed via
word-count diff that repaired body text is byte-for-byte identical to
before this fix -- this only changes which label text ends up in
`nav.xhtml`, nothing in the chapters themselves. Regression-verified
across all six sample EPUBs: no crashes, and `nav.xhtml` output is
unchanged on every one of them (none of the sample books happen to use
this split-title pattern, so there was nothing for the merge to catch
-- worth keeping this book, or one like it, in mind as a future sample
if the project ever adds more examples to `examples/`).

## Done: Cover image detection

New `ebook_fix/cover.py`, same "analysis, not repair" pattern as
`toc.py`/`gutenberg.py`, reusing `images.py`'s archive-listing
approach rather than opening the zip a second time. Picked up
straight off this doc's own candidate list, no bug report behind it.

An EPUB can declare its cover two different, independent ways, and
real books commonly carry either one or both:

- EPUB2-style: an OPF `<meta name="cover" content="ID"/>`, where ID
  is a manifest item's id.
- EPUB3-style: the manifest item itself carries
  `properties="cover-image"`.

What gets checked, per book:

- Is a cover declared at all, by either method?
- EPUB2-style: does the id the `<meta>` tag points at actually exist
  in the manifest, or is it dangling (a common leftover from manual
  editing or a lossy conversion)?
- Whichever item ends up as the declared cover, is its media-type
  actually an image?
- Does that file actually exist inside the EPUB zip?
- If both methods are present, do they agree on the same item? A
  stale EPUB2 `<meta>` tag left pointing at an old cover after the
  real one was swapped in via `properties="cover-image"` (or the
  reverse) is exactly the kind of thing that looks fine in one
  reading app and wrong in another.

When both methods are present and agree, or only one is present, the
`properties="cover-image"` item is the one treated as "the" cover for
reporting purposes -- that's the priority reflowable EPUB3 readers
themselves give it, `<meta name="cover">` being the older, EPUB2-only
signal.

Wired into the single analyzer pass (`AnalysisReport.cover`), a new
"Cover image: ..." line in `analyze`'s `[File Contents]` overview
(one line either way: the resolved file and which method declared
it, or what's wrong), and a `[Cover Image]` findings section that
only appears when something's actually off (no declaration at all, a
dangling meta id, a missing file, a non-image media-type, or a
meta/properties mismatch).

Verified across all six sample EPUBs -- each has a valid, resolvable
cover, five via `<meta name="cover">` (all calibre conversions),
Cthulhu via `properties="cover-image"` (its own native EPUB3
structure) -- no false positives, no `[Cover Image]` section printed
on any of them since there was nothing to flag. Also verified against
four synthetic broken cases built by editing a sample book's OPF
directly: a declared cover file removed from the zip, a `<meta>` tag
pointing at an id nothing in the manifest has, no cover declaration
at all, and a `<meta>`/`properties` pair pointing at two different
manifest items -- each produced the expected, specific message rather
than a generic "cover problem" catch-all. Ran a full `repair` across
all six sample books plus Jacob's own `Strike Force 11` afterward with
this module wired into the analyzer pass; no crashes, no change to
any repaired output (this module is read-only, same as the rest of
the analysis layer).

Not done yet, on purpose: no repair module built on top of this. This
was scoped as analysis only, same as everything else on this list
before a repair module gets written against it -- and unlike, say, a
missing TOC, there's no single obviously-correct automatic fix for
"no cover declared at all" (nothing to promote to cover status without
guessing). Worth a decision the next time this gets picked back up:
whether a repair module here should limited to the mechanical cases
(add `properties="cover-image"` to whichever item a dangling/missing
`<meta>` reference should have pointed at, if it's still findable) or
skipped entirely in favor of just surfacing the report.

## Done: Span soup detection

New `ebook_fix/span_soup.py`, same "analysis, not repair" pattern as
the rest of this doc's "Done" entries. Picked up straight off this
doc's own candidate list.

An EPUB can end up with a run of ordinary text buried under two,
three, sometimes five layers of `<span>` that do nothing -- calibre
and similar tools tend to wrap every semantic change (bold, italic,
a TOC entry) in its own span without ever removing the layers
underneath that were already there. Two independent things get
flagged, per book:

1. **Nested wrapper chains** -- a `<span>` whose only child is another
   `<span>`, with no text of its own alongside it. Followed as deep as
   it goes in one pass (each span visited once, so a 5-deep chain is
   one instance, not five overlapping ones). Every level in a chain
   gets checked against two "does this span do anything" signals:
   - **bare**: no attributes at all.
   - **no-op class**: every class on it resolves to a CSS rule that's
     a confirmed no-op (`color: inherit`, `font-size: 1em`, and a
     short hand-picked list of similar identity declarations -- see
     `NO_OP_DECLARATIONS` in the module). Deliberately conservative: a
     class with even one real declaration is left alone.
   A chain where every level is bare/no-op is one that could safely
   collapse to nothing; a chain where only some levels are (a real
   `bold` class wrapping a no-op `calibre3` wrapping the actual text --
   this exact case turned up in `RunTogetherText.epub` during testing)
   still gets reported, just flagged as partially rather than fully
   purposeless, so a future repair module (or a person reading the
   report) can decide how aggressive to be.
2. **Standalone empty spans** -- a `<span>` with no text and no
   element children at all, sitting inert next to real content. Found
   verbatim in Jacob's own `Strike Force 11`: an empty `<span></span>`
   immediately followed by a separate nested chain.

Wired into the single analyzer pass (`AnalysisReport.span_soup`), and
a new `[Span Soup]` findings section in `analyze`'s output (chain
count, how many are fully purposeless, deepest chain found, empty
span count, which CSS classes were confirmed no-op, chapters
affected), with full per-instance detail under `--details`.

One real bug worth flagging for future reference: the first working
version of the DOM walk used `id(element)` to track which spans had
already been consumed by an earlier chain, and undercounted badly as
a result (0 chains found on `RunTogetherText.epub` where 14 were
expected from manual inspection). lxml element objects are proxies
over the underlying C node -- `.iter()` can hand back a fresh proxy
each time, and Python is free to garbage-collect and reuse a proxy's
`id()` for a completely different node once nothing else references
it. Two unrelated spans ended up reporting the same `id()`, which
made the "already seen" check misfire. Fixed by tracking the elements
themselves in a plain `set()` instead -- lxml elements hash and
compare by the identity of their underlying C node, so this is both
simpler and actually correct. Worth remembering for any other module
that walks the tree and needs to remember "have I seen this element
before": elements themselves, never `id()`.

Verified against all six sample EPUBs: `RunTogetherText.epub` (the
only sample with any span nesting at all) correctly finds all 14
chains, one confirmed no-op class (`calibre3`, declared as nothing
but `color: inherit`), and the one standalone empty span; the other
five report nothing, no false positives. Verified against Jacob's own
`Strike Force 11`: 150 nested chains (19 fully purposeless, one chain
5 levels deep), 87 empty spans, and `calibre7` (`font-size: 1em`)
confirmed as a no-op class used throughout the book's table of
contents. Spot-checked a sample of both the fully- and
partially-purposeless chains by hand against the book's own markup;
all correct. Ran a full `repair` across all six sample books plus
Strike Force 11 with this module wired into the analyzer pass; no
crashes, and word-count diffed identical to before this module
existed, since it's read-only, same as the rest of the analysis
layer.

Not done yet, on purpose: no repair module. This was scoped as
analysis only, matching the project's staged approach. A repair
module here would need to decide things this one deliberately leaves
open, most importantly what to do with a chain that's only partially
purposeless -- collapse just the purposeless levels and keep the real
one, or leave the whole chain alone until every level qualifies. That
call is better made once there's a wider variety of real books to
test against, rather than guessing now.

## Done: Orphaned zip files

Reverse of `images.py`'s missing-manifest-image check: that one flags
a manifest entry pointing at a file that doesn't exist, this flags a
file that exists in the archive but no manifest entry (or standard
EPUB container role) points at it.

- New `ebook_fix/packaging.py`, same "analysis, not repair" pattern as
  `toc.py`/`css.py`. Walks the real zip archive's file list and
  compares it against every manifest href (resolved the same way
  `images.py` does) plus `mimetype` and `META-INF/container.xml`,
  which are always expected but never themselves manifest entries.
  Directory entries in the zip are skipped, not flagged.
- Wired into the single analyzer pass (`AnalysisReport.packaging`) and
  into `analyze`'s CLI output as a new `[Files & Packaging]` section
  -- file count, total size, and (with `--details`) the exact path and
  size of each one.
- Analysis only, on purpose, matching the project's staged approach --
  no repair module yet. Deleting an orphaned file outright is a
  reasonable-sounding default but not always correct (see the
  module's own docstring on why this stays report-only for now).
- Verified against all seven sample books: every single one turned up
  the same real, previously-invisible finding -- a leftover
  `META-INF/calibre_bookmarks.txt` that Calibre writes during
  conversion and never lists in the manifest. Nothing legitimately
  manifest-covered (nav document, cover image, NCX, etc.) was ever
  flagged as a false positive, confirmed against the one sample book
  that's already a fully-formed EPUB3 file with all of those present.
- Ran a full `repair` across all seven sample books afterward with no
  failures -- this module is read-only, so no change was expected or
  found in any repaired output.

## Done: scene-break normalization ("* * *" for mid-chapter `<hr>`s) (2026-08-29)

Fourth item off the same "raise confidence" session, but a different
kind of item than the first three -- not a confidence/detection
improvement, a new repair. Queued a while back after Jacob noticed a
real, common conversion artifact: many EPUBs (especially older
Gutenberg-style conversions from a print layout) use a plain `<hr>`
for two very different things that look identical in the markup --
a deliberate mid-chapter pause the author or a print edition marked
with a divider, and a purely decorative separator sitting right next
to a chapter boundary that's already marked some other way. The first
should render as a centered "* * *" (the conventional ebook rendering
of a scene break); the second is just a redundant stray rule and
should be removed outright.

**New analysis module, `scene_breaks.py`:** for every `<hr>` in the
book, checks whether there's real text on both sides before hitting
the nearest chapter boundary (or, if the file has no chapter marker
governing that side, the file's own start/end). Real content on both
sides -> mid-chapter, a genuine scene break. Nothing but blank space
on either side -> chapter-edge, redundant with a boundary that's
already there. Deliberately scoped to a single file at a time -- a
marker in a *different* file than the `<hr>` doesn't change the
calculus, since crossing a file boundary is already itself a fresh
transition.

**New shared module, `text_range.py`:** the four "text between two
points in a document" helpers this needed already existed, verbatim,
inside `structure.py` (built earlier for chapter word-span checks).
Pulled out into their own module rather than reimplemented a second
time -- same reasoning `page_breaks.py`'s own docstring gives for why
it exists as a shared module in the first place. Zero behavior change
confirmed by diffing `map-structure` output across all ten books
before/after the extraction.

**Two real correctness bugs found and fixed by testing against the
sample books, not by inspection alone:**
- A first draft of the "before" check used `structure.py`'s existing
  `text_range` helper directly, which is *inclusive* of its start
  element's own text -- correct for that function's original job
  (a chapter's own heading text legitimately counts toward that
  chapter's word count) but wrong here: it meant an `<hr>` sitting
  immediately after a chapter heading always looked like it had "real
  content before it" (the heading's own label, e.g. "Chapter One"),
  misclassifying it as mid-chapter. Fixed with a new
  `text_range_strictly_after` in `text_range.py`, which excludes the
  start element's own text and only counts what comes after it
  closes.
- Testing against `WarPeace-GoodCopy.epub` surfaced a decorative
  `<hr>` on the title page (between the author byline and a
  "Contents" heading) that had real text on both sides by the literal
  rule above, but obviously isn't a narrative scene break -- fixed by
  skipping any file `frontmatter.py` classifies as front or back
  matter entirely, the same zone data `map-css`'s cross-referencing
  work (above) already leans on. Falls back to checking every file
  when zones can't be confirmed at all.
- Testing against `The Call of Cthulhu` surfaced a second real gap:
  its three internal sections ("1. The Horror in Clay.", etc.) are
  plain styled paragraphs the normal chapter analysis doesn't
  recognize (a case-3 book, see the three-case framework in
  `xhtml_recoder_plan.md`), so all three of that book's genuine
  section-edge `<hr>`s were being called ordinary mid-chapter scene
  breaks -- there was no local marker to check position against.
  Fixed by falling back to `chapters.py`'s own case-3 detection for
  the marker check specifically, when the normal analysis confirmed
  nothing. A much lower-stakes use of that signal than trusting it
  enough to physically split a file (which case-3 candidates are
  never allowed to do) -- a wrong scene-break classification is a
  soft cosmetic miss, not a file cut in the wrong place.

**New repair module, `modules/scene_break_repair.py`:** replaces a
mid-chapter `<hr>` with `<p style="text-align: center;">* * *</p>` in
the same position (tail text preserved); removes a chapter-edge `<hr>`
outright, reusing the same tail-preserving removal convention already
established in `gutenberg_repair.py`. New `SceneBreakRepairConfig`
(`replace_mid_chapter`, `remove_chapter_edge`, both default on),
registered in the pipeline right after Chapter Markup Repair, before
anything text-level -- it only ever touches `<hr>` elements, never
text/tail nodes, and its classification depends on the same chapter-
boundary awareness Chapter Markup's own placement does.

**Verified:**
- 8 hand-built unit tests covering: `<hr>` right after/right before a
  heading, genuinely mid-chapter, at a bare file's start/end with no
  marker at all, mid-file with no marker, three `<hr>`s in one file
  (edge/mid/edge), and a heading followed by a whitespace-only
  paragraph before the `<hr>` (still counts as an edge, not content).
- All ten sample books: seven have no `<hr>` at all; three have real
  findings -- `GutenbergText-ChapterSplit.epub` (8, all mid-chapter),
  `The Call of Cthulhu` (16: 13 mid-chapter, 3 correctly-excluded
  chapter-edge), `WarPeace-GoodCopy.epub` (0, after the title-page
  false positive above was fixed).
- Ran `repair` on Cthulhu end to end: confirmed zero `<hr>` elements
  remain in the output, exactly 13 "* * *" markers inserted (matching
  the 13 mid-chapter findings), and the 3 chapter-edge `<hr>`s are
  gone with no replacement, by directly inspecting the unzipped
  output markup.
- Confirmed idempotent: re-running `repair` on that already-repaired
  output finds nothing left to fix (no `<hr>` left to reclassify).
- Full ten-book regression across `analyze`, `map-structure`,
  `map-css`, `repair`, `auto-fix`, and `split-structure`: no crashes.
  `map-structure`'s whole-book coverage check (above) still reports
  OK on the scene-break-repaired output.

**Not done, on purpose:** a book with `<hr>` used for something other
than a scene break entirely (a few very old conversions use it as a
generic "new page" marker even *within* what's really one continuous
scene) would still get the "* * *" treatment if it happens to have
real content on both sides -- this module can't distinguish authorial
intent, only position relative to chapter structure, which is as far
as `split_safety_bar.md`'s own philosophy of scoping to real, observed
patterns should reasonably go without a real book actually showing
that failure mode.

## Done: Font embedding gaps

Half of this already existed without being surfaced as its own
feature: `css.py` already collected every `@font-face` `src: url(...)`
across a book's stylesheets (`font_face_srcs_referenced`) and could
already tell when one of those pointed at a font that isn't embedded
(`missing_embedded_fonts`) -- it just wasn't in the CLI's issue list
yet. The missing half was the reverse direction: a font that *is*
embedded but that no `@font-face` rule anywhere ever references.

- Added `unused_embedded_fonts` to `BookCSSSummary`, cross-referencing
  every font in `book.fonts` (by full href and by bare filename,
  matching how the existing check already handles path differences)
  against the same `font_face_srcs_referenced` list the missing-font
  check already builds.
- Wired both directions into `analyze`'s `[CSS]` issue list --
  "Missing font file references" was silently computed but unused
  before this, now both it and the new "Embedded fonts never
  referenced by any stylesheet" line show up, with the exact filenames
  under `--details`.
- Known shared scope limitation, noted directly in the code rather
  than solved speculatively: an `@font-face` rule written directly
  into a chapter's inline `<style>` block (rather than a linked
  stylesheet) isn't seen by either direction of this check yet --
  `analyze_inline_chapter_css` doesn't currently collect
  `font_face_srcs` from those blocks. Worth picking up if a real book
  with that pattern turns up.
- Verified with a synthetic book (three embedded fonts: one correctly
  referenced, one with no `@font-face` rule at all, one whose only
  `@font-face` rule pointed at a different, missing file) since none
  of the seven sample books currently embed any fonts to test against
  for real. Both directions came back exactly as expected. Ran a full
  `repair` across all seven sample books afterward with no failures.

## Done: TOC generation when missing (2026-08-30)

The one goal from the original three-part plan that stayed unscoped
until now: a book with no NCX and no nav document with any real TOC
entries at all (`toc_source == ""`) used to just stay that way through
every existing TOC-related module -- `toc.py` only ever validates a
TOC that already exists, and `crossref.py`'s
`generate_missing_ncx_entries` only ever extends an NCX that's already
there. Neither helps a book with nothing at all.

**New shared module, `toc_generate.py`:** builds a nested TocEntry
tree straight from `structure.py`'s own `build_structure()` output --
the same confirmed Part/chapter tree `map-structure` already displays
-- rather than inventing a separate detection pass. Deliberately fed
by `chapters.py`'s normal (case 1/2) `analyze_book_chapters()` only,
never case-3 detection: per the three-case framework, case 3's
detection is intentionally weak and always routed to manual review,
so handing it an authoritative-looking generated TOC would overstate
how sure this actually is. A case-3 book (or one with nothing
confirmed at all) gets an empty entry list here and is left
completely untouched.

Most books this runs against haven't been physically split, so most
entries need a `#fragment` anchor into a file that still holds several
chapters, not just a whole-file href. Two sources for that anchor id,
checked in order: reuse the id `modules/chapter_markup.py` already
stamped on its `<div epub:type="chapter">` wrapper around that
boundary, if Chapter Markup already ran this pass; otherwise assign a
fresh one directly on the boundary's own nearest block-level element
(a Part boundary always takes this path -- Chapter Markup never wraps
those). Either way `chapter.modified` gets set so the writer
re-serializes that file.

This same module also now holds the nav.xhtml and toc.ncx *rendering*
functions (`build_nav_bytes`, `build_ncx_document`) and the "one entry
per spine file" fallback (`build_spine_fallback_entries`) -- pulled
out of `modules/epub3_upgrade.py`, which used to have its own private
copies of the nav-building logic. `epub3_upgrade.py`'s own
nav-document fallback (built whenever a book being upgraded to EPUB3
has no existing TOC) now tries the structure-based entries above
*before* falling back to one entry per spine file, so a book that
happens to need a version upgrade at the same time still gets a real,
per-chapter nav instead of the old coarse one.

**New repair module, `modules/toc_generation.py`:** the piece that
actually notices a book with no navigation at all and fixes it,
independent of whether it also needs a version upgrade this run.
Two independent additions, either or both depending on what's
missing:
- `toc.ncx`, for any book (EPUB2 or EPUB3) that doesn't have a real
  one -- older EPUB2-only readers have no other option, and a modern
  reader that gets one anyway is unaffected.
- `nav.xhtml`, only if the book is (already, or was just upgraded to
  be) EPUB3 and has no manifest item with `properties="nav"` yet.
  `epub3_upgrade.py`'s own `repair()` already adds one, but only as a
  side effect of bumping the version -- a book that was already EPUB3
  all along and simply never had a nav document falls through that
  module's own checks entirely, since nothing there needed upgrading.
  This module is what actually catches that case.

Registered right after Chapter Markup Repair (for the id-reuse
dependency above) and, by pipeline order, after EPUB3 Upgrade Repair
too, since whether a nav document is still needed depends on
`book.version`/`book.nav_item` as they stand *after* any upgrade this
run already performed.

**A real correctness bug found by testing against the sample books,
not by inspection alone:** the original trigger for generating
`toc.ncx` checked `book.ncx_document is None`, which missed a book
that ships an NCX *file* that parses fine but whose `<navMap>` is
completely empty (`GutenbergText-ChapterSplit.epub` -- an old
calibre-generated shell with zero navPoints). `book.toc_source` (set
once at parse time from actual entry count, never updated afterward)
already treats that the same as "no NCX," so the generation trigger
needed to as well -- fixed by checking the live navMap's own navPoint
count instead of document presence. That fix in turn meant the "add
an NCX" step had to reuse that existing (empty) manifest entry's own
href/id rather than bolting on a second, competing NCX file alongside
the untouched original.

**Verified:**
- Full ten-book regression across `analyze` and `repair`: no crashes,
  every output file strictly well-formed XML (no `recover=True`
  leniency).
- Manifest integrity checked directly: no duplicate manifest ids, at
  most one NCX manifest item and one nav item per book, every manifest
  href actually present in the zip.
- Every generated NCX's `<content src="...">` target resolves to a
  real file, and every `#fragment` resolves to a real element id in
  that file -- checked across all ten books. (Two pre-existing, unrelated
  broken NCX targets surfaced this way in `The Call of Cthulhu` and
  `WarPeace-GoodCopy` -- both already broken in the original,
  unmodified book files, confirmed by checking the source archives
  directly.)
- Word-count parity against a clean baseline clone's `repair` output
  (not the raw un-repaired input, which several other modules already
  legitimately change) across all ten books: nine are exact matches
  (none of them qualified for generation -- all nine already ship a
  real TOC, so `toc_generation` correctly left them untouched);
  `GutenbergText-ChapterSplit.epub`'s only difference is in
  `nav.xhtml`'s own link text (24 words in the old one-entry-per-file
  fallback vs. 44 in the new one-entry-per-chapter build) -- every
  actual story-content file matches exactly.
- Confirmed idempotent across a multi-pass repair run and across a
  from-scratch re-run on already-repaired output: once generated, a
  fresh parse of the repaired file reports a real `toc_source`, and
  `toc_generation` correctly reports zero issues on it.
- Config toggle tested directly: `[toc_generation] enabled = false`
  suppresses both additions; disabling `epub3_upgrade` while leaving
  `toc_generation` on confirms a book that stays EPUB2 gets a real
  `toc.ncx` but correctly no `nav.xhtml`.

**Follow-up, resolved (2026-08-30):** `epub3_upgrade.py`'s own
nav-document build used to run before Chapter Markup in the pipeline,
so when both fired in the same run its nav.xhtml ended up with
freshly-assigned `toc-anchor-N` ids instead of reusing Chapter
Markup's own `chapter-N` wrapper ids the way `toc_generation.py`'s
NCX build already did -- both were fully valid and correctly linked,
just cosmetically inconsistent with each other. Fixed by moving
`EPUB3UpgradeRepair` later in the pipeline (see `engine.py`'s
`_build_modules()`), to right after Chapter Markup instead of first --
checked beforehand that nothing else in the pipeline reads
`book.version` or otherwise depends on the manifest/OPF already being
at EPUB3 before that point, so nothing else needed to change.
`nav.xhtml` and `toc.ncx` now consistently reuse the exact same
`chapter-N` ids for a given book, confirmed by diffing the anchor ids
in both files directly. Full ten-book regression re-run afterward: no
crashes, no change in manifest/NCX integrity, and word-count parity
against the pre-reorder output (excluding `nav.xhtml` itself, which is
expected to change now that it's built from the reused ids) is exact
across all ten books.

## Done: Case 3 -- wiring detection to an actual split (2026-08-31)

Built as `repair --case3-boundaries FILE`, the same two-step, opt-out
review convention as `repair --class-mapping` -- see "Case 3 -- wiring
detection to an actual split" in `xhtml_recoder_plan.md` for the full
write-up. A second detection signal for Case 3 (structural breaks --
`<hr>`, page-break CSS -- as opposed to the bare-numbered-heading
signal already built) is still not built; that's a separate, later
item, not entangled with this one.

## Done: Case 3 -- structural-break detection (2026-09-01)

The second signal flagged as not-yet-built just above is now built --
see "Case 3 detection -- second path: structural dividers" in
`xhtml_recoder_plan.md` for the full write-up. New module
`case3_structural.py`, tried only after the bare-numbered-heading
signal comes back empty too.

## Done: Running title removal (2026-09-01)

Found against a new sample book, `examples/MM21.epub` (a Calibre
conversion): every one of its 40 real chapters opened with an `<h1>`
repeating the book's own title, before the real chapter heading --
```
<div class="calibre4"><h1 class="calibre5">Battle Of The Mountain Man</h1></div>
<div class="calibre4"><h2 class="calibre6">One</h2> ...
```
A shared page template stamping the book's title into every page,
not just its actual title page.

**New analysis module, `running_title.py`:** `analyze_book_running_titles`,
scoped deliberately to CONFIRMED chapters only (`chapters.py`'s own
`confirmed_boundaries`) -- a real title page or a Contents page
legitimately showing the book's title isn't this problem, and this
module has no business touching front matter. For each confirmed
chapter, walks the document from the top looking for a heading (h1-h6)
whose own text matches the book's title (whitespace-normalized,
case-insensitive), stopping the moment the chapter's own detected
marker element is reached -- a match has to appear strictly BEFORE the
chapter actually starts to count as a leading running header.

**New repair module, `modules/running_title_repair.py`:** removes the
matched heading's whole top-level wrapper (walking up to whichever
ancestor is a direct child of `<body>`, same idea as
`gutenberg_repair.py`'s own `_ancestor_under_body` helper, kept as a
separate small copy rather than shared code -- a handful of lines,
not worth factoring out yet for a second caller). Runs early in the
pipeline, right after Gutenberg Boilerplate Removal, for the same
reason that one runs first: no point running later text-level modules
against content about to be deleted.

**Verified against MM21:** `analyze` correctly flagged all 40 chapters
and none of the 2 front-matter pages (the real title page, the
Contents page) that legitimately repeat the title. `repair` removed
all 40 headers, left the 2 front-matter ones alone, produced valid
XML throughout, and a second repair pass made zero further changes
(idempotent). Full ten-book regression re-run confirmed zero false
positives on any existing sample book and no other change to their
output.

## Done: hardcoded text-color detection (let the e-reader choose)

Raised by Jacob (2026-09-10), prompted by a real book whose CSS forced
body text to black. Goal stated plainly: the e-reader itself should
decide text color, especially for body text -- not the book's own
stylesheet. Scoped and built the same day, replacing
`ebook_fix.modules.color_strip`'s old blanket, unattended sweep (every
hardcoded `color` declaration, book-wide, no exceptions) with an
analysis-first split: `ebook_fix.color` now records every hardcoded
`color` it finds and calls each one either `confident` (safe for Color
Strip to remove outright) or `review` (flagged, never auto-touched).

Where hardcoded color turned out to live, in practice: inline
`style="color:..."`, a `color` rule in the book's own CSS on a class or
element selector, and (rarer) a legacy `<font color="...">` tag. All
three get the same underlying confident/review call.

**Confident** -- Color Strip removes these:
- `color` on the class `ebook_fix.class_map` already identifies as the
  book's `body-text` role, at medium or high confidence.
- `color` on the `body` element selector itself -- the worst offender,
  since it cascades to everything under it that doesn't override.
- Inline `style="color:..."` (or a `<font color>`) sitting directly on
  a `<p>` in a chapter `ebook_fix.frontmatter` classified as the book's
  main narrative zone.

**Review only** -- flagged in a new `[Possible Decorative Color --
Manual Review]` section (CLI `analyze` and the GUI Analysis tab), same
pattern as dangling paragraph endings and possessive candidates:
- `color` on `<em>`/`<i>`/`<b>`/`<strong>`/`<span>`/etc, or on a
  narrowly-used or unmapped class -- a pull-quote, a "this character
  always speaks in blue" convention, a stylized initial.
- `color` on a compound, descendant, id, or pseudo-class selector
  (`a:link`, `a[href]`, `.foo .bar`) -- link color in particular showed
  up constantly across the real sample suite and is deliberately left
  alone, not assumed to be the same problem as body text fighting a
  reading system's night mode.
- A mixed CSS rule sharing a selector group with a non-body-text class
  (e.g. `.calibre3, .pullquote { color: red; }`) -- stripping the rule
  would also strip the ambiguous target.
- Anything on a front- or back-matter page, even directly on a `<p>`.
- A book-wide "wrapper" class/div that cascades color to the whole
  document (e.g. a class Calibre puts on a div right under `<body>`).
  Reliably recognizing "this wraps everything" is its own project, so
  for now it's flagged like any other ambiguous case rather than
  silently missed; `class_map`'s own `body-wrapper` role guess is
  deliberately always "low" confidence and so never qualifies as
  confident either, for the same reason.
- Removal (not a theme-aware rewrite) is still the only real fix here,
  same reasoning as originally planned: EPUB CSS has no standard
  `prefers-color-scheme`-equivalent reading systems reliably honor.

**Verified against the full sample suite:** no sample book's CSS is
egregious enough to need this (most `examples/` books test other
things), but real hits still turned up incidentally -- `WarPeace-
GoodCopy.epub`'s `body { color: initial }` was correctly caught as
confident and stripped, while its `a:link`/`a:visited`/`a:hover` link
colors were correctly left alone; `Sidewinders`, `GutenbergText-
ChapterSplit`, `ChaptersMisaligned`, and `RunTogetherText` all had
Calibre-generated classes with color that aren't the book's confirmed
body-text class, all correctly landed in `review`. A synthetic test
(MM21 with inline `style=`, `<font color>`, nested-decorative, and
front-matter cases injected) confirmed every branch of the confident/
review split classifies as designed. `auto-fix` produced valid XML
throughout, and a second pass made zero further changes (idempotent) --
diffed at the extracted-content level, not raw zip bytes.

Auto-fix's own high-confidence class-mapping step
(`_build_auto_class_mapping` in `engine.py`) still deliberately leaves
"theme-neutral" entries out, same as before -- that role clears the
full `THEME_FIGHTING_PROPERTIES` set (font-family, background, etc), a
broader and less reversible change than auto-fix's other guesses are
meant to make unattended. Since Color Strip no longer covers every
class the way it used to, a person going through the reviewed map-css
path afterward may still find real theme-neutral candidates worth
applying by hand -- that's expected now, not a gap.

**Follow-up (2026-09-11):** Jacob found the actual gap the same day,
testing against a real book: `color_repair` was still auto-fix-only,
carried over from the old blanket-strip design where that restriction
made sense (too broad to run unattended in the normal repair path).
Now that Color Strip is confidence-gated like every other module, that
restriction no longer served a purpose -- running plain `repair` (no
`--class-mapping`) left every hardcoded color untouched, which is what
Jacob hit. Moved into the standard module list in `_build_modules()`
(engine.py), gated by a new `color_repair.enabled` config option,
**true by default** per Jacob -- forcing body text to a fixed color is
common enough, and the confident/review split conservative enough,
that there's no real case for leaving it off by default. `auto_fix()`
no longer special-cases it at all; it just runs as part of the normal
list, same as Ellipsis or Whitespace. Confidence can still be refined
later if the review bucket turns out too aggressive or too lax in
practice -- the config toggle and the review-flagging mechanism are
both already in place either way.

Verified against the real book that surfaced this (a Dutch novel,
`wp-`-prefixed classes, not the earlier German one Jacob had removed
from `examples/`): plain `repair` now correctly strips 5 `color`
declarations from its stylesheet (all 5 classes `class_map` identifies
as body-text role at medium/high confidence), `auto-fix` on the same
book strips the same 5 without double-counting now that Color Strip
isn't separately hardcoded into that command anymore, the
`color_repair.enabled = false` config option correctly disables it,
and a second `repair` pass on the already-repaired output makes zero
further changes (idempotent, diffed at the extracted-content level).
Full sample suite re-run through both `repair` and `auto-fix` with no
crashes and valid XML throughout.

## Session: strip embedded fonts, let the e-reader's own choice apply (2026-09-12)

Jacob's question: worth doing, mirroring `color.py`'s hardcoded-color
stripping, unless there's a real argument against it. Verdict: worth
doing, but not a blanket strip-everything the way color mostly can be
-- fonts carry real intent more often than a hardcoded color does (a
stylized font for chapter openers, a distinct look for an in-story
"different language," a monospace font for code in a technical book),
so a full strip risks losing something a person actually wanted kept,
in a way color-strip's own confident/review split was built to avoid
in the first place.

**The path forward is the same split already proven for color, not a
new design:** confidently strip an embedded font used for a book's own
body text (the common, boring case -- and easily identified the same
way `color.py` already identifies body-text color, via the dominant-
class/zone signals `class_map.py`/`frontmatter.py` already compute),
and route anything narrower or clearly decorative (a heading-only
font, a font used on a handful of paragraphs rather than the whole
book) to the Review tab rather than guessing.

**What's genuinely new here, beyond what color-strip needed:**
- Font files are a real embedded resource (an actual file in the
  manifest), not a CSS property value -- removing one means also
  removing its manifest entry, and, if present, its `encryption.xml`
  reference (some embedded fonts are IDPF-obfuscated per the EPUB
  spec; leaving a dangling `encryption.xml` entry pointing at a
  now-deleted font would fail validation).
- File-size reduction is a genuine side benefit here that color-strip
  never had -- an embedded font file can be tens of KB to over 1MB,
  so stripping an unnecessary one measurably shrinks the book, on top
  of the accessibility win of letting a person's own e-reader font
  settings (size, face, dyslexia-friendly alternatives) actually apply
  consistently.

**Not started, not yet scoped into concrete steps** -- worth a proper
Q&A pass (matching color-strip's own confident/review boundary
exactly, or drawing it somewhere else; whether decorative-font
detection reuses `class_map.py`'s existing selector/zone machinery
directly or needs its own) before any code, same as font stripping's
own place in the candidate list above.



## Done: dangling paragraph endings (possible silent content loss), flag-only (2026-09-09)

Picked up after Jacob noticed random parts of a real book (a Western
novel, "MM5") felt missing while reading it, and provided both the
corrupted copy and a clean reference copy of the same book.

**What the actual defect turned out to be:** not missing chapters or
files -- both copies of MM5 have the same 28 chapters, nearly
identical word counts per chapter. The real damage is scattered,
silent mid-paragraph deletions: 12 spots across 5 of 28 chapters
where a chunk of text (a few words to a full sentence) is simply
gone, with the seams glued together into a paragraph that still
parses as valid markup but no longer makes sense (e.g. "found his
horse and rode back to the mansion, the lump on his head the size of
a hen's egg" became "found noggin the size of a hen's egg"). Reads
like some kind of faulty conversion or deduplication pass matched two
similar-looking points in the text and deleted everything between
them.

**What's genuinely NOT detectable here:** reliably catching most of
these 12 spots would mean judging whether a sentence still makes
sense, a language-comprehension task, not a structural one. Two
pattern-based ideas were tried against the real MM5 sample and
rejected outright for being far too noisy:
- Same significant word repeated within a short span (the actual
  MM5 corruption often looks like this) -- 284 hits in the corrupted
  copy vs. 283 in the clean copy. Ordinary prose, especially
  dialogue-heavy genre fiction that repeats character names
  constantly, gives no usable signal here.
- A lowercase word immediately followed by a capitalized word with no
  punctuation between them (a sign two paragraphs got silently glued
  together) -- 1,930 hits vs. 1,938. Nearly every paragraph in
  ordinary prose has a proper noun following a common word.

**What IS detectable, narrowly:** a paragraph whose very last word is
a conjunction, preposition, article, or similar function word
(`DANGLING_END_WORDS` in `ebook_fix/paragraphs.py`), with no
acceptable closing punctuation after it. A real, edited sentence
essentially never trails off there on its own. Landed as a fourth
check inside `ebook_fix/paragraphs.py` (alongside empty/junk/
mid-sentence-split, which it shares its infrastructure with) rather
than a new module, since it's the same "per-chapter paragraph-level
conversion artifact" concern, just a fourth shape of it -- and
because the exclusion logic below leans directly on `paragraphs.py`
already knowing which paragraphs are ordinary mid-sentence splits and
which chapters are confirmed front/back matter.

**Flag-only, like the Possessive Candidates check
(`docs/apostrophe_repair_plan.md`) -- never auto-repaired, and for
the same underlying reason: there's no way to reconstruct words that
are simply gone.** New `[Possible Truncation -- Manual Review]`
section in `engine.py`'s CLI output and the GUI's manual-review
bucket (`analysis_view.py`), matching the Possessive Candidates
section right above it in both places.

**Confirmed against MM5 directly: exactly 1 of the 12 known real
spots gets caught** (the one that happens to land right at a
paragraph's end rather than mid-paragraph) **, zero false positives
on the clean copy.** Low recall by nature of the pattern -- this
was never going to be a general solution, just a free, low-noise
safety net -- but getting to zero false positives took several real
rounds of testing against the full 12-book regression set, not just
the two MM5 copies. Each round surfaced a genuinely different
false-positive class, not a variation on the same bug:

- Front-matter address/list formatting (a copyright page's
  "PINNACLE BOOKS are published by" continuing on the next visual
  line, or "...opportunity to:" introducing a bulleted list) --
  fixed by scoping the check to chapters `frontmatter.py` confirms as
  main-matter, and by treating a trailing colon/semicolon as
  acceptable punctuation.
- Ordinary, safely-mergeable mid-sentence paragraph splits being
  double-counted as "missing" -- fixed by only flagging when the very
  next paragraph does NOT continue in lowercase (that case is already
  `looks_mid_sentence()`'s job, and nothing is actually lost there).
- A chapter with pervasive pre-existing paragraph-splitting damage
  (`BrokenSentences.epub`, a PDF-style conversion where every line
  became its own `<p>`) makes "what word does this paragraph end on"
  meaningless -- 3,001 false positives before a fix, since roughly
  half of ALL its fragments coincidentally end on some common
  function word. Fixed with a per-chapter gate: skip the check
  entirely once more than 15% of a chapter's paragraphs are already
  mid-sentence splits, since the paragraph structure itself is
  untrustworthy at that point, not just noisy.
- Trailing numbers/times being silently skipped by a naive "find the
  last alphabetic word" approach -- "...begin at 8:00" was being
  read as ending on "at" as if the "8:00" wasn't there at all. Fixed
  by anchoring the word match to the true end of the string instead.
- The ASCII "--" em-dash convention (common in Gutenberg-style plain-
  text-to-HTML conversions, e.g. "not right now, but--") not being
  recognized as an intentional trailing-off the same way a real em
  dash character already was. Fixed by adding a bare hyphen to the
  acceptable-ending set.
- One real book using the opening-style curly quote (U+201C) as its
  own closing quote by convention (a font/converter quirk) --
  "she warned me about you.“" was flagged since only U+201D was
  recognized as acceptable. Fixed by adding U+201C too.
- Multi-paragraph dialogue with an unclosed quote -- normal English
  convention leaves off the closing mark at the end of an
  intermediate paragraph of a longer quotation, including when a new
  quote opens mid-paragraph after a dialogue tag ("...Bo agreed.
  'I'm glad you stepped in like that"). Fixed by checking the whole
  paragraph for an open/close quote-count imbalance, not just
  whether it opens with a quote at position 0.

**Known remaining limitation, not fixed:** the unclosed-quote check
above only looks at double quotes, not single -- a straight or curly
single quote is also the ordinary apostrophe character used inside
contractions, so counting single-quote opens/closes reliably would
need real quote-pairing logic, not a simple count. `Watermarks-
SmallChapterNumbers.epub` uses British-style single-quote dialogue
(`'...'`) and still has one residual flag from exactly this gap.
Judged an acceptable trade-off for now rather than worth the
complexity, given how low-volume the whole feature already is.

**Known scope decision: English-only, deliberately (2026-09-10).**
Came up when a German-language book (since deleted) tripped the
black-text question below and Jacob noticed it was in German at all.
This check and the apostrophe/possessive-candidate check both assume
English quoting conventions (`"..."` pairs, `'s`/`n't`-style
contractions); German alone uses entirely different marks
(`„like this"` or `»like this«`), so either check could misfire on
non-English text -- miss real issues, flag false ones, or both.
Jacob's own library is English-only and he doesn't need this fixed for
himself, but flagged it as something other people using this project
later might care about. Left as a known, deprioritized gap rather than
scoped -- worth a real look (per-language quote-pairing rules, or
detecting `dc:language` and skipping these two checks on anything not
English) if non-English books become a real use case, for Jacob or
anyone else.

**Verified across the full regression set after all of the above:**
zero hits on 7 of 12 sample books plus the clean MM5 copy; 1-4 hits
each on the remaining 5 (`ChaptersMisaligned`, `ChaptersNotAligned-
New`, `RunTogetherText`, `Sidewinders`, `Watermarks-
SmallChapterNumbers`), all individually plausible candidates on
manual inspection rather than an obvious remaining bug class, plus
the confirmed real hit on `MM5_Incomplete`.

**Not done:** `MM5_Complete.epub` and `MM5_Incomplete.epub` are on
disk in `examples/` from this session's testing but not yet decided
whether to keep as permanent regression fixtures -- worth asking
Jacob, since unlike the Gutenberg/synthetic samples these are real
commercial ebook files (though several already-kept samples,
Sidewinders and MM21 among them, are too).


- Whether NCX-label parsing lands as its own module or folds into
  `frontmatter.py` -- moot now; it landed in `parser.py` (population)
  + new `toc.py` (validation), with `frontmatter.py` untouched.

## Done: front/back matter -- GUI Review tab, confirmed labels feed back into repair (2026-09-12)

Jacob's ask: detect and confidently label front/back matter, and pop
anything not confident enough into review. The classification itself
(`frontmatter.py`) already existed in decent shape from the
2026-08-27 confidence pass above -- what was missing was anywhere a
person actually saw or corrected a low-confidence guess, and any way
a correction actually changed downstream behavior rather than just
being cosmetic.

**Where review lives:** the GUI Review tab, same place as chapter-
split review/possessive resolution/decorative color removal (Jacob's
call -- CLI review file was the other option). A new "Front/Back
Matter" section lists every page in the FRONT or BACK zone whose
confidence is "medium" or "low" -- "high" confidence pages aren't
shown at all, per the "if confident, don't bother a person" framing.
Deliberately excludes books with no confirmed chapter sequence at all
(`boundaries_confirmed=False`): every single page in a book like that
falls into frontmatter.py's "unknown zone" fallback at once, which is
a chapter-detection problem, not a front/back-matter labeling one --
Case 3's own review flow is where that belongs, not a review list with
every page in the book on it. Each item shows the tool's current best
guess, its reason, a short text preview, and a dropdown of every
`MatterLabel` value plus a "not yet reviewed" default that leaves that
page exactly as shown -- matching the possessive-resolution section's
own "leave as-is unless you pick something" convention rather than
silently treating an unopened dropdown as a confirmation.

**What resolving one actually does (Jacob's second call: feed it
back, not just bookkeeping):** `analyze_book_frontmatter()` gained an
`overrides={href: label}` parameter -- an override wins over every
other signal unconditionally, is recorded at "high" confidence with
its own distinct reason ("confirmed by reviewer in the GUI Review
tab"), and its zone is derived from the label itself (a small
label->zone table) rather than collected as a second, separate
choice. `EPUBAnalyzer.analyze()` threads a `frontmatter_overrides`
parameter straight into this one call -- and because `color.py`,
`scene_breaks.py`, and `paragraphs.py` all already take a
`frontmatter_summary` parameter and only compute their own fresh copy
when none is passed in (see the analysis-first architecture note up
top), a correction made in the Review tab reaches all three for free,
with no changes needed in any of those three modules themselves. The
GUI's `apply_repair()` reads any staged `frontmatter_labels` and
passes them straight into that one `analyze()` call, same spot the
staged split/possessive/color choices already get applied from.

**A real, adjacent bug this surfaced, fixed alongside:**
`MM5_Complete.epub` came back with 33 review items on first pass --
almost every one of its 28 `chapterN.xhtml` files reading as "back
matter, low confidence." Traced it to `chapters.py`'s own boundary
detection: this book's table of contents is one page with an anchored
link for all 28 chapters right there in the page itself, so
`chapters.analyze_book_chapters()` legitimately confirms a full 1..28
sequence, but every one of those 28 boundary objects' `.href` is the
*same* TOC page. Zone-anchoring assumes each confirmed boundary marks
a distinct chapter file's start; fed a sequence that all collapses to
one href, `first_idx`/`last_idx` collapse to that single index too, so
literally every real chapter file that follows reads as back matter
with false confidence. A genuine one-chapter, one-file book hits this
same shape by coincidence (one boundary, one href) and needed to stay
working -- the actual tell is specifically *multiple* boundary objects
collapsing into *fewer* hrefs than boundaries, which only happens when
several markers were found crammed onto shared pages. Detected that
case and falls back to the same honest "no confirmed sequence, unknown
zone" state a book with zero detected chapters gets, rather than
confidently mislabeling real chapters. `MM5_Complete.epub` now
correctly shows zero front/back-matter review items instead of 33.

**Verified:** full `analyze`/`repair`/`auto-fix` regression across all
14 sample books; `app.test_client()` sweep of the Review tab across
all 14 (correct item counts, zero crashes, high-confidence pages
correctly excluded); staged an override end-to-end (stage ->
`apply_repair` -> confirmed the same override reaches the exact
`EPUBAnalyzer().analyze()` call the repair pass itself uses); repair
idempotency re-checked on a book with an active override, byte-
identical on a second pass.


## Done: embedded body-text font stripping (2026-09-17)

Closed out the design scoped in the "strip embedded fonts, let the
e-reader's own choice apply" session note above -- mirrors
`ebook_fix.color`'s confident/review split almost exactly, applied to
`font-family` instead of hardcoded color, with one genuinely new piece
color-strip never needed: an embedded font is a real file in the
manifest, not just a CSS property value.

**New module, `ebook_fix.fonts`:** parses every `@font-face` rule in
the book (external stylesheets AND a chapter's own embedded `<style>`
block) and pairs each declared family with the resource(s) it actually
embeds -- a family can ship more than one file (woff + ttf variants of
the same face), so this is a proper family->hrefs map, not a 1:1
guess. Only ever looks at a `font-family` declaration when it resolves
to one of the book's own embedded families -- a plain `Georgia, serif`
system font is correctly out of scope here, that's
`class_standardize`'s "theme-neutral" territory, same line
`color_strip` already draws for its own `font-family`/`font-size`
exclusions. Confident: the confirmed body-text class, `<body>` itself,
or inline font-family directly on a main-narrative `<p>`. Review:
everything else -- a heading face, a pull-quote, a narrowly-used
class, anywhere outside the main narrative.

**The new piece: `fully_confident_families()`.** A font resource is
only ever slated for deletion once EVERY usage of its family anywhere
in the book -- not just the ones this pass happens to touch -- is
itself confident. A font shared between the body-text class and a
heading class keeps its file and `@font-face` rule even while its
confident (body-text) usage gets stripped; nothing was ever
half-deleted out from under something else that still needs it.

**New repair module, `ebook_fix.modules.font_strip`:** strips a
confident `font-family` declaration exactly like `color_strip` does.
Once a family clears `fully_confident_families()`, also removes its
`@font-face` rule (wherever it lives), the font resource's manifest
entry and physical file, and -- if the book ships one --
`META-INF/encryption.xml`, trimming just that font's
`<EncryptedData>` entry or dropping the whole file if nothing
obfuscated is left. `apply_review_removals()` (GUI Review tab, an
accepted row) is deliberately narrower than color's own version: it
only ever strips the CSS-level declaration, never the resource/
`@font-face` rule -- safely deciding "is this font now unused
everywhere" after a partial, ad-hoc set of accepted ids needs a full
re-scan this doesn't attempt yet. The always-safe unattended path
(a font embedded purely for body text, nothing else touching it)
already handles the common case correctly on its own.

**Config, engine, GUI:** new `FontRepairConfig` (`font_repair`,
default on, same reasoning as `color_repair`); `FontStripRepair`
registered right after `Color Strip` in the pipeline, same
independent-of-ordering cluster; CLI `analyze` gained a
"[Possible Decorative Font -- Manual Review]" section matching
color's own. GUI: Analysis tab's manual-review section, Review tab's
"Possible Decorative Font" group (select/unselect all, per-finding
accept checkboxes), Repair tab's Font Strip checkbox and staged/
result counts -- all wired the same way color's already are.

**Verified:** none of the 18 real sample books embed a font at all
(expected -- verified this is genuinely "no findings," not a bug, by
running full `analyze`/`repair`/`auto-fix` regression across all 18
with Font Strip active in the pipeline start to finish, zero
failures, multi-pass convergence unaffected). Built three synthetic
EPUBs from scratch to actually exercise the feature end to end, since
no sample book covers it: (1) a body-text font + a separate heading
font -- confirmed only the body-text font's CSS declaration,
`@font-face` rule, and file get removed, the heading font's all three
survive untouched; (2) the same book with `META-INF/encryption.xml`
obfuscating both fonts -- confirmed the removed font's entry gets
trimmed out while the still-used font's entry survives; (3) both
fonts made fully confident -- confirmed `encryption.xml` itself gets
deleted once nothing obfuscated is left in it. Also ran the GUI
Review tab end-to-end through `app.test_client()`: staged an
acceptance of the review-bucket heading-font finding, applied it from
the Repair tab, and confirmed the output file has the heading class's
declaration gone while its `@font-face` rule and font file remain --
exactly the narrower contract `apply_review_removals()` documents.
Re-parsed every repaired output; all still valid, idempotent (a
second pass finds nothing left to do).

**Known gap, flagged honestly rather than assumed away:** the
`encryption.xml` handling is implemented from the EPUB/IDPF spec and
verified only against the synthetic samples built for this session --
none of this project's current example books ships a real
IDPF-obfuscated font. Treat it as unverified against a real sample
until one turns up.

## Re-verified: embedded body-text font stripping, permanent fixture added (2026-09-30)

Jacob asked to pick font-strip wiring back up, expecting it to still need config/analyzer/engine/GUI work. It didn't -- the 2026-09-17/18 sessions above had already finished all of that, and the codebase hadn't drifted since (checked against every later change, AZW3 conversion included, which touches `paragraphs.py` but nothing font-related). So this session's actual job turned out to be: confirm none of that quietly broke, and close the one real gap left over from the original work -- the three synthetic EPUBs that verified it end to end were built ad hoc and never committed, so nothing was left behind for a future session to check against without rebuilding them from scratch.

**New permanent fixture, `examples/FontEmbed-Synthetic.epub`.** One book, five embedded fonts, covering every case in one place rather than the three throwaway variants the original session used: `BodyFace` (confident, sole use, CSS + `@font-face` + file all removed), `SharedFace` (confident on `body` itself, review on a heading class and a pull-quote -- CSS-level declaration on `body` stripped, `@font-face`/file kept since the heading/pull-quote usages still need it), `InlineFace` (confident via both an inline `style=` and a legacy `<font face>` tag, directly on main-narrative paragraphs), `DecorFace` (review -- a `<span>` nested inside a main-narrative paragraph), and `FrontFace` (review -- used only on the title/copyright pages, outside the main narrative zone). `META-INF/encryption.xml` obfuscates `BodyFace` and `SharedFace`, so a repair run exercises both halves of that still-spec-only-verified path in one pass: `BodyFace`'s entry disappears (file gone), `SharedFace`'s survives (file kept).

**Verified fresh against the current codebase:** automatic repair strips exactly the confident declarations and nothing else; `fully_confident_families()` correctly protects `SharedFace`'s file/`@font-face` rule while still letting its confident `body`-level declaration go; `encryption.xml` is trimmed to just `SharedFace`'s entry, matching the file that's actually still there; a second repair pass makes no further changes; every output file re-parses as strict XML; `validate` passes. Drove the GUI Review tab through `app.test_client()` end to end -- upload, list the four review-bucket findings, accept two (the decorative span and the front-matter paragraph), repair, and confirm the output has exactly those two declarations gone while `SharedFace`'s un-accepted heading/pull-quote usages, and every font file, are untouched -- exactly `apply_review_removals()`'s documented narrower contract. Ran a full `repair` regression across every other example in `examples/`: zero produced an actual Font Strip finding (correct -- none embeds a font), confirming the feature being on by default still doesn't touch anything it shouldn't.

**Still true, not newly discovered:** the `encryption.xml` handling remains verified only against synthetic samples, per the original session's own note -- no example book ships a real IDPF-obfuscated font. `examples/FontEmbed-Synthetic.epub` at least means that claim can be re-checked in thirty seconds instead of rebuilt from scratch next time it matters.

## Done: CSS class analysis and consolidation suggestions (2026-09-19)

Prompted by a real book (a user-supplied "Complete Sherlock Holmes"
EPUB) that turned out to have ~140 CSS classes across 3 stylesheets --
this is read-only tooling to answer "is that bloat, or is it
intentional?" before anyone runs `map-css`/`class-standardize` and
risks flattening a book's actual design.

**New module, `ebook_fix.modules.css_analyzer`:** parses every
external stylesheet and embedded `<style>` block, then cross-references
against every class actually used in the book's XHTML. Reports four
things: classes whose CSS rules are byte-for-byte identical (safe to
merge); classes that differ in only 1-2 properties (grouped together,
but flagged for human review rather than auto-merged, since a single
`margin` or `text-indent` difference is very often the entire point of
having two classes -- first-paragraph vs. regular, centered vs.
justified, etc.); every color value in use and which classes carry it
(explicitly surfaced rather than silently dropped, since a repeated
color like a chapter-number red is almost always deliberate branding,
not an accident to standardize away); and classes defined in CSS but
never applied anywhere in the XHTML.

**New module, `ebook_fix.modules.css_consolidator`:** takes the
analyzer's output and turns it into scored suggestions rather than a
flat list -- identical-rule groups score 0.95 and are written active;
near-identical groups score 0.5 and are written as commented-out TOML
entries with the reasoning inline, *unless* the classes differ in
`color` or in `font-size` by more than 20%, in which case they're
dropped from suggestions entirely (this is deliberately conservative:
a color or size difference of that magnitude is being treated as
intentional design, not something the tool should ever offer to
merge); unused classes score 0.8 and land in their own section as
candidates to delete outright.

**CLI:** two new read-only commands, `analyze-css` (prints the report,
`-o` to save it) and `consolidate-css` (prints the suggestions, `-o`
writes the TOML mapping). Neither touches the book -- `consolidate-css`
produces a mapping file meant to be hand-reviewed and then fed to a
future mapping-aware repair pass, the same review-before-apply shape
already used by `map-css --write-mapping`.

**Verified:** ran both new commands against all 18 real EPUBs in
`examples/` plus the two zero-CSS synthetic fixtures
(`CrossReferences-Synthetic.epub`, `PartiallySplit-Synthetic.epub`) --
no exceptions, including the zero-class case and the largest real case
(`OmnibusExample.epub`, 324 classes, 291 of them unused). Also
confirmed the three non-ZIP sample formats (`.azw3`, `.mobi`, `.fb2`)
fail the same pre-existing file-integrity check any other command
would, rather than crashing inside the new code. That Omnibus run
caught a real bug before delivery: unused-class suggestions carry
confidence 0.8, which also satisfied the medium-confidence filter
(`0.4 < c <= 0.8`), so every unused class was printing twice, once as
a nonsensical `classname -> None` under "medium confidence." Fixed by
requiring a `canonical_name` for the high/medium buckets; unused
classes now only appear once, under their own section.

**Known gap:** the analyzer and consolidator are read-only reporting
tools only -- there is no mapping-aware repair pass yet that consumes
the TOML `consolidate-css` produces. `map-css --write-mapping` already
has its own narrower mapping format for chapter-heading/body-text
classes specifically; the two mapping shapes are not yet reconciled
into one repair-time consumer, and picking that up is the natural next
step if this direction is worth continuing.

## Done: Fixed-layout (pre-paginated) EPUB detection and guard (2026-09-19)

Raised by Jacob directly: several repair modules here assume ordinary
reflowable prose and would very likely damage a comic, picture book,
or other fixed-layout title if run against it unattended -- Color
Strip/Font Strip would treat a deliberate, exact color/font as a
conversion-tool artifact; Chapter Markup/TOC Generation/Running Title
Repair/Scene Break Repair all reason about "chapters" a one-page-per-
image book doesn't have; and Paragraph Repair's span cleanup is
exactly how you'd break a page where every span is a deliberately,
absolutely positioned text box.

**New module, `ebook_fix.layout`:** same confident/review split
`ebook_fix.color`/`ebook_fix.fonts` already use. Confirmed is an
outright spec-level declaration -- the EPUB3
`<meta property="rendition:layout">pre-paginated</meta>` at the book
level, or a per-page `<itemref properties="rendition:layout-
pre-paginated">` override in the spine (which also means the reverse
override, `rendition:layout-reflowable` on one page of an otherwise
pre-paginated book, is read too -- a mixed book is handled correctly,
not just a whole-book yes/no). Possible is heuristic-only: a
`<meta name="viewport">` with pixel dimensions together with at least
one absolutely/fixed-positioned element, or three or more positioned
elements even without a viewport tag -- two conditions, not one, in
the weaker no-viewport case specifically to avoid a false positive on
an image-heavy but genuinely reflowable book.

**That false-positive risk wasn't theoretical.** Jacob supplied two
real candidates he suspected might be fixed-layout -- both heavily
illustrated cookbooks. Neither had any rendition metadata, viewport
meta, or positioned CSS anywhere; both turned out to be perfectly
ordinary reflowable text with `<img>` tags sitting in normal flowing
paragraphs. Confirmed the "possible" heuristic correctly stays silent
on both, which is exactly the case it exists to get right -- "lots of
images" and "fixed-layout" are not the same signal, and a naive
image-to-text-ratio heuristic would have false-positived on both of
these.

**Engine gating (`engine.py`):** `_apply_fixed_layout_guard()` drops
Color Strip, Font Strip, Paragraph Repair, Chapter Markup, TOC
Generation, Scene Break Repair, and Running Title Repair from the
module list for `repair()`/`auto_fix()` -- but only ever on a
*confirmed* finding, never a heuristic-only one, unless the caller
passes `--treat-as-fixed-layout` (new flag on both `repair` and
`auto-fix`) after reviewing the analyze output's "[Possible
Fixed-Layout]" section by eye. `auto_fix()` additionally skips its own
automatic CSS class consolidation outright rather than flagging it,
since that mode has no reviewer in the loop at all -- on a
fixed-layout page a class is very often one specific text box's exact
position, not a reusable style, and there's no one there to catch a
bad merge. New `[fixed_layout_guard]` config section (on by default),
matching every other confidence-gated protection's config shape.
Metadata, identifier, cover, image, and EPUB3-upgrade repairs are
unaffected -- none of them touch chapter content/styling.

**New fixtures, added to `examples/` (no real fixed-layout sample
existed to test against -- same "build synthetic, flag as such" call
as the font session's `encryption.xml` work):**
- `FixedLayout-Synthetic.epub` -- book-level `rendition:layout:
  pre-paginated`, two pages inheriting it (viewport meta, absolutely-
  positioned captions over a full-page image), and a third page
  explicitly overridden back to `reflowable` (ordinary prose, no
  viewport, no positioning) to exercise the per-page-override and
  mixed-book paths in the same file, not just the easy whole-book case.
- `PossibleFixedLayout-Synthetic.epub` -- no rendition metadata
  anywhere, one page with viewport meta + positioned captions (should
  trip the heuristic), one ordinary reflowable page (should not).

**Verified:** both fixtures produce exactly the intended
confirmed/possible split; `repair` on the confirmed fixture skips all
seven risky modules and leaves the fixed-layout pages' CSS
byte-identical and their XHTML attributes (position, color, viewport,
caption text) unchanged after re-serialization; a second repair pass
over the output is a no-op (idempotent, per this project's usual bar).
`repair` on the possible fixture leaves everything running by default
and correctly starts skipping only once `--treat-as-fixed-layout` is
passed. Ran `analyze` and `repair --dry-run` across all 18 real EPUBs
in `examples/` plus both new fixtures -- no exceptions, and none of
the 18 real books (including the two image-heavy cookbooks above)
false-positived on either tier.

**Known gap:** gating is book-level per confirmed page, not
integrated into the GUI yet (no visual "[Fixed-Layout Detected]"
badge/button state the way the CSS-complexity detector already gates
the Standardize/Map CSS buttons) -- CLI/engine only for now. Also
unverified against a real fixed-layout EPUB in the wild; flagged
honestly rather than assumed away, same as the encryption.xml
situation -- swap in a real sample if/when one turns up.


## Done: AZW3/KF8 conversion, Phases 3-7 (2026-09-26 to 2026-09-28)

`convert` (and the GUI) now converts a pure AZW3/KF8 book to EPUB end to
end, no Calibre needed: skeleton/fragment reassembly, the real chapter
TOC and guide, internal links, images and cover, stylesheets, and
metadata, assembled through the same shared `epub_builder` as MOBI7 and
FB2. Verified against all three real AZW3 samples (strict XML, every link
resolving, text identical to a reference tool, `repair` converging in one
pass). One real bug in existing code turned up along the way: Paragraph
Repair deleted empty `<p>` tags that held link targets, breaking links in
converted Kindle books; fixed in `paragraphs.py`. Full details, including
what's still untested (fonts, SVG, hybrids), in
`docs/azw3_kf8_conversion_plan.md`.


## Done: AZW3/KF8 conversion, Phase 2 (2026-09-25)

Second phase of `docs/azw3_kf8_conversion_plan.md`: flow separation.
New module `mobi/kf8.py` with `read_kf8()` (the KF8 counterpart to
`mobi/reader.py`'s `read_mobi()`, refusing anything that isn't a real
KF8 file rather than overlapping with what that function already
gates), `read_fdst()`, and `split_flows()`. `MobiHeader` gained an
`fdst_record` field. `reader.py`'s text-decompression helper was
renamed from a private MOBI7-only function to a shared
`read_text_records()`, since KF8 needed the exact same decompression
step, just with different handling of what comes out of it.

Real surprise caught by testing against all three samples rather than
one: `header.text_length` turns out to mean different things in
different KF8-generating tools' output (flow 0's own length in one
sample, the *total* decompressed length across every flow in the other
two), so it's not used to validate flow 0's boundary at all -- FDST's
own internal consistency is the reliable signal instead. Full writeup
in the plan doc, including exactly what tipped this off (a spurious-
looking length mismatch on two of the three samples that turned out to
be expected, not a bug).

Verified: flow 0 cuts exactly where real content ends and CSS begins
on all three samples (confirmed by eye), and `AZW3-Older.azw3`'s flow
0 ends with *Frankenstein*'s actual final line. Five synthetic tests
cover the reader-selection gate, a missing FDST record, a correct
multi-flow split, two malformed-FDST cases, and a single-flow (no CSS)
book, since none of the three real samples happen to have zero
embedded CSS.


## Done: AZW3/KF8 conversion, Phase 1 (2026-09-24)

First phase of `docs/azw3_kf8_conversion_plan.md`. Two bugs in
already-shipped MOBI7 code, both surfaced by reading the real AZW3
samples, fixed in `mobi/reader.py`:

1. The "KF8 boundary" check (EXTH 121) trusted the record's mere
presence to mean "this file has a second MOBI header, read its MOBI7
half." One real sample (`AZW3-Older.azw3`) has an EXTH 121 pointing at
its own HUFF dictionary record, not a second header -- confirmed by
scanning the whole file for a second `MOBI` tag; there isn't one.
Fixed: a boundary is only trusted once a real header actually verifies
at the record it names. Covered by three synthetic tests (a stale
pointer on a MOBI7-version file, the same on a file claiming
`file_version=8`, and a real constructed two-header file), since none
of the three real AZW3 samples turned out to be genuine hybrids.

2. HUFF/CDIC decompression (written from the spec for MOBI7, never
tested against a real file) looked broken against that same sample --
1,090 bytes over the header's declared length. It wasn't: a reference
tool's independently-decoded text matched this project's output
character-for-character up to where the reference output ends, and
the extra bytes turned out to be the book's own embedded CSS, which
KF8 stores concatenated right after the main text in the same
decompressed stream. The real bug was a length check that assumed
`header.text_length` describes the whole decompressed stream for
every MOBI generation; for KF8 it only describes the main text (flow
0), with more legitimately following. Fixed to be generation-aware.
Net effect: HUFF/CDIC decompression is now confirmed correct against a
real sample, which also resolves a MOBI7-side gap noted since that
converter shipped (see `mobi_conversion_plan.md`'s "Not covered yet").


## Fixed: Whitespace Normalizer deleting a real space next to italics (2026-09-22)

Jacob spotted this from an actual repaired book (not a MOBI/FB2
conversion this time -- a real EPUB he already owned), from a
screenshot showing "Mightbe my daughter" and "thoughtyou would" with
no space at all between the italicized word and the next one. He also
flagged a stray apostrophe ("Mercede's" for the car brand) in the same
book and asked whether either was caused by repair.

Checked against his actual original and already-repaired files (he
still had both, pre-emptying-the-recycle-bin): the apostrophe was
already in the original commercial ebook, untouched by ebook_fix --
not a bug here. The missing space was a real bug, and a repair-
introduced one: the source had `<span class="...">might </span>be my
daughter` (the trailing space correctly sitting inside the span,
before the closing tag, which renders fine), and the repaired copy had
`<span class="...">might</span>be my daughter` -- the space deleted
outright, not moved.

Root cause in `whitespace.py`'s `_trailing_glue_sensitive()`: for a
span with no element children, the old code assumed "whatever follows
after this span closes is the span's own tail slot's problem, not this
one's" and always returned not-sensitive, so trailing whitespace in
the span's own text was treated as ordinary stripped indentation. That
reasoning only holds when the tail already starts with whitespace of
its own to normalize; when the tail is just ordinary prose text
starting directly with a letter (the overwhelmingly common case), there
is nothing on that side to preserve the word boundary, since this
module only ever transforms existing whitespace and never inserts a
space where none exists. Fixed by treating this case as sensitive
whenever the span is inline and its tail doesn't already start with its
own whitespace (checked explicitly, so a tail that *does* already start
with a space still behaves exactly as before, rather than risking a new
double-space).

Confirmed harmless and worth doing regardless of frequency: reproduced
with a minimal synthetic EPUB, confirmed present in the old code and
gone with the fix, and checked that the "tail already has its own
leading space" case doesn't turn into a double space. Then checked
Jacob's actual full book: re-ran repair on his original file with the
fix in place and diffed every chapter against his previously-repaired
copy -- 11 instances of this exact pattern across the book, all the
same italic-emphasis span class, all now fixed and nothing else
changed. All 81 pages of the corrected repair still parse as strict
XML, and a second repair pass is a no-op.


## Done: FB2 to EPUB conversion (2026-09-22)

Jacob's chosen next feature after MOBI conversion, same direction:
built in, no Calibre or other tool involved. Full design in
`docs/fb2_conversion_plan.md`. Much easier format than MOBI -- FB2 is
real, well-formed, fully-documented XML, so there's no reverse-
engineered container/compression to work out, just mapping FB2's
vocabulary onto sensible EPUB/XHTML.

**New modules under `fb2/`:** `reader.py` (`read_fb2()`), `markup.py`
(`Fb2Renderer`, a much simpler recursive XML-to-XHTML walker than
MOBI's markup.py since there's no sloppy markup to repair), `genres.py`
+ `genres.json` (FB2 genre code -> readable subject, an editable data
file matching `identifier_schemes.json`'s convention), and
`convert.py` (`convert_fb2_to_epub()` plus the report). The project's
existing FB2 *analysis* code moved from `ebook_fix/fb2.py` to
`fb2/analyzer.py` to make room for the package -- see "a naming
collision" in the plan doc for why that move mattered, not just tidying.
New CLI/GUI wiring: the same `convert` command and upload flow MOBI
uses now also handles `.fb2`, dispatching by extension.

**Shared refactor:** the EPUB-assembly step moved from
`ebook_fix/mobi/epub_out.py` to `ebook_fix/epub_builder.py`, since
nothing in it was actually MOBI-specific and the FB2 converter needed
the exact same thing. Gained series metadata support (both conventions
`ebook_fix.series` already reads) and a shared `normalize_isbn()`
helper; the MOBI converter was updated to use both instead of its own
inlined versions.

**Key behaviors:** one XHTML file per top-level section, nested
subsections inline as headings with real depth-matched TOC entries
(FB2's structure is fully known upfront, unlike MOBI's byte-stream
text, so no heuristic detection is needed here); a body-level title/
epigraph becomes its own leading page; a dedicated cover page is
created (FB2 has no inline equivalent the way some MOBI books do);
footnote bodies become one page of EPUB3 `<aside epub:type="footnote">`
entries with `noteref` links rewired to point there; FB2's blank-line
marker becomes a real `<hr/>` so the project's existing Scene Break
Normalizer picks it up automatically.

**Two real bugs found by running `repair` on the output, not by
inspection:** footnote numbers rendered as their own paragraph were
being misread as 37 book chapters by `chapters.py`'s bare-number
marker detection (fixed by folding the number into the footnote's
first paragraph instead); a blank-line marker rendered as an empty
paragraph with a non-breaking space was being silently deleted by
Paragraph Repair, since its emptiness check strips ` ` the same way
Python's `str.strip()` does (fixed by using `<hr/>` instead, which is
also the more correct representation). Full writeup in the plan doc.

**Verified:** all three of Jacob's FB2 samples (a two-level-nesting
novel with a dedication page and cover, a Russian book with 38
chapters and a 37-entry footnote body including footnotes mid-poem,
and a single-section book with images including one nested inside
`<strong>`) convert cleanly, open in every GUI tab, and `repair`
converges to zero changes on a second pass with only sensible changes
on the first. Non-breaking-space counts confirmed byte-identical
between source and converted EPUB (nothing introduced by conversion).
A synthetic FB2 exercised `<table>`, `<cite>`, `<code>`,
`<strikethrough>`, `<sub>`/`<sup>`, a translator, an unrecognized genre
code (falls back to a readable label, never dropped), and `<sequence>`
(series info, confirmed round-trips through `ebook_fix.series.read()`).
Full example sweep and the MOBI converter's own test suite both still
pass after the shared-module refactor.

**Known gaps:** table/cite/code/sub-sup/sequence support is written
from the FB2 spec and confirmed only against the synthetic file, not a
real book (lower risk than MOBI's equivalent gaps since FB2 is a
documented standard, not reverse-engineered). `<style name="...">`
becomes a CSS class with no actual style. `src-lang` isn't carried
into the EPUB. Not run through `epubcheck`.


## Fixed: MOBI conversion glued words across block boundaries (2026-09-20)

Jacob caught this from the Review tab: an obvious dedication page in
the converted `MOBI-Example.mobi` was only "medium confidence: front
matter" instead of a high-confidence dedication match. Cause and fix
in `docs/mobi_conversion_plan.md`, under "Fixed: block-boundary word
gluing". Short version: `markup.py` dropped all whitespace between
adjacent blocks, silently breaking every `\b` word-boundary pattern
in `frontmatter.py` on affected pages; fixed by emitting a single
trailing space after block-level closing tags. Also added a missing
`FICTION_DISCLAIMER` label/pattern to `frontmatter.py` for the
standard "this novel is a work of fiction ... entirely coincidental"
boilerplate, which Jacob also flagged and which had no pattern at all
before (not MOBI-specific -- the same text exists verbatim in
`MM5_Complete.epub`/`MM5_Incomplete.epub`). Whitespace Normalizer's
finding count on the converted sample confirmed identical
before/after (99 issues both times, all pre-existing in the source
text); repair still converges to zero changes on a second pass.

## Done: MOBI to EPUB conversion (2026-09-20)

Jacob picked this as the next feature and set the direction: a
built-in converter, fully independent of Calibre or any other
conversion tool, because MOBI is deprecated and this project shouldn't
need anything outside itself to open one. Everything is hand-written
(no new dependency), and the design is "convert to EPUB first": once a
MOBI is an ordinary EPUB, every existing analysis and repair module
works on it unchanged, so nothing downstream needed to change. Full
design and scope in `docs/mobi_conversion_plan.md`.

**New modules under `mobi/`:** `decompress.py` (PalmDOC and HUFF/CDIC
text decompression, plus removal of the trailing entries a text record
can carry), `indx.py` (the table-of-contents index: INDX/TAGX/CTOC),
`reader.py` (`read_mobi()`: markup, images, cover, metadata, TOC, with
clear `MobiError` messages), `markup.py` (turns MOBI7's sloppy private
HTML into well-formed XHTML pages), `epub_out.py` (assembles the EPUB
3 zip), and `convert.py` (`convert_mobi_to_epub()` plus the report).
`MobiHeader` in `mobi_header.py` gained the fields the converter needs.
New CLI command: `ebook-fix convert book.mobi [-o out.epub]
[--overwrite]`; it never replaces an existing file without
`--overwrite`.

**Key behaviors:** each `<mbp:pagebreak/>` becomes its own XHTML file.
MOBI7 links point at raw byte offsets in the text, so every offset
anything points at gets a real `id="fileposN"` anchor at exactly that
spot and each link is rewritten to whichever output file ended up
holding it. MOBI's private paragraph `height`/`width`/`align`
attributes and `<font>`/`<center>` become a handful of shared CSS
classes instead of an inline style on every paragraph. Sloppy markup
(unclosed `<p>`, crossed tags, stray `</br>`, loose text outside any
block) is repaired so every page parses as strict XML. Only the cover
and images the text actually uses are written, and the cover gets the
standardized `cover.jpg` name so Cover Repair has nothing to rename.
A source with no table of contents produces no nav/NCX on purpose,
which is exactly the state TOC Generation looks for.

**Refused, with a clear message:** DRM-protected books, AZW3/KF8 (next
step, different internal layout), and damaged or cut-off files.

**Verified:** against the real `MOBI-Example.mobi` (MOBI7, PalmDOC,
UTF-8, 35-entry TOC, 6 images): decompressed length matches the header
exactly, all 35 TOC entries match a reference unpacker's output (used
only as a test oracle, not a dependency), and the finished EPUB's
visible text is identical to the reference's. All pages parse strict;
every link, image, manifest entry, and TOC target resolves. Also
tested against synthetic MOBI files (compressed/uncompressed,
trailing-data flags, cp1252, multiple authors, images and cover, no
TOC, DRM, KF8, truncated, not-a-MOBI) and a broad set of markup edge
cases. `analyze` on the converted sample shows no Cover Repair
finding, `repair` runs cleanly, and a second `repair` is a no-op; a
converted book with no TOC gets a nav and NCX from TOC Generation, also
idempotent.

**Known gaps:** AZW3/KF8 not converted yet (a real sample exists in
`examples/`). (Update 2026-09-28: it is now; see the AZW3/KF8 entry above.) HUFF/CDIC decompression is written from the documented
format but no real file has exercised it (the converter refuses rather
than emit a damaged book if the length doesn't match the header).
Hybrid MOBI7+KF8 files are read through their MOBI7 half, untested for
lack of a sample. BMP images are skipped. The GUI still opens EPUBs
only; where a converted EPUB should be saved (especially for a MOBI
inside a Calibre folder) needs a decision first. (Update
2026-09-20: the GUI now opens a MOBI by converting it first; see
`docs/gui_plan.md`.)

This file is the source of truth for "what's next" on the analysis
side, more reliable than relying on conversation memory across
sessions. Update it as items get picked up, scoped, finished, or
dropped.

## Fixed: pre-split chapters showing no title, and Prologue/Epilogue swept into back matter (2026-09-26)

Jacob ran `The Numbers Killer` through the tool and couldn't tell what
some chapters were, or the epilogue, from the GUI. Traced to three
separate bugs, all confirmed against the real file:

1. `Chapter.title` was only ever set by `splitter.py`, for a chapter
   it creates itself by splitting a file apart. A book that arrives
   already split into one file per chapter -- true of most
   professionally converted EPUBs, this one included -- never got its
   chapters named at all, so anywhere the GUI shows a chapter (the
   Before/After tab, `engine.py`'s log) fell back to the raw internal
   filename (`text/part0000_split_035.html`) instead of the real title
   the book's own NCX/nav already had ("Epilogue"). Fixed in
   `parser.py`: after loading, it now walks `book.toc` and copies each
   entry's label onto the matching chapter by href (fragment ignored),
   the first time each href is seen, only where `title` is still
   blank.
2. A bare "Prologue"/"Epilogue" (no ordinal -- see `chapters.py`'s
   `SUFFIX_PART_LABEL_WORDS`) was classified as a `part`-kind
   candidate and never joined `confirmed_boundaries`, so
   `frontmatter.py`'s zone anchoring swept it into generic back
   matter along with the actual bonus content ("Note from the
   Author", "Ready for Book Two?"). Jacob's call: a bare
   Prologue/Epilogue is an unnumbered chapter of the main story, not
   back matter. Gave it its own `label_kind` ("unnumbered"),
   confirmed on sight (it's self-describing, unlike a numbered
   chapter it doesn't need another one of its kind nearby counting up
   to be believable), and folded into `confirmed_boundaries` so it --
   and anything between it and the nearest numbered chapter -- zones
   as main content. Added matching `MatterLabel.PROLOGUE`/`EPILOGUE`
   entries to `frontmatter.py` so it gets its own label instead of
   the generic "main content" catch-all. The ordinal form ("First
   Epilogue"/"Second Epilogue", a Book/Part-style restart container --
   see `WarPeace-GoodCopy.epub`) is unchanged.
3. Found along the way, unrelated to Jacob's original question: any
   spelled-out compound chapter number with a hyphen -- "Chapter
   Twenty-One" through "Chapter Ninety-Nine" -- was silently misread
   as just its tens digit ("Twenty-One" read as 20), because the
   "drop the subtitle after the number" split in `_classify`
   (`re.split` on `:.-` etc.) ran on the whole remainder first and
   caught the compound number's own hyphen. In `The Numbers Killer`
   this meant only Chapters One through Twenty were ever confirmed as
   a sequence; Twenty-One through Thirty-Four fell outside it and
   never got Chapter Markup applied. Fixed by trying the whole
   remainder as a number first, only splitting off a subtitle when
   that fails outright.

Verified against `The Numbers Killer`: all 34 chapters now confirm as
one sequence (previously 20), the Epilogue reads as `Epilogue` /
`main` / high confidence, and every other example in `examples/`
still analyzes without error. Repaired the real file end to end:
idempotent (second pass makes zero changes), passes strict XML
parsing on every file, passes the file-integrity check, and a
file-by-file diff against the pre-fix repair output shows the only
differences are the intended ones (Chapter Markup now wraps Chapters
21-34 and the Epilogue; everything else byte-identical). Also ran
the same before/after comparison against `WarPeace-GoodCopy.epub`,
`MM21.epub`, `MM5_Complete.epub`, and `MM5_Incomplete.epub`: no
content differences anywhere, confirming the ordinal Book/Part-style
epilogue handling and everything else was untouched.


## Done: stray line break removal, and rejoining orphaned chapter fragments after a split (2026-10-02)

Jacob uploaded two copies of the same book (Deathlands 1, "Pilgrimage
to Hell"): one already split into one file per chapter with a table of
contents, one still in four large files with neither. He asked for
three things: remove the extra blank line showing between paragraphs,
confirm the Prologue detection fix works on this book, and make sure
the no-chapters copy would split the way the chapters copy did.

1. Prologue detection: confirmed, no code change. The word
   "Prologue" appears twice in the same file (once as a stray label on
   the copyright page, once as the real heading). The detector keeps
   the real one, and the Epilogue is found too. The Epilogue stays
   inside the Chapter Seventeen file, as in Jacob's chapters copy,
   since it is only a few words and the structure analyzer already
   flags it as too short to split on its own.
2. Extra line breaks between paragraphs. The cause was not empty
   paragraphs (Paragraph Repair already removes those) but a bare
   `<br/>` sitting at the very start of a paragraph (29 in this book),
   or inside a chapter heading before the title (17), plus a few
   inside bold lines. The book's stylesheet gives paragraphs no
   spacing, so each one rendered as a full blank line. New analyzer
   `linebreaks.py` records them in the single analysis pass, and new
   repair module `modules/linebreak_repair.py` ("Stray Line Break
   Removal") removes them. On by default, per Jacob, with its own
   checkbox in the Repair tab and a `[linebreak_repair]` section in
   the config file (`remove_stray_breaks`).
   - Only a `<br/>` at the very start or end of a paragraph or
     heading is touched, and only in confirmed main-matter chapters
     (same scoping as scene-break normalization). A break in the
     middle of a paragraph is never touched, and a `<br clear="...">`
     (a float-clearing layout instruction) is never touched.
   - Only paragraphs and headings are covered. Breaks in table cells,
     list items, or directly in a `<div>` are left alone. First
     version also covered table cells, and testing against
     `Images-PageNumbers.epub` showed it flagging 41 deliberate layout
     breaks around page numbers, so it was narrowed. Per the
     no-speculative-fixes rule, nothing outside paragraphs and
     headings is touched until a real book shows a need.
   - Only the `<br/>` goes. Text that followed it is kept.
   - Runs before Paragraph Repair, so a paragraph that starts with a
     stray break can't get merged into the one before it and strand
     the break in the middle of a sentence.
   - Known tradeoff: in this particular book, every one of the 29
     paragraph-start breaks sits right before a new scene, so they
     doubled as the book's only scene-break marker. Removing them
     removes that visual gap.
   - Added to `FIXED_LAYOUT_RISKY_MODULE_TYPES` so it is skipped on a
     fixed-layout book.
3. Splitting the no-chapters copy. Detection was already correct
   (Prologue, Chapters 1 to 17, Epilogue). A normal `repair` still
   does not split a book with no table of contents by itself (the
   Case 3 safety rule is unchanged); splitting goes through
   `split-structure`, `--case3-boundaries`, or the Review tab. Two
   problems showed up once it did split:
   - The original four files were cut by size, not by chapter, so
     three chapters (3, 7, and 10) started in one file and finished
     in the next. Splitting each file at its headings left the tail
     of each of those chapters as its own untitled file with no
     table of contents entry. New `split_fragments.py` moves each
     such tail back onto the end of the chapter before it and drops
     the empty file. It only acts when it is safe to: the file before
     it must be a chapter this split produced (a leading chunk after
     a title page is genuine front matter and is left alone), the
     fragment must contain no heading and must not open with
     something that looks like a chapter or part marker, must hold no
     internal links, and nothing may link to the fragment's file as a
     whole (a table of contents entry, for example). Links to
     specific ids inside it are re-pointed at the file that now holds
     them. A word count check runs before and after, and the move is
     undone if it fails. Every skip is logged with its reason. Wired
     in as the last step of `_split_and_rewire`, so it applies to all
     three ways of splitting. The GUI Before/After tab now lists only
     post-repair files that still exist for a split chapter.
   - A Prologue was numbered 1 internally, so its file collided with
     Chapter One and came out as `chapter_001_2.htm`. Unnumbered and
     Part-style boundaries now carry no chapter number into the file
     name (`marker_number` in `splitter.py`). The Prologue is named
     `section_001.htm`, and an Epilogue split from a later file would
     be `section_002.htm`. Books with no collision keep the original
     `chapter_NNN` naming for unnumbered files.

Verified against both uploaded books. The no-chapters copy now splits
into 20 files (title page, a short front-matter file, `section_001`,
`chapter_001` through `chapter_017`), each chapter whole, with a table
of contents entry for the Prologue and all 17 chapters, and the same
106,312 words before and after. The chapters copy repairs with zero
stray breaks left and a second pass makes no changes. Regression run
across every EPUB in `examples/`: repair output has identical word
counts to the previous code on all of them, passes strict XML parsing
and the manifest check, and is idempotent. `split-structure` against
the same samples: the fragment merge fired on `BrokenSentences.epub`
(three real mid-sentence file cuts, such as one file ending "to
associate with this" and the next starting "moment, one that...",
with the token sequence identical before and after), and was
correctly skipped everywhere a table of contents entry or genuine
front matter was involved (`Sidewinders`, `OmnibusExample`, and
others).


## Done: false chapters in the contents list, and mixed hyphen spacing in chapter titles (2026-10-02)

Jacob uploaded "War Against the Mafia" (Don Pendleton, Executioner 1).
The book already has a table of contents, so the tool leaves its
structure alone, but two things looked wrong in it: a chapter that
appeared in the middle of another chapter, and numbered chapter titles
that were inconsistent about spaces around the hyphen ("9-The Lull"
next to "8 - Sanctuary"). He asked whether chapter detection, or some
other module, could standardize the hyphens, with spaces as the style
for this book.

What the book actually contains:

1. The false chapter. "DESTRUCTION!" is not a chapter. It is the last
   line of a four-step list inside Chapter 2 ("Infiltration!", "Target
   Identification!", "Confirmation!", "DESTRUCTION!"). The book's
   original conversion cut it into its own file (`section5.xhtml`, one
   paragraph long) and gave it its own contents entry, so the contents
   list read 2, DESTRUCTION!, 3.
2. The hyphens. Of the 26 numbered titles, four had no spaces ("9-The
   Lull", "2-The Whole Truth", "7-Battle Order", "8-The Big Kill") and
   the rest had them.
3. Not changed, but noted: the first chapter of each Book has its title
   ("1 - The Smiling Fates") in a subtitle line under the "BOOK ONE:"
   heading, so the contents list shows only "BOOK ONE:" for it.
   Chapter detection finds no numbered chapters in this book at all
   (its numbered titles have no "Chapter" word), so everything here
   comes from the book's own contents list.

Chapter detection was not the right place for either fix, since it does
not find these chapters in the first place. Both fixes live in one new
repair module, `modules/chapter_title_cleanup.py` ("Chapter Title
Cleanup"), with a checkbox in the Repair tab and a
`[chapter_title_cleanup]` section in the config file.

- False chapter merge (`merge_false_chapters`, on by default). A
  contents entry is treated as false only when the entries directly
  before and after it are both numbered titles and the numbers count
  straight through it (2, then the entry, then 3). Prologue, Epilogue,
  and Book/Part entries are never candidates. When that holds and every
  guard passes, the file's content is moved onto the end of the chapter
  before it, the contents entry is removed from the NCX, the EPUB 3 nav
  document (if there is one), and the in-memory contents list, links
  into the file are re-pointed, and the empty file is dropped. The
  heading text stays where the author put it, as a heading inside the
  chapter. The guards, each reported with its reason when it blocks a
  merge: the entry has no children and points at a whole file; the file
  is directly after the chapter that holds the previous numbered entry;
  no other contents entry points at it; its text matches the first
  heading in its file; both files wrap their content the same way and
  sit in the same folder; no links to places within the file; no
  element id already used by the chapter before it; nothing but the
  contents links to the whole file; and a word count check that undoes
  the move if it fails.
- Hyphen spacing (`standardize_title_separators`, on by default, with
  `separator_style`). A title is considered only if it starts with a
  number (optionally after Chapter, Part, Book, or Section), then a
  hyphen, then a capitalized word of two or more letters. That keeps
  "5-year plan" and "3-D glasses" out. Only headings near the top of a
  chapter file are scanned (a heading tag, or an element with title,
  chapter, or heading in its class). `separator_style = "auto"` follows
  whichever style most titles already use, needs at least three
  numbered titles to decide, and sends a tie to spaced. `"spaced"` and
  `"tight"` force one style. Only the hyphen and the spaces around it
  change, never the number or the title. The same fix is applied to the
  heading in each chapter file, the NCX, the nav document, and the
  in-memory contents list.
- Ordering. Runs right after Chapter Markup and before EPUB 3 Upgrade,
  because the nav document that module generates is built from the
  contents list this one corrects. Added to
  `FIXED_LAYOUT_RISKY_MODULE_TYPES`. Reuses the file-removal and
  link-repointing helpers in `split_fragments.py`.

Verified on the real book. The contents list goes from 31 entries to
30 with "DESTRUCTION!" gone, `section5.xhtml` is dropped and all four
no-space titles now read "N - Title" in both the chapter files and the
NCX and nav document. A second pass makes zero changes. Every file
passes strict XML parsing and the manifest check, and the file
integrity check passes. Word count: the merge itself moves every word
(the module's own check enforces it); the only count difference
against a run with the module off is eight extra tokens, which is the
four titles gaining a separate "-" token each plus the number
separating from the title. Also tested with deliberately broken
variants: numbers that skip, an internal link, a link to the whole
file, and a label that does not match the heading each block the merge
with the right reason; a mostly-tight copy of the book standardizes to
tight under `auto`; `separator_style = "tight"` forces tight; both
toggles off reports nothing. Regression run across every EPUB in
`examples/`: no crashes, and the module found nothing to do in any of
them.

## Done: empty pages and messy contents lists, plus a cover image bug (2026-10-03)

Jacob uploaded "Sandman Slim" (Richard Kadrey) as another test book and
asked what else needed fixing. The first two items on the list, which
turned out to be the same damage, were built together. The list also
holds six more items that are not started: filename-style title and
author metadata, dead links inside the book text, scene breaks that use
a small-caps class instead of a marker, a 42 KB stylesheet pasted into
twelve files, leftover junk files (a Calibre bookmarks file, an unused
copy of the cover, a duplicate logo), and mid-word hyphens left over
from old line wraps.

What the book contains:

1. The first file in the reading order (`part1.xhtml`) is completely
   empty. The real cover page (`cover.html`) is in the manifest and the
   OPF guide but not in the reading order.
2. The contents list has an entry "Cover" pointing into the empty file,
   five nested duplicates ("Contents" inside "Contents", and the same
   for Begin Reading, Acknowledgments, About the Author and Copyright),
   and three entries with no label at all. Because the book already has
   a contents list, the tool left it alone, and EPUB 3 Upgrade copied
   all of it into the new `nav.xhtml`, labelling the blank entries with
   raw file paths like `text/part7.xhtml#chapter10`.

One new repair module, `modules/toc_cleanup.py` ("TOC Cleanup"), with a
checkbox in the Repair tab and a `[toc_cleanup]` section in the config
file, each fix with its own switch.

- Empty pages (`remove_empty_pages`). A file in the reading order with
  no text and no elements at all (not even an empty wrapper) is dropped,
  along with its contents entries and any OPF guide reference to it.
  It is kept, and the reason reported, if another file links to it, or
  it is the book's declared cover page. When the empty page is the very
  first file, the guide's cover page (a real page with a picture on it,
  outside the reading order) takes its place at the front, and the
  "Cover" contents entry is repointed at it. Without such a cover page
  the entries are just removed. A file whose text could not be parsed is
  only treated as empty if the raw file really holds nothing but an XML
  declaration.
- Duplicate entries (`collapse_duplicate_entries`). A nested entry with
  the same label and the same file as the entry it sits under is
  removed, and anything nested under it moves up to the parent.
- Blank labels (`fill_blank_labels`). Only an entry that links somewhere
  is given a label. The first heading in the file is used when it is the
  first entry for that file and the heading has text. Otherwise an
  entry under a labeled parent reads "Parent (Part 2)", "Parent (Part
  3)" and so on (the parent's own file counts as part 1), and a
  top-level entry reads "Section N".
- The same rules are applied to the NCX and to the EPUB 3 navigation
  document through one shared reader, and the in-memory contents list is
  rebuilt afterwards.
- Ordering. Runs right after Chapter Title Cleanup and before EPUB 3
  Upgrade, because the nav document that module generates is built from
  the contents list this one corrects.

Also fixed, found during this work: Image Repair deleted the cover
picture from the cover page of `OmnibusExample.epub`. Cover Repair
renames the cover file to `cover.jpg` and correctly repoints the cover
page's `<img>`, but the file is only queued to be added to the saved
archive. On the second repair pass the image check read only the
original zip, decided `cover.jpg` did not exist, and Image Repair then
removed the tag it had just been handed. `images.py` now counts files
queued to be added and ignores files queued to be removed. This
happened with TOC Cleanup switched off, so it was an existing bug.

Verified on the real book. The first page is gone, the cover page opens
the book, the "Cover" entry points at it, the five duplicates are gone,
the three blank entries read "Begin Reading (Part 2)", "(Part 3)" and
"(Part 4)", and the `nav.xhtml` and `toc.ncx` contain no file paths as
labels. A second pass makes zero changes. Every file passes strict XML
parsing and the manifest check, and word count is identical with the
module on and off. Also tested with modified copies of the book: no
cover entry in the guide (empty page removed, nothing takes its place),
a link from another file to the empty page (kept and reported), a
second empty file in the middle of the book (dropped with its entry),
and a nav document with its own blank and duplicate entries (fixed, and
stable on a second run). Two bugs were caught by the regression run and
fixed before delivery: a blank nav entry with no link looped forever,
and a cover page that Image Repair had just emptied was dropped as
empty. Regression run across every EPUB in `examples/`: no crashes, and
the only book the module changed was Sandman Slim.

## Fixed: blank-paragraph scene breaks were being deleted (2026-10-03)

Jacob uploaded "Rules of Prey" (John Sandford) after noticing a blank
line between two scenes in Chapter 2 and asking whether the spacing
cleanup would break it, and whether such blank lines could be turned
into a scene marker ("* * *") when they do not appear between every
paragraph.

What the book contains: scene changes are marked with a paragraph that
holds only a non-breaking space (`<p class="pause-space">&nbsp;</p>`),
170 of them across the book. Paragraph Repair treats any paragraph with
no real content as a conversion leftover and removes it, so repairing
the book silently joined every one of those scenes together. This was
an existing behavior, not caused by the TOC Cleanup module added the
same day.

The fix is in `modules/paragraph.py`, with one new switch,
`convert_spacers_to_scene_breaks` (on by default, in
`[paragraph_repair]`; it has no effect when `fix_empty_paragraphs` is
off). Instead of deleting a blank paragraph that marks a scene change,
the module turns it into a centered `<p>* * *</p>`, the same marker
Scene Break Normalizer uses for a horizontal rule. A blank paragraph is
treated as a scene break only when all of these are true:

1. It was written to show as a gap: it holds a non-breaking space or a
   line break. A bare `<p></p>`, a paragraph of plain whitespace, or an
   empty classed paragraph is the kind of leftover a converter makes,
   and is removed as before.
2. It sits between two paragraphs of story text. A blank paragraph next
   to a heading, a horizontal rule, a watermark line, or an existing
   marker such as "* * *" or "• • •" is spacing around that item and is
   removed. Several blank paragraphs in a row count as one break.
3. Blank gaps are rare in the book: no more than one per seven
   paragraphs across the whole book (0.15), and at least 40 paragraphs
   of text to judge by. A book with a blank paragraph between most
   paragraphs is just padded for spacing, and those are removed as
   before (BrokenSentences.epub, at 32 percent, is the example).
4. The chapter is not mostly padding itself: under 30 percent, and at
   least five paragraphs. This keeps the spaced-out lines of a copyright
   page or title page from turning into markers.

The thresholds sit at the top of the module. The analysis report calls
a paragraph that will be converted "Blank paragraph marking a scene
break" so the count matches what repair does.

Checked against every example book. Rules of Prey: 170 converted, the 7
blank lines on the copyright page still removed, and Chapter 2's two
breaks land in the right places (after the woman walks past the plaza,
and after "A photograph."). Of the other examples, three more books
convert some: ChaptersNotAligned-New (85, each a change of scene),
MM21 (28) and War and Peace (50, each a blank line in the Gutenberg text
where the scene shifts inside a chapter). Every other book, including
the ones whose empty paragraphs are conversion leftovers, is unchanged.
Word count differs by exactly three words per converted break ("* * *")
and nothing else, every file passes strict XML parsing and the manifest
check, and a second repair pass makes zero changes in every book.

Two false positives found while tuning and fixed before delivery: empty
classed paragraphs from PDF-style conversions (ChaptersMisaligned,
Watermarks-SmallChapterNumbers) were being marked next to watermark
lines like "PDF Transform", so condition 1 was tightened to require a
non-breaking space or line break, and watermark paragraphs are now never
counted as story text.

Known limit: this cannot tell a blank line that marks a scene change
from one that was just a typesetter's gap, only judge by how rare and
how consistent they are. A book that spaces out paragraphs inconsistently
could get a marker where the author did not intend one; turning
`convert_spacers_to_scene_breaks` off restores the old behavior of
removing them all.

## Done: filename-style titles and "Last, First" authors (2026-10-03)

Item 3 of the Sandman Slim list. That book's title was literally "Kadrey,
Richard - 01 Sandman Slim - Sandman Slim", its sort title was the same
junk, and its author was stored as "Kadrey, Richard". Metadata Sync
reported nothing wrong, because it only acts on Calibre-managed books
and only on a field where a second source disagrees.

Checking the example books showed this is not a one-off: eight of the
twenty-two have a title that is a leftover filename ("Clancy, Tom - Op
Center 01 - Op Center", "Twain, Mark - Adventures of Tom Sawyer",
"Reichert, Mickey - Renshai 03", and so on), and nearly all of them have
the author stored as "Last, First".

One new repair module, `modules/title_cleanup_repair.py` ("Title
Cleanup"), with the pure logic in `metadata/title_cleanup.py`, a
checkbox in the Repair tab and a `[title_cleanup]` section in the config
file. It runs right before Metadata Sync, touches only the title and
author in the OPF, needs no Calibre sidecar, and has three separate
switches.

- `strip_author_from_title`. The one rule that makes it safe: the title
  is only changed when its first or last " - " piece IS the book's own
  author, in either "Last, First" or "First Last" order. A title that
  merely contains a dash ("Wolf Hall - A Novel") never matches, because
  nothing in it is the author's name. A separator is a hyphen, en dash
  or em dash with a space on each side, so hyphenated words are never
  split. With the author taken off: "Author - Title" and "Title -
  Author" become "Title"; "Author - 01 Series - Title" (also "Series
  01", "Series #1", "Series, Book 1", "Series Vol. 1") becomes "Title"
  with the series noted; "Author - 1 - Title" drops the bare number; and
  "Author - Something - Title" becomes "Something - Title", because
  whether "Something" is a series is a guess. If `calibre:title_sort`
  held the same junk as the title, it is updated to the clean title.
- `read_series_from_title`. When the title spelled out a series name and
  number and the book has no series yet, it is recorded through
  `ebook_fix.series`, which writes both the Calibre and EPUB 3
  conventions. A book that already has a series is never overwritten.
- `fix_author_order`. A single "Last, First" author becomes "First Last"
  (Jacob's preferred form), only when something confirms the comma form
  was a sort name stored as a display name: the OPF's own `file-as` value
  is the same text, or the title started with it. The `file-as` sort
  name keeps the comma form, and is added if missing. More than one
  creator, more than three words on a side, an "and" or "&", a suffix
  like "Jr." and a company suffix like "Inc." all leave the author alone.

Verified on the real book: title "Sandman Slim", sort title "Sandman
Slim", author "Richard Kadrey" with the sort name still "Kadrey,
Richard", series "Sandman Slim" number 1 in both conventions. Across the
twenty-two example books, eight changed and every change reads right
("Op Center" book 1 for the Clancy book, "Mark Twain" for both Twain
books, and so on); the fourteen others, including the ones with
ordinary titles, are untouched. A second repair pass makes zero changes
in every book, and every file passes strict XML parsing and the
manifest check. A parse test of fifteen title patterns, including
titles that must not match, ran before the module was wired in.

Known limits: "Reichert, Mickey - Renshai 03" becomes "Renshai 03",
since a number with no second piece to put the series in cannot be told
apart from a real title that ends in a number, so it is left as is. An
author given as "Johnstone, William W." with no `file-as` and no title
match (the First Mountain Man example had a `file-as`) would be left
alone. Not yet tested against a real Calibre library: for a
Calibre-managed book, the cleaned title is written into the EPUB, but
Metadata Sync never pushes it into Calibre's own record, so Calibre may
still show the old title until it is corrected there.

## Done: dead links inside the book text (2026-10-03)

Item 4 of the Sandman Slim list. That book's in-book Contents page has
eight links to files that were deleted when the book was converted
(`titlepage.html`, `epigraph.html`, `begin_reading_part1.html#ch01`, and
so on), and five section headings ("Begin Reading", "Acknowledgments",
"About the Author", "Copyright", "About the Publisher") are each wrapped
in a link to a missing `contents.html`. All 13 of the book's internal
links were dead. A link like that does nothing in most readers, and a
link to a missing file is an error in an EPUB validator. The analyzer
only checked links in the table of contents, so none of this was
reported.

Checked first whether this is common: of the twenty-three example books,
Sandman Slim is the only real book with a dead internal link. The only
other hit is the synthetic `CrossReferences-Synthetic.epub`, whose
`#appendix` link to a missing spot was put there on purpose. Web links
(`http:`, `ftp:` and so on) were never in question. So this is a rare
case, built because it was next on Jacob's list.

One new repair module, `modules/dead_link_repair.py` ("Dead Link
Cleanup"), with a checkbox in the Repair tab and a `[dead_link_repair]`
section in the config file. It runs right after TOC Cleanup, so the
contents list it matches against is already tidy, and it is in the
fixed-layout guard list with the other markup repairs, because an empty
link can be a clickable region on a fixed-layout page.

- A link to a file that is not in the book. With `repoint_from_contents`
  on, if the link's text is exactly the label of one table of contents
  entry (ignoring case, spacing and end punctuation), the link is pointed
  at that entry, so a Contents page written for a deleted layout works
  again. The match has to be unique, the entry's file has to exist, and
  the entry cannot be the page the link is on. Otherwise the link is
  removed and its text, picture or other contents stay in place. A link
  that was also an anchor target (it has an id or name) keeps the anchor
  and loses only the link.
- `fix_missing_anchors`: a link to a spot (`#something`) that does not
  exist in a file that does. A link into another file keeps going to that
  file and loses the spot. A link to a missing spot on its own page, which
  could only jump to the top of the same page, is removed.
- Never touched: anything with a scheme (`http:`, `mailto:`, `ftp:`), a
  bare `#`, links to files that exist and name no spot (pictures,
  stylesheets), and links in the navigation document, which the contents
  modules own. A file counts as existing if it is in the original zip or
  queued to be added, and not queued for removal, the same rule the image
  check uses since the cover-image fix earlier today.

Verified on the real book. The eight Contents-page links now point at the
real pages (Cover, Title Page, Epigraph, Begin Reading, Acknowledgments,
About the Author, Copyright, About the Publisher), the five heading links
are gone with their heading text intact, and a scan of the repaired file
finds no dead internal links. A second pass makes zero changes, and word
count is identical with the module on and off. Across every example book
no file fails strict XML parsing or the manifest check, and the only two
books the module changes are Sandman Slim and the synthetic cross-reference
book (where the deliberately dead `#appendix` link is removed, text kept).
Also tested on a modified copy of the book: a plain dead link (text and the
words after it kept), a dead link around a picture (picture kept), a dead
link that was also an anchor (anchor kept), a bad spot in another file
(link kept, spot dropped), a bad spot on its own page (link removed), a
link whose text matches two contents entries (not guessed, removed), good
anchors, web and mail links and a bare `#` (all untouched), and both
switches off (only the plain removals remain).

Known limits: the heading links in Sandman Slim most likely pointed back
at the Contents page, and are removed rather than repointed, since a
return-to-Contents link cannot be told from a dead link by its text.
Matching is by label only, so a Contents page whose link text differs from
the table of contents ("Chapter One" against "1. The Beginning") is
cleaned by removing the links, not repointing them.

## Fixed: style and script text counted as book text (2026-10-03)

Found while building the Overview page (Phase 1 of
`docs/gui_redesign_plan.md`), which shows the word count at the top.
Sandman Slim reported 134,521 words, but its actual text is about 99,700.
The analyzer built each page's text from everything in the document,
including the contents of `<style>`, `<script>` and `<title>`, and that
book has the same 42 KB stylesheet pasted into twelve pages, about 35,000
words of CSS.

The word count was not the only number affected. The same text feeds the
thin-page check (a page holding only a pasted stylesheet looked like it
had plenty of words) and the typography counts (CSS hyphens and quote
marks were counted as text hyphens and quotes). In Sandman Slim the
hyphen count dropped from 12,155 to 694 and the thin-page count rose from
2 to 6, which is the right answer: the empty and near-empty pages were
being hidden by the CSS.

`analyzer.py` now builds the page text from the text nodes that are not
inside a `<style>`, `<script>` or `<title>` element. Every one of the 23
books tested (the 21 in `examples/` plus Sandman Slim and Rules of Prey) drops a little (every book has a page title, and the ones
with embedded styles drop more: War and Peace by about 4,000 words, the
Images-PageNumbers book by about 4,000). Thin-page counts rose in three
books (ChaptersMisaligned 6 to 8, Images-PageNumbers 175 to 177, Sandman
Slim 2 to 6) and nothing else in the thin-page numbers moved.

Nothing in the repair pipeline reads these numbers. Everything that uses
them (the Analysis tab, the Overview tab, and the CLI's analyze report)
is display only. To confirm, each of those 23 books was repaired once with
the old analyzer and once with the new one: all 23 output files are
identical, ignoring the `dcterms:modified` timestamp that changes on
every run.

## Done: suggested metadata buttons and one shared decision (2026-10-03)

Jacob saw the Overview tab announce "'Kadrey, Richard - 01 Sandman Slim -
Sandman Slim' -> 'Sandman Slim'", the series, and the author fix under
"What the repairs would change", while the Metadata form said nothing
about it. He wanted the form to say so before anyone types in what the
repair will do anyway, and asked for a button like the mismatch ones to
make it easier.

The decision about what a filename-style title and a "Last, First" author
should become used to live inside the Title Cleanup module. It is now one
function, `suggest_from_filename_title` in `metadata/title_cleanup.py`,
used both by the module and by the Repair tab's metadata form, so the two
can never disagree. The module's behavior did not change: the old and new
module were run on every example book (23) under four settings (all on,
and each of the three switches off in turn), 92 cases, and the reports and
the resulting metadata are identical in all of them. The module found
something to do in 31 of those cases.

On the Metadata form, a book with a filename-style title now gets a banner
listing the suggested title, author and series with a "Use all
suggestions" button, plus a "Suggested:" button beside each field. The
buttons fill the fields; Save Metadata keeps them. Worked out from the
book's own title and author, so the series is still offered after the
title has been fixed and saved. A title or author suggestion goes away
once the form holds anything other than the book's own value, so a title
someone typed themselves is not nagged about, and a series is only
suggested while the series box is empty. Tested through the form routes in
five situations (nothing saved, title saved, own title typed, all three
saved, own series typed), and the page's script passes a syntax check and
a stub-page test of the two new helper functions. The banner appears on
eight books, the ones with filename-style titles.

Along with it, the Analysis tab was removed (see
`docs/gui_redesign_plan.md`), after every line it showed was found on the
Overview tab.

## Fixed: blank space under chapter headers was being removed (2026-10-04)

Jacob noticed that repair was reducing the blank lines after chapter
headers and asked that this spacing be left alone: many books put a
deliberate gap under each chapter title, and removing it changes the look
of the whole book. His rule: do not remove or reduce whitespace after a
chapter header.

Cause, found by running the repairs one at a time on `MM21.epub` (every
one of its 40 chapter headings is followed by a spacer paragraph,
`<p>&#160;</p>`): two repairs were removing it, plus a third that undid
the fix.

- Paragraph Repair treats any paragraph with no real text as a leftover
  and deletes it. A non-breaking-space paragraph looks empty to it, even
  though it renders as a blank line.
- Stray Line Break Removal deletes a `<br/>` at the very start or end of a
  heading or paragraph, which includes `Chapter One<br/><br/>` inside a
  heading and `<br/><br/>` at the top of the paragraph right after one.
- Whitespace Normalizer turned the non-breaking space inside
  `<p>&#160;</p>` into an ordinary space. A paragraph holding only an
  ordinary space renders as nothing, so the gap vanished even when the
  paragraph survived, and Paragraph Repair then deleted the now-bare
  paragraph on the second pass.

The fix, in the analysis (so the repairs and every report agree):

- New `ebook_fix/headings.py` answers "is this element a chapter header?"
  in one place: a heading tag (`h1` to `h6`), an element Chapter Markup
  has already marked, or an element the chapter analysis confirmed as a
  chapter marker. The last matters because Chapter Markup runs after
  Paragraph Repair and Stray Line Break Removal, so a chapter title
  written as a styled `<p>` is not yet a heading when they look at the
  space under it. `analyzer.py` hands the confirmed markers to the two
  detectors.
- `paragraphs.py` no longer flags a blank paragraph that shows as a gap (a
  non-breaking space or a `<br/>`) directly under a chapter header,
  including several in a row. A bare `<p></p>` still goes, because it
  renders nothing.
- `linebreaks.py` no longer flags a trailing `<br/>` inside a chapter
  header or a leading `<br/>` at the top of the paragraph right after
  one. A leading `<br/>` at the start of the header itself (a gap above
  the title) is still removed, since the rule is about space after a
  header.
- `whitespace.py` leaves a paragraph whose whole content is non-breaking
  spaces alone, so a deliberate blank line is neither flattened to an
  ordinary space nor reported.

This is an always-on rule with no switch, since it is a preference about
what never to remove rather than a repair.

Verified with a purpose-built test book with eight ways of spacing after a
heading, run through the full two-pass repair, with the structure under
each heading compared before and after: two non-breaking-space paragraphs,
two `<br/>` paragraphs, two `<br/>` inside the heading, two `<br/>` at the
top of the next paragraph, two loose `<br/>` between the heading and the
text, and one non-breaking-space paragraph are all kept exactly as they
were; only a bare `<p></p>` is removed (it shows nothing). A second test
book whose chapter titles are styled paragraphs instead of heading tags
keeps both blank paragraphs under every title. A second repair pass makes
zero changes on both.

Regression: all 23 books (the 21 in `examples/` plus Sandman Slim and
Rules of Prey) were repaired with the old code and the new code and
the outputs compared file by file, ignoring the `dcterms:modified`
timestamp. Twenty-two are identical. The one that differs is `MM21.epub`:
its 40 chapter headings now keep their spacer paragraph (the old output
had none), the word count is the same, every file passes strict XML
parsing and the manifest check, and a second pass makes zero changes.

Known limits: a chapter title the analysis cannot confirm as a chapter
marker, and that is not a heading tag, is not recognized as a header, so
spacing under it is treated like any other blank paragraph. The spacing
under a header written as an ordinary paragraph in a book whose chapters
the tool could not detect at all would still be removed. Jacob's own book
(where he first saw this) was not available for this fix, so whether it
uses one of the eight patterns tested here is not confirmed.

## Done: scene changes marked only by capitals, and a config switch bug (2026-10-04)

Item 5 of the Sandman Slim list, brought back by Jacob with a question: the
sections of that book that start with capitals ("THERE'S AN UNLIT parking
lot behind an out-of-business movie multiplex") look like new sections, and
given their length he wondered whether they are chapters, and whether the
chapter splitter considers them, or at least whether they could get a
"* * *" scene break.

What the book contains. The book has no chapter headings, no rules and no
"* * *". Each section opener is a paragraph styled `separator` (the book's
own stylesheet gives that class extra space above and no indent), with its
first words in a `smallCaps` span written in capitals. There are 56 of
them, between 78 and over 6,000 words apart (median about 1,400; 15 of
the 56 run under 500 words). Five other paragraphs, styled
`chapterOpenerText`, are the publisher's own chapter starts, one at the
top of each big file; those are chapters, and they are left alone. So the
evidence says scene changes: the publisher's own class name, and sections
as short as 78 words.

The answer to the question. The chapter splitter does not consider them: a
chapter has to be recognized by a label or number (Chapter 7, VII, a
title) or a confirmed sequence of them, and these carry neither, which is
why the Overview shows "Chapters: none found". They are now handled as
scene breaks instead.

New: `ebook_fix/scene_openers.py` (the finder) and
`modules/scene_opener_repair.py` ("Scene Opener Markers"), which put a
centered `<p>* * *</p>` in front of each. The opener's own text, capitals
and styling are untouched. It sits right after Scene Break Normalizer, is
in the fixed-layout guard list, and shows in the Repair tab and the
Overview's Text and Typography box ("Mark scene changes that open with
capitals").

What counts as an opener. A paragraph that starts with at least two
capitalized words (at least five letters in all) followed by at least
three more words of ordinary text. A paragraph too short for that, such as
"I WAS DEAD." or "A FEW DAYS later.", counts too, but only if it has
exactly the same distinctive look as openers that pass the rule.

When a book is left alone. The book as a whole has to pass four checks, so
ordinary prose is never touched: at least five openers; no more than one
in ten paragraphs; at least three quarters of them look alike (same
paragraph class and the same kind of wrapper around the capitals); and
that look has to be distinctive, meaning their paragraph class is used by
little else in the book or the wrapper around the capital words is. The
last check was added after testing on the example books: two of them have
capitals at the start of many paragraphs that are styled exactly like every
other paragraph (letter datelines such as "SAN FRANCISCO, 18--. DEAR
CHING-FOO:" and boilerplate in one, the capitalized first words of each
chapter and a copyright line in the other), and without it a marker would
have gone in front of a letter and the copyright page. Plain capitals with
no distinctive styling can't be told apart from those and are never marked.
Within a qualifying book, an opener is not marked if it is the first thing
in its file, or sits right under a chapter header, a rule, an existing
marker or a blank spacer line, since those already show the change.

Verified on the real book: exactly 56 markers (15, 15, 13 and 13 across the
four body files), the same 56 `separator` paragraphs, none at the five
chapter starts, none in the front or back matter. Removing the markers
from the repaired file gives back the file produced with the module off,
exactly, so the markers are the only change. The repaired book passes
strict XML and manifest checks and a second repair pass makes zero changes.
On the other 22 books (the 21 in `examples/` plus Rules of Prey), the
module changes nothing: the output files are identical with it on or off.

Found while testing, and fixed: the on/off check for this module exposed a
bug that was already in the config loader. For twelve modules (EPUB 3
Upgrade, Chapter Markup, TOC Generation, Whitespace Normalizer, Ellipsis,
Apostrophe, Scene Break Normalizer, Cover Repair, Running Title Removal,
Metadata Sync, Identifier Standardize, and this one as first written),
setting the module to `false` in the config file's `[modules]` list did
nothing, because the module's own section also says `enabled = true`, the
sections are read after the `[modules]` list, and the section won. The
loader now treats a module as on only if neither place says off. All twenty
switches in `[modules]` were tested and each turns its module off; the
default file leaves everything on; and a module switched off in its own
section still stays off. This only affects people who edit the config file
(the GUI's checkboxes were not affected). The Scene Opener Markers section
no longer carries its own `enabled` line, so `[modules]` is its one switch.

Known limits. A section opener that is the first thing in a file is not
marked (Sandman Slim's four body files each begin with a chapter opener, so
none were missed here). Books whose scene openers are plain capitals with
no distinctive styling are not marked, because they cannot be told apart
from datelines, headings and chapter starts. And turning these into
chapters was deliberately not done: it would need a title for each, and
sections this short do not read as chapters; if Jacob later wants an
opt-in "treat these as chapters" setting, it would be a separate decision.

## Fixed: a chapter title written as a paragraph was indented by line break removal (2026-10-06)

Jacob compared Before and After for "Pilgrimage to Hell Chapters" and saw
the Prologue heading come out indented after repair (flush left before),
and also noticed it was not split from the copyright page.

Cause of the indent. In this book the Prologue and Epilogue headings are
paragraphs, not heading tags: `<p class="calibre1"><strong><br/>
<strong>Prologue</strong></strong></p>`. The book's stylesheet gives that
paragraph class `text-indent: 1.5em`. A paragraph's indent applies only to
its first line. With the `<br/>` first, the first line is the empty one and
"Prologue" sits on the second line, flush left. Stray Line Break Removal
deletes a `<br/>` at the very start of a paragraph, which moved "Prologue"
onto the first line, where it picked up the indent (and lost the blank line
above it). The repair did what it is designed to do; the effect on a title
is the problem.

There was also a gap in the chapter-header rule added on 2026-10-04: it
only recognized chapters from the winning numbered sequence ("Chapter One"
to "Chapter Seventeen"), so a Prologue and Epilogue, which the analysis
confirms as unnumbered chapters, were not seen as headers at all.

The fix:

- `headings.py`: `chapter_marker_elements` now includes every confirmed
  chapter start (the confirmed boundaries, unnumbered chapters such as
  Prologue and Epilogue, and part markers), not just the numbered
  sequence. This also means the blank space under a Prologue or Epilogue
  is protected the way it is under any other chapter header.
- `linebreaks.py`: a leading `<br/>` at the start of a chapter header that
  is written as an ordinary paragraph is kept. A leading `<br/>` at the
  start of a real `<h1>` to `<h6>` heading is still removed, as before:
  that gap above an `<h2>` is the extra space this repair removes, and
  headings are not indented like body paragraphs (the 17 numbered
  chapter headings in this book, which are `<h2>` tags, are unchanged).

Verified on the book: the Prologue and Epilogue keep their line break in
the repaired file (the old code removed both), the repaired file passes
strict XML and manifest checks, word count is identical, and a second pass
makes zero changes. Only five of the 24 books tested had a different set
of recognized chapter headers with the new code (Pilgrimage to Hell,
Images-PageNumbers, RunTogetherText, War and Peace and the First Mountain
Man book); repairing each with the old and new code, only Pilgrimage to
Hell differs, in two files, and only by those two kept line breaks. Rules
of Prey and the other books are identical.

Not changed, and recorded as an open item: the Prologue is not split from
the copyright page. In this book the file `..._split_002.html` holds the
copyright page followed by the Prologue (the original conversion split only
at the numbered chapters), and the table of contents has no Prologue or
Epilogue entry. The Review tab offers a file for splitting only when it
holds two or more chapter starts, because a single chapter start is
normally the beginning of its own file. Here the one chapter start comes
after real front matter, so splitting there would give a front-matter file
and a Prologue file, and Phase 3c would add the missing contents entry.
Options: offer such a lone chapter start in the Review tab (when
substantial text precedes it), apply it automatically, or leave it. The
Epilogue is already offered, since its file holds Chapter Seventeen as well.
No decision yet.

## Done: Prologue split from the copyright page, and split chapters missing from nav.xhtml (2026-10-06)

Jacob expected a Prologue sharing a file with the copyright page to be
handled by chapter detection. Detection does find it: `map-structure` lists
the Prologue as an unnumbered chapter at "sequence only" confidence (the
table of contents has no Prologue entry). The gap was in the splitting
gate. Review offered a file only when it held two or more chapter starts,
on the reasoning that a single chapter start is just the top of its own
file. The split command said as much: "No file in this book has 2+ chapter
boundaries to split." The splitting itself handles a lone boundary fine:
forced at the Prologue, it gives a copyright file (213 words) and a
Prologue file, and adds the missing contents entry.

Change (`gui/app.py`, `review.html`): the book's FIRST chapter start is now
offered on its own when it is alone in its file and at least 15 words of
text come before it (front matter). It needs only that one boundary
accepted, carries a note explaining the split, and is never pre-checked,
even if corroborated, so it always takes an active choice. It counts in the
Overview's "to review". A first attempt offered any lone boundary that
followed text; that put 17 items in OmnibusExample and 11 in
ChaptersMisaligned, because in those books the text before the boundary is
the tail of the previous chapter (a file cut by size), a different case. The
rule was narrowed to the first chapter, which leaves exactly one lone group
across all 24 books tested: this Prologue.

Found while testing, and fixed (`toc_refresh.py`, `engine.py`): splitting
rewrote the NCX but not the in-memory contents list that EPUB 3 Upgrade
builds `nav.xhtml` from, so split books ended with a stale nav. With every
Review boundary accepted and the pushed code, nine of fourteen books had a
wrong nav: BrokenSentences 1 entry against 78 in the NCX, Watermarks 1
against 25, RunTogetherText 1 against 6, CrossReferences 1 against 5,
ChaptersMisaligned 1 against 13, Omnibus 70 against 79, Sidewinders 33
against 37, PartiallySplit 3 against 5, and ChaptersNotAligned-New had all
27 entries but pointing at the pre-split file (`main.xhtml#...`) instead of
the files the chapters moved to. A split now refreshes the in-memory
contents from the NCX or nav, so nav and NCX agree and link to the right
files.

Verified: for the 14 books with Review candidates, old and new code give
identical output with only the pre-ticked boundaries, apart from the two
Pilgrimage files changed by the earlier line-break fix; with every boundary
accepted, the only other difference is `nav.xhtml` in those nine books (NCX
counts and every chapter file identical). Pilgrimage to Hell with the three
boundaries accepted: copyright page and Prologue in separate files,
Prologue and Epilogue in the contents (19 entries, no link to a missing
file), valid XML, a second pass makes zero changes. A 2-word count
difference against the original is the whitespace repair merging "…" with
a following quote mark, identical in the old code.

## Done: gap between indented body paragraphs (2026-10-07)

Jacob repaired "Pilgrimage to Hell Chapters" and still saw a blank line
between every pair of paragraphs, which he took to be the stray line breaks
Stray Line Break Removal is meant to handle.

What the book contains. There are no `<br/>` tags between paragraphs in the
repaired file (the only one left is the deliberate one before "Prologue").
Every body paragraph is `<p class="calibre1">`, and that class is declared
with `text-indent: 1.5em`, `margin-top: 1em` and `margin-bottom: 0.25em`. A
reader draws the indent and a blank gap between paragraphs. The gap is
stylesheet spacing, not markup, so the line break repair never saw it. An
indent and a gap both mean "new paragraph"; books normally use one.

New repair, `modules/paragraph_spacing_repair.py` ("Paragraph Spacing"),
on by default, switched with `paragraph_spacing_repair` in `[modules]`. When
the book's dominant body-text class (the class analysis identifies with
high confidence as the main text) has BOTH a non-zero indent and a gap of at
least 0.5em, it sets that class's `margin-top` and `margin-bottom` to 0 and
keeps the indent. It does not touch: a book that is indented with no gap, or
gapped with no indent (block style); any class other than the dominant
body-text one; a class declared with the `margin` shorthand; or a rule that
shares its selector with other classes. Works on external stylesheets and
embedded `<style>` blocks, and sits in the Overview's Styling and Fonts box
("Remove the gap between indented paragraphs") and the fixed-layout guard
list.

Jacob's rule that the space under a chapter header is never reduced is
kept: because the paragraph right after a heading takes its top margin from
this same class, rules are appended that give the paragraph after any
`h1`-`h6`, the paragraph after a chapter marker, and a chapter title written
as a paragraph its original top margin back. Only the gap between ordinary
body paragraphs is removed.

Checked against all 24 books: only two have an indented, gapped body class,
Pilgrimage to Hell (`.calibre1`, 2,900 paragraphs, 1.5em indent, 1em gap) and
RunTogetherText (`.calibre5`, 337 paragraphs, 1em indent, 1em gap); every
other book is left alone by construction. Repairing both with the old and
new code, only the stylesheet differs (plus the two Pilgrimage files changed
by the earlier line-break fix): the body class now has zero top and bottom
margin and its indent unchanged, and the header-spacing rules are appended.
A second pass makes zero changes on both. The Overview lists the repair
ticked for Pilgrimage.

Known limit: this is a stylesheet change, so it cannot be seen without
opening the book in a reader; the Before / After tab shows the book with its
own stylesheet and will show the difference. A book whose spacing is set with
the `margin` shorthand, or inline on each paragraph, is not changed.

## Done: GUI redesign Phase 3, metadata notes, Waitress, Review badge (2026-10-09)

The last phase of the GUI redesign (`docs/gui_redesign_plan.md`). Nothing in
the engine, the CLI or any repair or analysis module changed; the only file
outside `src/gui/` and `docs/` is `requirements.txt` (Waitress added).

- **Metadata notes.** Each metadata field that a ticked repair is going to
  change now says so, with the new value and a "Use it now" button (new
  `gui/metadata_preview.py`, route `/book/<id>/metadata-preview`). The preview
  runs Title Cleanup, Metadata Sync, Identifier Standardize and Author
  Initials, in the engine's order, on a throwaway copy of the book with the
  saved edits applied, so it has no rules of its own. One button fills in
  every pending change from the same repair, because Title Cleanup only fixes
  the author while the title still looks like a filename. Checked in a real
  browser on a book with a filename-style title: notes appear, one click fills
  both fields, a typed title removes its note, a typed "J R R Tolkien" brings
  back an initials note, edits survive a trip to another tab, and the Fix
  button then writes the clean title, the new cover and the edits.
- **Cover beside the fields**, with "Change cover" as a fold-out.
- **Waitress and favicon.** `main()` uses Waitress when it is installed and
  falls back to Flask's server with a one-line note (both paths started and
  served pages). A blue book icon is served at `/favicon.svg` and
  `/favicon.ico`.
- **Review tab badge**, hidden when there is nothing to look at (The Call of
  Cthulhu has none; every other example shows a count).
- **Safe chapter boundaries are applied by Fix** without the Review tab being
  opened (the open question from Phase 2). On `GutenbergText-ChapterSplit`
  Fix now splits 15 files into 48, `OmnibusExample` 82 into 89,
  `CrossReferences-Synthetic` 5 into 10; `MM21` has none and is unchanged.
  Once the Review tab has saved anything, its ticks decide.
- **Cleanup.** `metadata.html` and `repair.html` deleted, two unused imports
  removed.

Acceptance run: a full session (edit, cover replace, review tab opened, Fix
with Replace original, reopen) on a standalone book and on a Calibre-managed
layout built for the test. Both produced the backup and the renamed file, the
Calibre run synced series and subjects to `metadata.opf`, and the repaired
book reopened as "Nothing to fix". All 21 example books plus the test book
render every tab. The CLI `analyze` command still runs.

Known, not changed: Metadata Sync only copies values that the two sides agree
on, so a publisher typed in the GUI changes the EPUB but not Calibre's
`metadata.opf` when Calibre already has a different publisher. That is the
existing sync rule, not something this phase touched.

## Done: adding paragraph indents when a book has none (2026-10-09)

Jacob noticed that a converted FB2 ("To Kill a Mockingbird") has no
paragraph indents: every body paragraph is a bare `<p>` and the converter's
stylesheet says `p { margin: 0 }`, so the book is a wall of text with
nothing marking where a paragraph starts. An indent and a gap are the two
ways a book marks a new paragraph, and this one has neither.

New module `modules/paragraph_indent_repair.py` (Paragraph Indent), the
other half of Paragraph Spacing: that one removes a gap when there is also
an indent, this one adds an indent when there is neither. Stylesheet only,
no chapter file is touched. It acts only when all of these hold:

- One kind of paragraph (bare `<p>` or one class) is at least half of the
  ordinary paragraphs, there are at least 30, and their median length is at
  least 40 characters (so verse, scripts and lists are left alone). The
  existing class analysis could not be used, since it works by class name and
  these paragraphs have none.
- The stylesheet gives it no indent, or an explicit zero.
- The stylesheet explicitly gives it no gap (both margins under 0.5em). A
  paragraph with no margin declared at all is left alone, since readers draw
  their own default gap there.
- Fewer than 10 percent of the paragraphs fake an indent with leading spaces
  or an inline text-indent.
- Nothing could be indenting it some other way: a `p + p` rule, an indented
  wrapper `div`, an `!important`. When in doubt it does nothing.

What it adds is one block at the end of the stylesheet that already styles
those paragraphs: `p { text-indent: 1.5em }`, then exceptions so these stay
flush: epigraphs, quotes, poems, table and list cells, subtitles, centered or
right-aligned paragraphs (by class or inline style, which includes the
`* * *` scene break lines), and chapter title paragraphs. The first paragraph
after a heading, a rule or a scene break is also left flush, the way printed
books do.

Config (`[paragraph_indent_repair]`, and the switch in `[modules]`): on by
default; `indent = "1.5em"` (any CSS length; an unusable value falls back to
1.5em) and `flush_first_paragraph = true`. It sits in the Overview's Styling
and Fonts box as "Add paragraph indents where the book has none", and is on
the fixed-layout guard list.

Checked: the Mockingbird FB2 (3,353 paragraphs) gets the block; chapters are
byte-identical, a second run makes zero changes, and a render in a browser
shows indented paragraphs with the first paragraph under each heading flush
and the epigraph page unchanged. Run on all 21 example EPUBs, it finds
nothing to do in any of them: 6 already indent, 7 have a gap between
paragraphs, 5 have too few `<p>` paragraphs to judge (OmnibusExample has none,
it uses divs), 1 is short lines, War and Peace fakes its indent with spaces
or inline styles, and The Call of Cthulhu has a stylesheet too unusual to be
sure. Of the converted examples, FB2-Example (the same book) and
FB2-ForeignLanguage get indents; the MOBI and AZW3 books already have them.
Config options, the CLI repair path, the GUI Overview and Fix, and a reopen
of the fixed book (nothing left to do) all checked. All 21 books render
every GUI tab.

Known limits: a book that fakes indents with leading non-breaking spaces or
a `<br/>`-based layout is not changed; the indent is a stylesheet rule, so it
shows only in a reader that applies the book's stylesheet; and the amount is
the same for every book (set it in the config file).

## Sandman Slim leftovers: stylesheet, junk files, mid-word hyphens (2026-10-12)

The last three items from the Sandman Slim (Kadrey) findings list, built as
three repair modules. Each follows the project's usual shape: a switch in
`[modules]`, its own config section, a place in the Overview and the Repair
tab, and a second run that changes nothing.

**Embedded Stylesheet Consolidation** (`modules/stylesheet_dedupe_repair.py`,
`stylesheet_dedupe_repair`). Sandman Slim has a 42 KB block of style rules
pasted into the `<head>` of 12 files. When the same `<style>` block (spacing
ignored) sits in at least two files, the first copy is written to a new shared
file (`stylesheet.css`, or the next free name, in the pages' folder), added to
the manifest, and every copy is replaced in place by a `<link>` to it, so the
order of the rules does not change. Left alone: a block only one file has or
that differs between files, a block with a media attribute, a file that holds
the same block twice, and a block that uses `url(...)` or `@import` when its
files sit in different folders (the paths would break). Option `min_size`
(1024 bytes): the 60-byte `@page` rule that many converters stamp into every
page (it repeats in 5 of the example books) is not worth a new file. Skipped
on fixed-layout books.

**Junk File Removal** (`modules/junk_file_repair.py`, `junk_file_repair`).
Two parts, each with its own option. `remove_known_junk` removes
`calibre_bookmarks.txt`, `.DS_Store`, `Thumbs.db`, `ehthumbs.db`,
`desktop.ini` and the `__MACOSX` folder, never anything in the reading order
and never anything else in META-INF. `remove_duplicate_images` removes a
picture that is a byte-for-byte copy of another, keeping the declared cover
(else the copy the book uses). A page that shows the removed copy is pointed
at the kept one first. A copy used from a stylesheet, a link, the guide, or
named in `encryption.xml` is left alone. A picture with no identical twin is
never touched, used or not. On the fixed-layout guard list, since a repeated
page picture can be deliberate in a comic.

**Mid-Word Hyphen Repair** (`modules/hyphen_leftover_repair.py`,
`hyphen_leftover_repair`). Joins a leftover line-break hyphen inside a word
("colum-barium" to "columbarium"). There is no dictionary, so the book is the
evidence: a pair `AAA-BBB` is joined only when at least one half never appears
as a word on its own in the book, the joined word appears elsewhere at least as
often as the pair, the first half is not a prefix (re, non, self, mid, ...),
and both halves are plain lowercase letters (a leading capital is allowed and
kept). The first version also joined real compounds ("gun-fighter",
"wheel-chair", "bear-claws") because the joined spelling happened to occur; the
"one half is not a word" rule removed those. Headings, the contents page, code
and style blocks, and anything glued to an apostrophe are never touched. It is
on the fixed-layout guard list.

Checked: a synthetic book carrying all three problems (three pages with the same
stylesheet, three junk files, two pairs of duplicate pictures, split words and
look-alike compounds that must stay) comes out right and a second run makes zero
changes. Run on all 21 example EPUBs: no crashes; a second pass over every
output makes zero changes; the fixed-layout books are unchanged; every manifest
file exists and every page parses; word counts only drop, by 1 to 21 words per
book (the joined hyphens). Junk File Removal drops `calibre_bookmarks.txt` from
15 books and 2 duplicate pictures (GutenbergText-ChapterSplit and
Watermarks-SmallChapterNumbers; the fixed-layout example is left alone). The
stylesheet module finds nothing to do in any example (their repeated blocks are
the tiny `@page` rule). Tried on the real Sandman Slim file (uploaded afterwards): the 42 KB block that
12 pages carried (42,025 bytes) becomes one `text/stylesheet.css` linked from
those 12 pages (a page drops from 197 KB to 156 KB); `calibre_bookmarks.txt` is
removed; the unused PNG copy of the cover (`images/9780061999444.png`) is
removed; and 7 split words are joined (store-fronts, moto-cross, car-jacking,
moth-erfucker, junk-yard, Lurk-ers, block-buster), which is exactly 7 words
fewer in the book text and nothing else. The repaired book passes the manifest
and XML checks and a second run makes zero changes.

Two things from the original findings list are NOT caught on the real file.
"colum-barium" appears once in the whole book and "columbarium" never appears
spelled out, so the book gives no evidence and it is left alone (the same goes
for nonabhor-rent, redeco-rating, nec-romancing, un-filtered and down-loaded;
that needs a dictionary, which the project does not have). The two logo files
(`logo.jpg`, `logo.1.jpg`) are the same picture saved twice but differ by
JPEG noise (a mean difference of under 0.5 out of 255), and both are used, one
on the title page and one on the publisher page; proving two files are the same
art needs an image library, so they are left alone.

The third part of Junk File Removal, `remove_unused_cover_copy`, was added for
the PNG: a picture that nothing refers to, that is not the declared cover, and
whose width and height equal the cover's is removed. It is deliberately narrow
because there is no image library to compare the art itself. It finds nothing
in the 21 example books.

Known limits: a hyphen split that the book never spells joined anywhere (it
appears once) is left alone, and so is a real compound a book happens to also
spell joined with no space. Not caused by this work, noticed during checks: in
The Call of Cthulhu and War and Peace some pages still point at a cover picture
under its old name after Cover Repair renames it (the same dead links exist
without these modules).

## Prologue header style and blank line above chapter headers (2026-10-13)

Found in "Pilgrimage to Hell" (Deathlands 1). After splitting, the Prologue was
found but left looking like body text (an indented bold paragraph, not styled
like "Chapter One"), the real Prologue lost out to a stray word "Prologue" on the
copyright page when the chapter analysis folded repeated markers, and chapter
headers sat hard against the top of the page.

What changed:
- Splitter now stamps each header it splits at (`data-ebookfix-split`), and the
  chapter analysis treats a stamped header as the real one when a marker repeats
  across files. The copyright page no longer gets wrapped as a chapter.
- Chapter Header Spacing now also restyles a plain-paragraph header (Prologue,
  Epilogue) to the tag and class of the book's other chapter headers, flattening
  bold and line-break wrappers. Setting: `match_header_style` (on by default).
  It needs at least one heading-tag chapter header in the book to copy from.
- Chapter Header Spacing now keeps `lines_before` (1 by default) real blank
  lines above each chapter header, as a blank paragraph rather than a margin,
  since margins are ignored by many readers. The 2 line minimum under headers is
  unchanged, and now applies to the Prologue too.
- Paragraph Repair keeps a blank line sitting directly above a chapter header,
  the same way it already keeps the space below one.

Results: the Pilgrimage file now has Prologue and Epilogue styled as `h2.calibre5`
with 1 line above and 2 below, finishes in 2 passes, and all 21 example books
repair with no change in word count and a stable second run. Known limit: the
stale cover links (Call of Cthulhu, War and Peace) are still the next item.

## Stale cover links after the cover is renamed (2026-10-13)

Found while checking Call of Cthulhu and War and Peace: Cover Repair renames the
cover picture to `cover.jpg`, but these Project Gutenberg books also name the
cover in a `<link rel="icon" type="image/x-cover">` tag in the head of every
page (one page in Cthulhu, 366 in War and Peace). Cover Repair only updated
`<img>` and SVG `<image>` tags, so after the rename those tags pointed at a file
that no longer existed.

What changed:
- The shared cover rename code (`rewrite_chapter_image_references` in
  `cover.py`, used by Cover Repair and by Replace Cover) now also updates
  `<link href>` and `<a href>` tags that point at the old cover file.
- A book already repaired by an earlier version has dead cover links whose old
  name can no longer be worked out. `repoint_stale_cover_links` finds a `<link>`
  that declares a cover or icon picture (rel `icon`, `coverpage` or `cover`, or
  a type containing `cover`) and whose file is missing from the book, and points
  it at the real cover. A link to a file that exists is never touched. The
  Cover Repair preview lists these as "Stale cover links".
- New setting: `fix_stale_links` under `[cover_repair]` (on by default).

Results: both books now repair with no dead cover links. A War and Peace copy
that was broken by the old version (367 dead links) is healed on a new run, and
a second run changes nothing. All 21 example books repair with no change in word
count, valid XML on every changed page, and the only differences from the
previous version are the cover links and the OPF modified timestamp.

Not caused by this work, noticed during checks: in both books the NCX still has
an entry for the Project Gutenberg footer page (`#pg-footer-heading`) after
Gutenberg Boilerplate removal deleted that page, so the NCX points at a missing
file. It is not fixed here.

## Series from the title and from Open Library (2026-10-13)

Jacob noticed that some titles carry their series ("Title (Series #3)"), asked whether it could be suggested along with the title and author, and found that the ISBN lookup never filled in a series. The cause of the second part was simple: the lookup never asked Open Library for one, and the plan said series was not suggested.

What changed:
- `metadata/title_cleanup.py`: new `parse_embedded_series` reads a series tag inside a title (trailing `(...)` or `[...]`, or a leading `Series #N:`), with an explicit marker required (`#`, `Book`, `Vol`, or "Book N of the Series"). Words like Book, Part, Volume and Season are never taken as a series name. New `parse_series_text` splits a catalog entry such as `Sandman Slim ; 1`.
- `suggest_from_filename_title` (the one place both the repair and the Metadata form use) applies the new rule when the book has no series yet. New setting `read_embedded_series` under `[title_cleanup]` (on by default). The report line reads "Series tag taken out of the title", and the Overview flags "title has the series written in it".
- `isbn_lookup.py`: reads the edition's `series` list and suggests name and position as blanks-only suggestions; the title search checks the first edition found. The Metadata tab shows one combined blue note under the Series fields with a Use it button, and Use all suggestions includes it.
- New planning note `docs/series_labeling_plan.md` for the larger series work.

Results: a test copy of The Call of Cthulhu with the titles "The Call of Cthulhu (Mythos Tales, Book 2)" and "Mythos Tales #2: The Call of Cthulhu" repairs to "The Call of Cthulhu" with series "Mythos Tales", book 2 (both conventions); "The Call of Cthulhu (Unabridged)" is left alone. All 21 example books repair with no change to any title or series. Known limit: the Open Library part was tested only against records written in its documented format, because the build environment cannot reach the site, so please try a few real books and tell me what comes back.

## Omnibus splitter: one EPUB per book (2026-10-14)

The repair phase of `docs/omnibus_splitter_plan.md`, simple version. New `ebook_fix/omnibus_split.py` and a `split-omnibus` command (`--dry-run`, `--allow-medium`, `-o FOLDER`). It uses the existing detection, then writes one finished EPUB per book: own pages only (shared front matter to Book One, shared back matter to the last book), omnibus cover picture kept in every output, own title, a new unique ID per book, contents trimmed, unused pictures removed. Each output is checked after writing. The original is never touched.

Two real cases turned up on `OmnibusExample.epub` and are handled: the omnibus's own contents page (other books' entries are removed from it), and a single notes page shared by both books (each book keeps a copy trimmed to its own notes; a page used by only one other book moves to it).

Results: both omnibus files in `examples/` split correctly (the medium-confidence one only with `--allow-medium`), with zero broken links or anchors and every page's text unchanged except the contents and notes pages; all outputs repair without errors; the other 20 examples report no omnibus. Not tried: Ravaged Land, Tales of Talon and the Tarzan collection (not in `examples/`). Not wired into the GUI yet. Notes are not renumbered.

### TOC from numbered-title chapters confirmed by the book's own contents page (2026-10-14)

Chapters that start with a plain numbered title ("1. OUT TO SEA") are case 3 markers and normally go to manual review. When the book has no real table of contents (none, or one or two placeholder entries) and its own contents page links straight to those headings, the TOC Generation repair now builds the TOC from them (`src/ebook_fix/toc_corroborated.py`). It only trusts a list that counts 1, 2, 3 with no gaps, has at least 5 chapters, and is linked from the contents page for at least 80 percent of them; the few unlinked ones get an anchor on the heading. Labels are the author's own link text. A contents list that the normal detector read as chapters (most entries on one page) is replaced by this list when it spreads across the book. Found on the books split out of the Tarzan omnibus. Books with a real TOC are untouched, and every other example gives the same result as before.

### Opening and running progress, and chapter header spacing for numbered titles (2026-10-15)

- The first page now shows a line under "Opening ..." that says what the program is doing (reading the book, which page it is on, which check is running). The same line shows under the Fix This Book button while repairs run, and under the Split button while an omnibus is split. It reads `/progress`, which the analysis, the repair engine and the splitter update through an optional progress function (`EPUBAnalyzer.analyze(progress=...)`, `Engine.progress`, `split_omnibus(log=...)`).
- Numbered-title chapters that the book's own contents page confirms ("1. OUT TO SEA") are now recognized as chapter headers (`BookChapterSummary.corroborated_titles`, used by `headings.chapter_marker_elements`), so Chapter Header Spacing gives them the same gap as other chapters and Paragraph Repair no longer turns that gap into a "* * *". Found on the Tarzan books after a split.
- Chapter Header Spacing now puts its gap paragraphs around the header's paragraph, not inside it. Before, a header found as an inline span got a paragraph nested inside it (or inside a footnote link). On the example books this removed 116 nested paragraphs; no other output changed.

### Omnibus splitter loose ends (2026-10-16)

Three additions to `ebook_fix/omnibus_split.py` (plus `title_index` on each detected book in `omnibus.py`, and new lines in the `split-omnibus` command output and the split result page):

- Each book gets its own ISBN when one is found next to the word "ISBN" on a copyright-style page inside its own pages (valid check digit; ISBN-10 converted to ISBN-13). The omnibus's own ISBN, a number shared by several books, and a page naming two or more of the omnibus's books are never used. It is added as a second identifier; the generated UUID stays the main ID.
- Shared front matter (before Book One's own title page: cover, copyright, ad and "Books by" pages, forewords) and shared back matter (the author-level run at the very end) are copied into every book that does not hold the originals, and listed in each book's contents. The omnibus's title page and contents page are not copied.
- On a notes page a book keeps, notes are renumbered 1, 2, 3 in the text and on the page, only when the existing numbering is a clean count-up that every mark and entry agrees on.

Results: OmnibusExample, Ravaged Land, the First Mountain Man file (medium) and the 25-book Tarzan collection all split with no problems reported; Guns of the Mountain Man now has notes 1 to 13 instead of 11 to 23; splitting twice gives identical files; sample outputs repair with no errors and a second repair changes nothing; the other 19 examples report no omnibus. Per-book ISBNs were tested on a synthetic copy only, since no real example carries one. Not built: a contents page for Book Two and later. See `docs/omnibus_splitter_plan.md` for the rules and known limits.

### Placeholder X links relinked to their chapters (2026-10-16)

Nine of the 25 books split out of the Tarzan omnibus (2, 8, 9, 11, 15 to 19) have contents-page entries for chapters whose titles contain quotation marks ("Chapter 12. "Tomorrow Thou Diest!"") whose link is a run of X's, a placeholder that goes nowhere; the omnibus itself has them too. Dead Link Cleanup already removed those links (keeping the text), which left holes in the contents list. It now tries one more match before removing a link to a missing file: the chapter whose opening heading is the link's text, compared ignoring case, punctuation and a leading "Chapter" (`dead_link_repair.py`: `_heading_key`, `_top_blocks`, `_anchor_for`). The heading has to be one of the first three text blocks of exactly one other page; the link's own page, and any page that links to eight or more pages (a contents page), are never matched. The link goes to the heading's own anchor, not a page-break marker, when it has one. Anything unmatched or ambiguous is removed as before. The same `repoint_from_contents` switch controls both matches.

Results: of the 20 X links in the Tarzan collection, 18 now point at the right chapter (each checked against the heading on the target page); 2 in Book 2 are still removed, because "Chapter 5" starts partway down Chapter 4's page with no heading at the top of a page to point at. Comparing the old and new module on all 52 books (the examples plus the omnibus outputs), 43 give identical findings and the 9 that differ are exactly the Tarzan books, each only moving from "remove" to "relink". All 9 repair with no errors and no broken links, and a second repair changes nothing.

### Crossfire follow-ups: extra page breaks, Teaser Chapter, default language, contents lists (2026-10-17)

Four items from Jacob's review of The Loner: Crossfire.

- Blank page before every chapter. Each chapter file opened with a blank paragraph that carried `page-break-after`. A reading app already starts every file on a new page, so the forced break added a second one and showed an empty page. New module `modules/extra_page_break_repair.py` (Extra Page Break Removal, switch `extra_page_break_repair`, on by default, listed in the Repair tab and the Structure box of the overview) removes forced-break declarations (`page-break-before/after`, `break-before/after`, inline styles only) that have nothing visible between them and the start or end of their file, or between them and the previous forced break. A break after real text or a picture is never touched. Chapter Markup and Class Standardize no longer add a break when the shared helper `page_breaks.chapter_break_target` finds that nothing visible comes before the chapter in its file, or that a forced break already sits between the last visible content and the chapter (a blank spacer paragraph, or an empty page-break div).
- Review tab, Front/Back Matter: new label "Teaser Chapter" (back matter). A page after the last chapter that opens like a preview of another book ("Turn the page for an exciting preview of ...", "excerpt from", "sneak peek") is now guessed as a teaser chapter at medium confidence, so it still shows for review. The dropdown is grouped under "Front of the book" (Cover through Front Matter, then Prologue), "Main story" and "Back of the book" (Epilogue, Teaser Chapter, then the rest). The grouping is display only: Prologue and Epilogue still count as part of the main story.
- Metadata tab: a "Use default language" button next to the Language dropdown, driven by the new `[metadata_repair]` option `default_language` ("system" by default, which uses the computer's language and falls back to English; a code such as "en"; or "off" to hide the button). The tab says when the book's language is blank or undetermined ("und", "unknown" and similar).
- Contents lists in the Review tab. The whole-file contents-page check only looked at the first ten files, so a second contents page at the end of a book was missed; it now checks every file, with a stricter bar past the tenth (the page must open with "Contents"). The embedded-list check now also accepts a later or earlier real set of the same numbers (a list that follows the story). New `drop_link_list_candidates`: five or more chapter-like entries in one file whose whole text is a link, each to a different place, are a contents list and are never offered for splitting. The Crossfire file as uploaded had already been repaired and showed no split candidates, so this could not be reproduced on it; both of its contents pages (front and end) are recognized.

Results: on the 23 example EPUBs the Review candidates and front/back-matter guesses are identical before and after; only redundant page breaks changed (for example MM21 120 to 0, Ravaged Land 369 to 6, Sidewinders 192 to 0). All outputs are valid XML, word counts are unchanged and a second repair finds nothing more to remove, apart from 21 trailing breaks in the two omnibus examples that are created by the omnibus split after this module runs.

### Series labeling, second step (2026-10-17)

Item 5 of Jacob's 2026-10-15 list. Series tags in titles now accept spelled-out numbers and capital roman numerals after a marker ("Book Three", "Vol. IV"). A title tag that names the series the book already has is taken out of the title without touching the series. Split omnibus books are labeled with a series: the `split-omnibus` command takes `--series NAME` and `--series-start N`, the Overview split form has the same two fields, and a series tag inside a book's own title sets that book's position. With no series given, the omnibus's series name is carried over without a position as before. Series name tidying and a library-level view stay as undecided ideas in `docs/series_labeling_plan.md`.

Results: Ravaged Land split with `--series Eventuality` gives books 1 and 2 with both series conventions written; the other omnibus examples split as before; all earlier tag forms parse the same.

### Omnibus: tables of contents for every book, page breaks, series names (2026-10-17)

- Split books left with a thin table of contents and no contents page of their own now get one built from their own chapter headings (`_rebuild_toc_from_chapters`), after the existing contents-page rebuild has had its turn. It only acts on a complete numbered run (1 to N with nothing missing, at least 3 chapters), only when no later heading carries the next number, and only when the text after the last chapter does not dwarf a typical chapter; anything weaker leaves the book as it was. Headings get an id so each entry points straight at its chapter. All four omnibus examples already had a good table of contents, so nothing changed on them; the new path was checked by thinning 31 split books' tables and rebuilding them (12 rebuilt, 19 correctly left alone).
- Every split book now gets the Extra Page Break Removal cleanup, which clears the trailing breaks the split used to leave (0 left in the Tarzan, Ravaged Land and OmnibusExample outputs).
- Series names are tidied to the proper spelling with a leading "The" when known (see `docs/series_labeling_plan.md`, third step). New file `series_names.txt` in the project root.

### Missing space before italic text, and small-caps runs (2026-10-18)

Two items from Jacob's review of The Loner: Crossfire.

- Words glued together before italic text ("have to" + "have" showing as "tohave"). Cause: Whitespace Repair strips a text slot's trailing space unless something inline follows it, and for a span with no element children and no tail of its own it only looked at that tail. Calibre-style books put each italic word in its own sibling span, so `<span>... to </span><span><span class="italic">have</span></span>` lost its space. `whitespace._trailing_glue_sensitive` now asks the new helper `_inline_follows`, which looks at the next sibling and, for the last child of an inline parent, at what follows the parent. Block boundaries still strip as before. On the uploaded Crossfire file the old and new rules differ on 215 text slots, every one keeping a space the old rule removed and none the other way; the same fix covers any span followed by an inline sibling (bold, small caps, links). Repair on five example books gives identical text except 2 files of RunTogetherText that regain a lost space; second repairs change nothing. A book that was already repaired with the old code keeps the glued words, so it has to be repaired again from the original.
- Small caps and other size runs inside paragraphs. Text Size (`modules/text_size_repair.py`) now also finds classes whose text shows at less than `inline_min` or more than `inline_max` times the book's normal text size (0.9 and 1.1 by default, config options `inline_min`, `inline_max`) and writes a closing stylesheet rule that moves the class to the nearest limit, so the 0.556em used for "CARL MONROE, ATTORNEY AT LAW" becomes 0.9em. It is on by default and has its own switch, `fix_inline_size`. A class is only changed when at least one use is a run inside a paragraph that is otherwise normal-sized text (20 or more characters of it), every use is out of range by the same amount (within 2 percent), the class is never used on normal-sized text or above the paragraph, no element carries two sized classes, and no use is one or two letters (a drop cap). Classes that only size whole paragraphs (fine print) are left alone. Whole-block uses of a changed class (the CROSSFIRE subtitle, the Table of Contents heading) move with it. It runs after the body-size fix, using the sizes that fix produces, so one repair of an unrepaired Calibre/MOBI conversion ends with the right sizes, and a second run finds nothing. Findings appear under Text Size as "Text runs much smaller or larger than the rest".

Results: the Crossfire file gets one stylesheet rule (`.calibre3 { font-size: 0.9em; }`) and nothing else changes; a second repair makes no change. Across the example EPUBs no other book is flagged (Omnibus-RavagedLand was at first, from its drop caps at 325%, which is why initials are excluded).

### Mid-Word Hyphen Repair made stricter (2026-10-18)

Jacob saw real hyphens disappear from hyphenated words after a repair. The module (`modules/hyphen_leftover_repair.py`) joined a pair when only one half was a non-word in the book and the closed spelling appeared at least as often. That is true of many real compounds a book also spells closed once. Surveying the example books with the analyzer, the old rules would have joined about 50 pairs, most of them real: "bow-legged", "barrel-chested", "sun-baked", "black-snake", "hand-sewn", "demi-god", "passers-by", "good-byes", "orang-utans", "Sugar-loaf". The rules now require all of these, in addition to the earlier ones:

- Neither half is a word of its own anywhere in the book (it was: not both halves).
- Each half is at least three letters (it was two), which keeps stutters and syllable splits such as "Pa-pa" and "Do-reen".
- The pair appears hyphenated only once in the book. A repeated hyphenated spelling is the author's own; a line-break leftover is a one-off.

The new rules can only join fewer pairs than the old ones, never more. On the examples the joined pairs fall from about 50 to 12 ("cal-lused", "uninter-pretable", "rul-ership", "accord-ing", "Att-ention" and similar leftovers; "techno-weenies", "bat-wings" and "zig-zag" are still joined wrongly, because the book gives no evidence they are real compounds). A leftover hyphen that is not joined is left as it is. Repairing the affected examples again changes nothing.

The Crossfire file as uploaded had already been repaired, so which pairs were joined in it could not be checked; none of its remaining joined words ("bulletshattered", "tightlipped", "twentyfive-cent") can come from this module under either the old or the new rules (both halves of "bullet-shattered" are ordinary words in the book, "twenty-five-cent" has three parts, and "tight-lipped" appears three times hyphenated).

### Extra content removal, step 3: Overview box, Review tick, command line report, omnibus (2026-10-19)

Step 3 of `docs/backmatter_cleanup_plan.md` wires the extra-page removal into the program. The Overview gets an "Extra content" box (only when a book has extra pages) with a checkbox per kind of page: advertisements, newsletter sign-ups, teaser chapters, "Also by" pages, About the Author pages and publisher pages. Each starts at the config file's switch, is saved in the session as it changes, and only removes pages sure enough for `automatic_confidence`. The Review tab's Front/Back Matter list gets a "Remove this page when fixing" checkbox on pages of those kinds, which removes one less-sure page by hand (config option `remove_pages`, set by the program for that run and not meant for the config file). The `analyze` command prints an "[Extra Content]" section with the same counts and what the current settings do (`--details` lists the pages), and `split-omnibus` runs the removal on each new book so shared back matter copied into every book goes when its switch is on. Fix This Book always runs Dead Link Cleanup together with Extra Content Removal, because the Overview cannot count links to a page that is still there; this fixed two dead links left in a fixed Ravaged Land. Details and test results are in the plan's "Step 3 results".


### Paragraph Spacing: gaps written as a percentage (2026-10-22)

Jacob ran "The Numbers Killer" through the repair and the gaps between paragraphs were still there. The body paragraphs are all `.calibre17`, which has a `text-indent: 3em` and `margin-bottom: 1.54%`. Paragraph Spacing only understood margins written in em, px or pt, so it read `1.54%` as "not a length" and left the book alone. A percentage margin is a share of the page width, so it cannot be compared with the 0.5em threshold directly. The module now counts a percentage margin as about 35 ems of page width times the percentage (`ASSUMED_LINE_WIDTH_EM`), which makes 1.54% about 0.54em, a visible gap, while anything under about 1.4% is treated as too small to be a deliberate gap. Everything else is unchanged: only the dominant body-text class, only longhand margins, the indent is kept, and the space under chapter headers stays as it was.

Repairing the file Jacob uploaded changes only `stylesheet.css` (`.calibre17` now has `margin-bottom: 0`), and repairing the result again changes nothing. The same check on every example book finds the same books as before (only `RunTogetherText.epub`, which was already handled), so no other book is affected.

### Scene Break Markers and Body Paragraph Look (2026-10-22)

Two more findings from "The Numbers Killer", after the Paragraph Spacing fix above.

**"# # #" scene breaks.** The book marks scene changes with a paragraph of "# # #". Scene Break Normalizer only converts horizontal rules, and Paragraph Repair only converts blank spacer paragraphs, so text ornaments were never touched. Worse, with the gap between body paragraphs removed, a marker had no space above or below it. New repair module `modules/scene_marker_repair.py` ("Scene Break Markers", on by default, switch `scene_marker_repair`) turns every paragraph that holds only three or more ornament glyphs ("# # #", "###", "***", "* * * * *", "- - -", a row of dashes or underscores) into a centered "* * *" with no indent and 1em above and below. A "* * *" made by Scene Break Normalizer, Paragraph Repair or Scene Opener Markers is already the right text, so it only gets the same spacing. It acts on the main story only (never a title page, copyright page or a teaser after "The End"), leaves a paragraph with any letter or digit, a heading, a picture, and a one or two glyph ornament alone, and a second run does nothing. It runs after Scene Opener Markers.

**Odd line spacing in Chapter One.** Almost every body paragraph is `.calibre17` (line height 1.2), but a run of paragraphs in Chapter One is `.calibre19`, a copy of the same class with a line height of 150% and its own gap, so they looked spread out. New repair module `modules/body_variant_repair.py` ("Body Paragraph Look", on by default, switch `body_variant_repair`) switches paragraphs to the body class when their class is the same in every way except line height and top and bottom margins. It only acts when the body class is identified with high confidence, the other class is used on at most a quarter as many paragraphs as the body class (so a deliberately double-spaced book or a letter set in its own style is never changed), and it is only ever used on `<p>` elements. The old rule stays in the stylesheet, unused. It runs before Paragraph Spacing.

Results on the uploaded book: 14 markers rewritten, 10 paragraphs switched to the body class, gaps removed, and a second repair run changes nothing. On the example books, the only differences are markers that already read "* * *" (or a row of five stars in Omnibus-Tarzan) getting the spacing, and one stray body class in `RunTogetherText.epub`. Repairing WarPeace-GoodCopy, Omnibus-Tarzan, MM21, RunTogetherText and GutenbergText-HRule twice changes nothing the second time, and every file stays valid XML.

### Line Height (2026-10-22)

Jacob found the line spacing in "The Numbers Killer" tighter than in other books and supplied "Hunter's Moon" as the spacing he likes. Hunter's Moon declares no line height at all, so the reading app's own setting applies. The Numbers Killer (like many Amazon and Calibre conversions) puts `line-height: 1.2` on every body class and on the spans inside, which the app cannot override. The project already counts a fixed line height as a theme-fighting property (`css.py`), like font family, color and size, but nothing removed it unless a class-standardize mapping was applied.

New repair module `modules/line_height_repair.py` ("Line Height", on by default, switch `line_height_repair`, option `min_line_height = 1.4`) removes a `line-height` below the minimum (plain number, em or percentage) from stylesheet rules, embedded `<style>` blocks and inline styles, and adds nothing. It leaves headings, rules whose selectors name a heading tag, code or table element or a class used on a heading, display-size text (font size above 1.1em), `normal` or `inherit`, px and pt values, and anything at or above the minimum. Re-running does nothing. It runs after Paragraph Spacing, so the modules that compare paragraph classes still see the original line heights.

On the example books it changes 5 of 23 (a total of 1 to 3 declarations each); repairing each result again changes nothing.

### Survey: other styles the reading app should handle (2026-10-22)

A count of every CSS property across the 23 example books, "The Numbers Killer" and "Hunter's Moon" found these, beyond what Color Strip, Font Strip, Text Size and Line Height already cover:

- Forced `text-align: justify` or `left` on body text (25 and 25 rules, 20 books), which overrides the reader's justification setting. Centered headings are deliberate and not part of this.
- Fixed side margins and padding on the page body or its wrapper (`margin: 0 5pt` in 4 books, `margin-left: 10px; margin-right: 25px` in Hunter's Moon), which stack on top of the reader's own margin setting.
- Percentage margins between paragraphs and under headings (`1.54%` in The Numbers Killer), which scale with screen width instead of text size.
- A very large paragraph indent (`3em` in The Numbers Killer; Hunter's Moon uses 1em). A matter of taste, not a bug.
- Hyphenation properties (`hyphens`, `-webkit-hyphens`, `adobe-hyphenate`, hyphenate limits) in one book, which override the reader's hyphenation setting.
- Converter leftovers that do nothing in a reader: `-aw-*` properties (Aspose) and `-webkit-line-box-contain`.

Nothing here has been changed yet; each item waits for Jacob's decision.

### Reader Settings: leave book-wide choices to the reading app (2026-10-22)

Jacob's rule: anything a reading app has a setting for should not be hard-coded in the book. One-off styling that emphasizes text (italics, bold, a centered title, small caps, a block quote) stays. New repair module `modules/reader_settings_repair.py` ("Reader Settings", on by default, switch `reader_settings_repair`, no options) removes:

- From the body-text class(es), the plain `p` selector and inline styles on plain body paragraphs: `line-height`, `text-indent`, `margin-top` and `margin-bottom` (the gap between paragraphs), `letter-spacing`, `word-spacing`, and `text-align` when it is justify, left or start.
- From `body`, `html`, the class on the `<body>` element and `@page`: margins, padding, line height and justify / left alignment.
- From any rule: hyphenation switches (`hyphens`, `-webkit-hyphens`, `adobe-hyphenate`, the hyphenate limits) and converter leftovers (`-aw-*`, `-webkit-line-box-contain`).

The space under a chapter header is kept: where a body class had a top margin, a rule gives the paragraph after a heading or chapter title that margin back. Headings, centered or right-aligned classes, quotes, tables, images, font size, family and color, a `margin` shorthand on a body class, and elements ebook_fix styled itself (header gaps, scene markers) are left alone. It is skipped on fixed-layout books and runs last among the style repairs. A second run does nothing.

Consequences: `paragraph_indent_repair` is now off by default (it adds an indent, which the app now decides); Paragraph Spacing still runs but has little left to do. Body Paragraph Look now also treats a class that differs from the body class only in indent, letter or word spacing, or justify / left alignment as the same class while Reader Settings is on, and no longer switches blank spacer paragraphs (a blank paragraph keeps its own spacing). Without those two changes a second repair run found more to switch.

Tests: the Numbers Killer repairs in one run and a second run changes nothing. Of the 23 example books, 21 change nothing on a second run. Omnibus-Ravagedland does change (Paragraph Repair and Chapter Header Spacing find more on the second run); this happens with the code as it was before today's changes too, so it is a separate, older problem, not yet fixed. Every output file is valid XML.

### Reader Settings, second round: fonts, text size, colors, side margins, no-op sizes (2026-10-22)

Jacob confirmed in Readest on an iPad that removing the line height and the indent worked (the app has Line height, Text indent, Paragraph margin, Margins, Full-width justification and Hyphenation settings, plus an "override book" toggle), and asked to remove any other forced style the app can handle. Survey of the repaired example books and The Numbers Killer for what was still forced on the body text and the page:

Reader Settings now also removes:

- From the body-text class(es), `p`, and plain body paragraphs' inline styles: side margins and padding (`margin-left`, `margin-right`, `padding-left`, `padding-right`), `font-family`, `font-size`, `color`, `background` and `background-color`.
- From `body`, `html`, the class on the `<body>` element and `@page`: `font-family`, `font-size`, `color`, `background` and `background-color` (in addition to margins, padding, line height and justification).
- From any rule: a font size of `1em`, `100%` or `inherit` (changes nothing but pins the size in some apps; 23 of these in The Numbers Killer), and a `text-indent` on a rule that is centered or right-aligned (the Numbers Killer's chapter titles carried `text-indent: 3em`, which pushed them off center).
- Rules left with nothing in them after the cleanup (14 in The Numbers Killer), and any rule that was already empty.

Body Paragraph Look compares classes the same way: with Reader Settings on, a class that differs from the body class only in font size, font family, color, background, indent, letter or word spacing, justify / left alignment, or a zero side margin or padding counts as the same class. A class with a real side margin (a block quote) is never merged.

Result: after repair, none of the 22 repaired example books keeps any of these on its body text or page. The Numbers Killer repairs in one run and a second run does nothing; its stylesheet drops from 6.9 KB to 6.1 KB with no empty rules. Of the 23 example books, 22 are stable on a second run and every output is valid XML; Omnibus-RavagedLand is still the older Paragraph Repair / Chapter Header Spacing instability.

Left on purpose: heading and title sizes, centered classes, small caps and letter-spaced runs, italics and bold, quotes, tables, images, `display: block`, percentage margins above and below chapter titles, and the chapter wrapper ebook_fix adds.

### Fixed: Chapter Header Spacing and Paragraph Repair undoing each other (2026-10-22)

Repairing `Omnibus-RavagedLand.epub` never settled: the repair loop ran all 5 passes and printed "Stopped after 5 passes (still finding new issues each pass)", about 8,980 changes were reported, and repairing the result again reported 25 more. The output file itself was the same each time, so nothing was visibly wrong, but the loop was thrashing. Cause: Chapter Header Spacing adds a blank line (a paragraph holding a non-breaking space, class `ebookfix-header-gap`) under each header, and on a title page whose headers are not confirmed chapter starts, Paragraph Repair's protection for blank lines next to a chapter header could not see them, so it removed them as "empty paragraphs" every pass and Chapter Header Spacing put them back. This was already happening before the Reader Settings work.

Fix: `paragraphs.py` no longer counts a paragraph of class `ebookfix-header-gap` as an empty paragraph, since it is the tool's own spacing. Result: Ravaged Land repairs in 2 passes and a second run changes nothing; its output is byte for byte the same as before except `content.opf`. All 23 example books now repair without a runaway loop, repair a second time with no changes, and write valid XML.

### Added: Span Cleanup, and a Body Paragraph Look count fix (2026-10-23)

After Reader Settings, The Numbers Killer was left with 2,223 `<span class="calibre8">` wrappers (and a few hundred more with other classes) whose classes no longer had any rule, so each paragraph was wrapped in a tag that did nothing. New module Span Cleanup (`span_cleanup_repair`, on by default) unwraps a `<span>` when its only attribute is `class` and every class on it is purposeless: the class is not named anywhere in the book's CSS, or every rule for it is a no-op such as an empty body or `font-weight: normal`. It also removes empty spans of that kind. Spans with an `id`, a style, a language or any other attribute are never touched, and nothing is done if the CSS uses an attribute selector on class. The CSS is read as it stands after the earlier repairs, and the module runs after Color Strip, Font Strip and the stylesheet consolidation, since those are what leave some classes with nothing to do.

Result: The Numbers Killer goes from about 2,500 spans to 267 (the rest carry real styling or anchors), a second run changes nothing, and the visible text of every page is identical with the module on or off (also checked on MM21, Omnibus-Tarzan, Sidewinders and WarPeace). All 23 example books are stable on a second run with valid XML. The module is skipped on fixed-layout books.

Body Paragraph Look also counted blank spacer paragraphs as issues on an already repaired book ("3 issue(s)" that the repair could never fix). Analysis and repair now count the same paragraphs, and a repaired Numbers Killer reports 0.

### Added: Quote Style, Page Titles and Class Cleanup (2026-10-23)

Three more repairs, all on by default, found by running the analyzer on a repaired Numbers Killer.

Quote Style (`quote_style_repair`): the book had thousands of curly quotes but also 18 straight double quotes and 10 straight apostrophes. In a book that already uses curly quotes (straight marks at most a quarter of the double quotes, or of the single quotes, with at least 10 curly ones to follow), straight marks are made curly. A double quote is opening or closing based on the character before and after it, read across the whole paragraph so a quote next to an `<i>` tag is still placed correctly. An apostrophe inside or at the end of a word becomes `’`, leading elisions (`'em`, `'tis`, `'90s`) become `’`, and an opening single quote becomes `‘` only when the book already uses `‘` and a closing mark follows. Inch and foot marks, quotes with no clear side, and books that mostly use straight quotes are left alone. Only the quote characters change, never a word. All 28 straight marks in The Numbers Killer were converted and checked one by one.

Page Titles (`page_title_repair`): all 42 chapter files had `<title>Unknown</title>`. A missing, empty or placeholder title (Unknown, Untitled, a bare file name) is replaced with the page's first heading, including a paragraph Chapter Markup marked as a heading, or the book title when there is none. Titles that already say something are never changed. Numbers Killer pages now read "Chapter Five", "Epilogue", "Note to Readers" and so on.

Class Cleanup (`class_cleanup_repair`): a class name is removed from an element when the book's CSS no longer mentions it at all, so it cannot affect how anything looks. Names containing "ebookfix" are kept, and nothing changes if the CSS has an attribute selector on class. It runs just before Span Cleanup so spans that lose their class are unwrapped in the same pass. The effect on The Numbers Killer is small (about 30 names), because most `calibre` names still have a rule behind them. It is skipped on fixed-layout books.

Result: all 23 example books are stable on a second run with valid XML, and the visible text of The Numbers Killer is identical with Class Cleanup on or off.

### Added: Unused CSS (2026-10-23)

The analysis had only been reporting "Unused CSS classes declared" (283 in Hunter's Moon, 10 in The Numbers Killer). New module Unused CSS (`unused_css_repair`, on by default) removes a selector from its rule when it names a class that no page in the book uses, since a selector with an unused class can never match; a rule with no selectors left is deleted. Rules for plain tags (`body`, `p`, `h1`), `@font-face`, `@page` and other `@` rules are kept, and so are selectors with `:not()`, `:is()` or `[...]`, and class names containing "ebookfix". "Used" counts the text pages, the contents page, the cover page and any other HTML file still in the book (files another module removed are not counted). A book with a script in it is left alone, and the module is skipped on fixed-layout books. Only stylesheet files are edited, not the `<style>` blocks inside pages.

Removing the rule is better than replacing its values with `auto`: with the rule gone the reading app's own setting applies, while an explicit value (even `auto`, which is not valid for many properties) still pins the book's choice in some apps.

Result: the Hunter's Moon stylesheet drops from 13.9 KB to 2.4 KB, War and Peace and MM5 shrink too, and a check that every rule for a class a page actually uses is unchanged found no losses other than selectors that required an unused class. A first version counted pages another module had already removed as still in use, which made 5 example books change on a second run; fixed. All 23 example books are stable on a second run with valid XML.

Looked at and left alone: forced `height` rules (almost all `height: auto` on images, plus one table row), empty spans (they hold a meaningful space), double spaces after sentences (they sit across tag boundaries, where the page already collapses them), and whitespace-only text nodes (harmless indentation between tags).

### Added: Div Paragraphs and two chapter detection fixes (2026-10-24)

First step of `docs/detection_confidence_plan.md`. The survey found that Hunter's Moon and OmnibusExample write every paragraph as `<div class="p-indent">`, so the analysis counted 36 paragraphs in a 92,000 word book and chose a wrong or missing body-text style, which kept most paragraph repairs from acting on them.

New module Div Paragraphs (`div_paragraph_repair`, on by default) turns text-only `<div>` tags into `<p>` tags in a book that is clearly built that way (at least 100 such divs, at least twice the number of real paragraphs, a class used on 20 or more divs with a typical length of 40 characters or more). Class, id and text are kept. Style rules that named `div.p-indent` or a bare `div` get a matching `p` selector next to them, and the converted classes get `margin-top: 0; margin-bottom: 0` so the gaps do not change (Reader Settings removes that again like any paragraph gap). Skipped on fixed-layout books. It runs first among the paragraph repairs, so Stray Line Break Removal, Paragraph Repair and the style repairs after it see real paragraphs.

In `chapters.py`: footnote and endnote reference numbers (inside `<sup>` or `<sub>`, or a link to a footnote target) are no longer counted as chapter markers, and a short `<div>` heading block whose class or id says chapter, title or heading can be a chapter marker. OmnibusExample's "23 chapters" were footnote numbers; it now has its 32 real chapters. Every other example book gives the same chapter results as before.

Result: Hunter's Moon and OmnibusExample find `p-indent` as the body class at high confidence after repair, the visible text of both is identical with the module on and off, and all 23 example books are stable on a second run with valid XML.

### Fixed: a small class was called the body text in books with plain paragraphs (2026-10-24)

Phase 2 of `docs/detection_confidence_plan.md`. In War and Peace (10,298 plain `<p>` paragraphs, 136 `<p class="footnote">`), the class map called `footnote` the body text at medium confidence, because every use of that class is a `<p>`. The font and color checks accept a medium body class, so they were aimed at the footnote style. The plain `p` rule itself was already handled by Reader Settings, so no repair was skipped, and no stand-in profile for "no class" was added.

Fix in `class_map.py`: when plain paragraphs are at least half of the main-content paragraphs, a class that covers less than 10 percent of them is labeled "unknown" instead of body text. The Call of Cthulhu had the same wrong label (`ph1`). Every other example book reports the same body class as before, and all 23 stay stable on a second run.

### Fixed: heading blocks found by confidence, and auto-fix now settles (2026-10-24)

Phase 3 of `docs/detection_confidence_plan.md`. In `class_map.py`, the nearest heading block (`div`, `p` or `h1` to `h6`, up to 120 characters) around a confirmed chapter marker is now credited to its class. A class is given the chapter heading role when at least half of its uses are such blocks, so a class used for ordinary text is never promoted by a few lucky hits. Hunter's Moon and OmnibusExample `title-chapter` classes are now recognized from the block itself, not only the span inside it. Every other example book reports the same heading classes as before.

While testing this, the auto-fix command was found to keep making small changes on every run. Four causes were fixed:
- Scene Break Markers rewrote its own style after Class Standardize added a page break. It now accepts a marker whose style already contains its declarations, and Class Standardize leaves scene break markers alone.
- Class Standardize and Reader Settings undid each other on the chapter heading rule: Class Standardize writes `text-indent: 0` and Reader Settings removed it as "indent on centered text". Reader Settings now only removes a real (non-zero) indent on centered or right-aligned rules.
- Class Standardize counted a rule that was already in its standard form as a change. It now reports a CSS change only when the text really differs, and counts an element only when its class or style actually changed.

The Numbers Killer is now unchanged by a second auto-fix run. A book written with div paragraphs (Hunter's Moon) settles on the second auto-fix run, because its body class is only recognized after the first run recodes the paragraphs. All 22 repairable example books are stable on a second repair run with valid XML.

### Fixed: the ad line and ad picture switches were missing from the settings (2026-10-25)

While checking the GitHub copy against the delivered files, the two switches for step 4 of the back matter cleanup plan (`remove_ad_lines` and `remove_ad_pictures`) were found to be missing from `config.py` and from its built-in default settings. They were added in the 2026-10-21 "Repairs" commit and dropped again by the 2026-10-22 "Scene Marker Repair" commit, because the `config.py` in that ZIP was built from a working copy that did not have them yet. The code that removes ad lines and ad pictures (`extra_partial.py`, `extra_content_removal.py`) was never affected, but the switches could not be turned on from the settings.

`config.py` now has both switches again (off by default, as before). Checked on AdParts-Synthetic with both on: 2 ad lines, 1 ad picture and 1 ad page are removed, no ad text is left, and a second run changes nothing. Omnibus-Tarzan keeps all 50 of its pictures. The working copy used for these ZIPs is now re-synced from GitHub before every change, so this cannot happen again.

### Fixed: zones for books without a normal chapter sequence (2026-10-25)

Phase 4 of `docs/detection_confidence_plan.md`. Four example books had no confirmed front, main and back zones, so every page read as "unknown" and the repairs that depend on zones (front and back matter handling, Extra Content Removal, Gutenberg cleanup) had nothing to anchor on.

- **Chapters that share a file** (`frontmatter.py`, `zone_anchors.py`). Watermarks-SmallChapterNumbers has 24 confirmed chapters, all inside one 63,000 word file. A guard meant to catch a contents page that lists every chapter treated that as a contents page and discarded the zones. A contents page is short and a file of real chapters is long, so the guard now only applies when the file has fewer than 150 words per chapter marker. A book that is one single file is always treated as the story (CrossReferences-Synthetic). Zones stay file-granular: the pages before the chapter file are front matter, the chapter file is main content.
- **No chapter sequence, but Project Gutenberg markers** (`zone_anchors.py`). GutenbergText-HRule and The Call of Cthulhu have no chapter numbering, but they carry the Project Gutenberg start and end lines (the modern `*** START OF ... ***`, the old `*END*THE SMALL PRINT` line, and "End of this Project Gutenberg Etext"). The story is taken to start in the file with the start marker if at least 300 words of story follow it there, otherwise in the next file, and likewise for the end marker. Pages outside get front or back matter with the reason "comes before the Project Gutenberg start and end markers". This only runs when no chapter sequence was confirmed.

Checked on the 25 example EPUBs (analysis survey, before and after): only those four books changed, and each now reads zones confirmed (Watermarks 3 front, 1 main; HRule 3 front, 1 main; Cthulhu 1 front, 1 main, 2 back; CrossReferences 1 main). Auto-fix on the four gives the same output words as before the change and is stable on a second run, except CrossReferences-Synthetic, which already changed on a second run before this work and is a separate, older problem.

Not done on purpose: the contents-list and "first long run of body paragraphs" anchors from the plan. No example book needs them (the remaining unconfirmed books are the three tiny fixed-layout test files, where zones do not mean anything), so adding them would be a speculative fix.

### Fixed: story chapters mislabeled as front or back matter (2026-10-25)

Phase 5 of `docs/detection_confidence_plan.md`. The investigation showed that the "low confidence pages" were not really uncertain: they were real story pages. When the confirmed chapter run covers only part of a book (an omnibus whose numbering restarts, or chapters whose numbers are hard to read), every page outside that run fell into the front or back zone and got the generic "front matter" or "back matter" label at low confidence. Omnibus-Tarzan had 154 of these, MM5 Complete 18 (chapters 1 to 4 and 21 to 24 called front and back matter), Images-PageNumbers 26.

Every long generic front or back page across the 25 example EPUBs was either Project Gutenberg license text (559 to 2,917 words, always naming itself) or real story. Fix in `frontmatter.py`:
- A front or back page with no label of its own and at least 600 words becomes main content at medium confidence, with the reason "story text (N words, long page) outside the confirmed chapter run".
- A shorter page (200 words or more) that carries a heading starting with the word "Chapter" that the confirmed run did not include is treated the same way. A bare number does not count: page numbers and glossary entries produced false hits in Images-PageNumbers, which is why the first version of this rule was narrowed.
- Project Gutenberg license pages are never moved. Teaser chapters and other labeled pages are untouched, since they get their label first.

Result: low-confidence pages Omnibus-Tarzan 154 to 2, MM5 Complete 18 to 1, Images-PageNumbers 26 to 12 (the rest of those are the book's appendix and glossary, which really is back matter, and two short story-ending pages left low on purpose). The 22 other example books are unchanged. Zones in the three books are now truthful: MM5 Complete went from 18 front, 10 main, 10 back to 8, 27, 3.

Effect on repairs: scene break markers on the newly recognized story pages are now normalized (Tarzan's `* * * * *` becomes the standard marker). Auto-fix on all three books keeps every visible word that Phase 4 kept, and Tarzan and MM5 are stable on a second run. The Images-PageNumbers instability that was still open here is fixed in the next entry.

Known risk: a long afterword or author's note with no recognizable wording would now read as main content at medium confidence. None of the example books has one; it stays medium so it is never auto-acted on as story.

### Fixed: text lost after broken images, and auto-fix now settles on every example book (2026-10-25)

The second run of auto-fix kept changing three example books (Images-PageNumbers, CrossReferences-Synthetic, OmnibusExample). Three separate causes, one of them a real content loss:

- **Text deleted after a broken image tag** (`modules/images.py`). Image Repair removes an `<img>` whose file is missing, and lxml's `remove()` also deletes the text that follows the tag. Images-PageNumbers writes its chapter headings as `<img/><img/>CHAPTER 20`, so 8 of its 32 chapter headings (and 148 text fragments in all, about 5,600 words of story) were silently deleted on the first run. With the headings gone, the confirmed chapters fell from 25 to 16 on the output, which changed the class analysis and made a second run behave differently. The tag is now removed with its following text kept (the same `_remove_keep_tail` pattern the Gutenberg, Running Title and Scene Break modules use). Images-PageNumbers keeps all 32 chapter headings, loses only the 64 words the ellipsis repair rewrites, and is stable on a second run. No other example book has a broken image tag with text after it.
- **The tool's own gap paragraphs counted as the body style** (`class_map.py`). Chapter Header Spacing adds blank `ebookfix-header-gap` paragraphs under each header. In CrossReferences-Synthetic (one page, five short chapters) they outnumbered the real paragraphs, so a second run picked that class as the body text and standardized it away. Paragraphs that carry only a class the tool wrote itself (names starting `ebookfix-`) are no longer counted when profiling classes.
- **Class mapping decided before the repairs ran** (`engine.py`). Auto-fix chose its class mapping once, from the book as it was before any repair. In OmnibusExample the paragraphs are `<div class="p-indent">` until Div Paragraphs recodes them, so `p-indent` only became the recognizable body class after the first run, and the second run then stripped it. Class Standardize in auto-fix now rebuilds its mapping from each pass's own fresh analysis (`_AutoClassStandardize`).

Checks: every example EPUB (24 of 24) now gives the same file on a second auto-fix run. A content loss audit ran each repair module alone on each of 22 example books (Omnibus-Tarzan and War and Peace left out for time) and compared the words before and after; the only losses were the intended ones (ellipsis, hyphen, apostrophe, quote and whitespace rewrites, Gutenberg boilerplate, PDF-converter watermark text, a running title, an ad page). A second audit on the modules that move or rewrap elements found no change in word order. Class profiles of the original example books are unchanged.

### Improved: Unused CSS also cleans page style blocks, empty stylesheets and the tool's own rules (2026-10-25)

Measured on the auto-fix output of all 24 example books, three kinds of leftover were still there after Unused CSS. All three are now handled in `modules/unused_css_repair.py`:

- **`<style>` blocks inside pages.** The module only edited stylesheet files. Books converted page by page carry an embedded block in every page, and after the earlier cleanups most of them were empty (ChaptersMisaligned 62, MM21 42, The First Mountain Man 77). The same unused-selector cleanup now runs on those blocks ("used" is still decided across the whole book), and a block with nothing left is removed. Embedded blocks across the examples went from 199 to 14; the 14 left each hold a real rule such as `body { text-align: center; }`.
- **The tool's own spacing rules.** The rule that restores the space under a chapter header (`[data-ebookfix-chapter] + .calibre2`) has an attribute test, so every selector with one was skipped, even after the class it names was gone from every page. A `[data-ebookfix-...]` test is the tool's own and is now looked through; any other attribute test, `:not()` or `:is()` still protects its selector. Also, a rule that follows an `@charset`, `@namespace` or `@import` line (written without braces) was read as one @ rule and skipped; those statements are now set aside and kept, and the selectors after them are judged normally (this was hiding unused rules in ChaptersMisaligned, GutenbergText-ChapterSplit, MM21, The First Mountain Man, War and Peace and The Call of Cthulhu).
- **Empty stylesheet files.** A stylesheet with no rules at all (empty or only comments, such as the empty `page_styles.css` in Sidewinders) is removed with the `<link>` to it in every page and its manifest entry. It is kept if another stylesheet imports it or a page outside the reading order names it. Examples: ChaptersNotAligned-New, Sidewinders, Watermarks-SmallChapterNumbers and AdParts-Synthetic each lose one.

Checks: all 24 example books give the same output on a second auto-fix run and the same visible word counts as before this change; every output parses as strict XML, every `<link>` and every manifest entry points at a file that exists; and the module's own analysis finds nothing left to remove in any output (unused selectors went from 21 to 0 by its own count). Fixed-layout books are skipped as before, and a book with a script is still left alone.

Not changed on purpose: the inline `style` attributes the tool writes on its own markup (chapter wrappers, gap paragraphs, scene breaks) stay inline, since inline styles are the most reliable across reading apps. Styled classes the profiler cannot place (contents pages, title pages, scene breaks in the larger books) are the next survey, not part of this change.

## Omnibus splitter: the omnibus's own copyright page stays in Book One (2026-10-26)

Jacob's call (the split books are for reading in his own library): the copyright page that belongs to the omnibus itself is no longer copied into the other books. Before, every book after the first got a copy, carrying the omnibus's ISBN and the list of every title in it. `_front_copy_ok` in `omnibus_split.py` now treats a copyright page that names two or more of the omnibus's books as the omnibus's own and leaves it in Book One only. A copyright page that names one book (or none) is still copied as before.

Checked on the four real omnibus files (OmnibusExample, Ravaged Land, the First Mountain Man file, the Tarzan collection): only OmnibusExample Book Two changed (3 copied pages down to 2, the omnibus copyright page gone); every other book has the same copies as before, and splitting twice gives byte-identical files. The Ravaged Land copyright page is a general fiction notice naming no books, so it is still copied. The publisher's foreword ("Dear Readers") is still copied into every book, as before.

## Plan docs closed out (2026-10-26)

Jacob went through the open items in the finished plan docs. Decisions, so none of them has to be asked again:

- **Series tag in the title:** removed automatically when the series is clear (as now). A series typed by hand is never changed.
- **Library-level series view:** not wanted in ebook_fix; Calibre covers it.
- **"About the author" as an extra page:** stays on the removal list, switched off.
- **Replace original:** stays off by default until Jacob has used Fix on many real books.
- **Before / After:** stays a tab.
- **Red flags on the Overview:** the current list is right; red means something serious is wrong.
- **Omnibus copyright page:** Book One only (see the entry above).
- **ISBN lookup:** no on/off setting and no "add found ISBN to identifiers" button. The split result page has no "open this book" button; Browse is used.

Waiting for a real sample (nothing to build until one turns up): ads, newsletter pages and teasers beyond the few in `examples/`; the Title/Author search against live Open Library on old books; AZW3 fonts, SVG and two-header MOBI7+KF8 hybrids; FB2 tables, citations, code, strikethrough, named styles and a body-level image; an omnibus whose book starts at a chapter with no title page, and notes shared across books.

The plan docs for the finished features were removed from the repository on this date: `detection_confidence_plan.md`, `isbn_lookup_plan.md`, `backmatter_cleanup_plan.md`, `gui_redesign_plan.md`, `series_labeling_plan.md`, `mobi_conversion_plan.md`, `azw3_kf8_conversion_plan.md`, `fb2_conversion_plan.md` and `omnibus_splitter_plan.md`. Their full text stays in git history: `git show ba860ba:docs/<file name>`. The AZW3 byte-level notes (the "Reference: what's confirmed" section) and the omnibus design decisions are the parts most worth rereading there.

### Added: chapter markers that count up cleanly are trusted without a contents list (2026-10-27)

Where manual review stood (the 24 example EPUBs the Review tab can open, counting what a person would have to decide): 166 chapter boundaries, 66 front/back matter labels, 63 possessive candidates, 43 color or font findings. 101 of the 166 chapter boundaries were "sequence only": the marker numbers counted up correctly, but the book had no contents entry or cross-link to back them, so nothing was split without a person ticking each one.

`structure.py` gained `apply_sequence_completeness`. A winning chapter sequence now counts as corroborated by its own consistency when all of this is true: at least 10 chapters, every marker has a number and stands alone in its element, all in one style, the numbers strictly increase with no more than one missing per 25 chapters, and at least 90% of sections hold 100 words or more. That length test is deliberately NOT relaxed for books made of short sections, because a footnote list (1, 2, 3 ... each a line or two) must never pass. The signal sits beside the existing CSS-hint and heading-tag ones in `has_corroboration`; the content-length and structural-cleanliness checks still apply on top. Each boundary carries a note such as "Counts up from 11 to 88 across 77 chapters (1 number missing), each followed by a full chapter of text." `BoundaryEvidence` also stores `section_words` now.

Result: chapter boundaries needing review went from 166 to 53 (BrokenSentences 77 to 0, Watermarks-SmallChapterNumbers 24 to 0, ChaptersMisaligned 12 to 0). No book gained review items. Left for a person: Omnibus-Tarzan (23, Book-level markers with short sections), War and Peace (17, Book/Part headings), Images-PageNumbers (5), RunTogetherText (5, spelled-out ordinals such as FIRST MACHINATION with gaps), The First Mountain Man (3).

Checks: Fix This Book run on the three changed books through the GUI code. BrokenSentences 7 to 81 files, Watermarks 5 to 29, ChaptersMisaligned 64 to 76. Visible word counts match the old output except one added "Start" label; nothing lost. The command line `repair`, `auto-fix`, `convert` and `split-omnibus` outputs for all 31 examples are identical to before.

Found, fixed the same day: a second Fix This Book on an already fixed book still changed things; see "Fixed: Fix This Book now settles on a second run" below.

### Fixed: Fix This Book now settles on a second run (2026-10-27)

Measured first: running Fix This Book and then Fix again on the result, the second run changed the book in 13 of the 24 example EPUBs (BrokenSentences, ChaptersMisaligned, Watermarks, MM21, Tarzan, War and Peace and others): scene break markers added late, empty `<style>` blocks and links to emptied stylesheets left in split pages, class names tidied late, and in some books more chapters split.

Cause (`gui/app.py`, `fix_book`): which repairs run is decided from the book as it was before the Fix. A repair with nothing to do at that moment stayed unticked, even though other repairs (and a split) create work for it. The command line `repair` has no such problem because it runs everything the config file has on, and converges in two passes. The next Fix then ticked the repairs and did the work.

Change: when the person has not chosen their own ticks, Fix now runs every repair the config file has on (Extra Content Removal keeps its own rule, the Overview box). A repair with nothing to do still changes nothing. Ticks the person has chosen on the Overview are respected exactly as before. Fix also applies the same fixed-layout guard the Overview shows and the command line uses (`Engine._apply_fixed_layout_guard`); without it the new default would have run risky repairs on a fixed-layout book (found by the test, FixedLayout-Synthetic lost an image and its page list before the guard was added).

Result: second Fix identical on 23 of 24 books (11 before). Checks: visible word counts of the first Fix match the old output for every book, every page parses as strict XML, and FixedLayout-Synthetic is identical to before. The command line commands are untouched.

Still open when this entry was written: RunTogetherText (fixed the same day, see below).

### Fixed: a contents list the tool wrote no longer confirms its own chapters (2026-10-27)

RunTogetherText still changed on a second Fix This Book: the first Fix generated a contents list from five chapter markers nobody had confirmed, and the second Fix read that list as outside evidence and split at them.

Two routes let it vouch for itself. (1) TOC corroboration matched the generated entries. (2) Anchor corroboration counted the generated nav page's links to the chapter anchors (`#chapter-2` and so on) as in-book cross-references. Both are closed.

- TOC Generation now marks what it writes: an `ebookfix:generated` meta in the NCX head and a `data-ebookfix-generated` attribute on the nav element. Lists built by other code (EPUB 3 Upgrade rebuilding a nav from a real NCX, the omnibus splitter) are not marked, since those carry the book's own entries.
- The parser reads the marker back into `book.toc_generated`; TOC corroboration is skipped for a marked list, and anchor corroboration skips links found on a marked contents page.

Result: second Fix identical on all 24 example books. Word counts and XML validity checked as in the entries above.

### Changed: Color Strip removes all text color except very small sections (2026-10-28)

Jacob's reasoning: on an e-reader the reader's own light or dark theme should decide text color, and he was already ticking "remove" on every color item in the Review tab. A survey of the 24 example EPUBs showed why: of the 34 color items left for review, nearly all were link colors (`a`, `a:link`, `a[href]`, spans inside links), `<hr>` lines with a gray color, `color: inherit`, and a few "THE END" spans inside links. None was real colored prose.

`color.py` now measures how much text a color reaches (`ColorReach`) and decides from that. A color is removed when any of these is true: it is the body text class or `<body>`; its value is `inherit`, `initial`, `unset` or `currentColor`; it only reaches link text, empty elements or nothing the book uses (link text is never counted, the reader colors links itself); or it reaches more than a very small section. "Very small" is no more than 1% of the book's words and no more than 250 words. Inline `style="color:..."` and `<font color>` are totalled per color value across the whole book, so a "this character speaks in blue" convention counts as one section, not one span at a time.

Kept for review: a very small colored section (a few words or lines), a color set in the same rule or style as a background (a contrast pair, removing only the color could leave unreadable text), and a selector too complex to measure (descendant selectors, `::first-letter` drop caps). New setting `keep_small_sections` under `[color_repair]` (default true); false removes the very small sections too, and only the background pairs and unmeasurable selectors stay.

Changes: `color.py` (`ColorReach`, `decide_css`, `decide_inline`, `small` flag on findings), `modules/color_strip.py` (recomputes reach fresh each pass, like the other repairs), `config.py` (new setting and comments), wording in `engine.py`, `gui/analysis_view.py` and `gui/templates/review.html`. The fixed-layout guard still skips Color Strip on fixed-layout books.

Result: color items needing review across the 24 examples went from 34 to 1 (FixedLayout-Synthetic, white text paired with a background). 33 are now removed automatically. Checks: `repair` run twice on all 24 examples plus a new synthetic color book. Visible word counts of every output match the old code exactly, every page parses as strict XML, and the second run changes nothing. The synthetic book confirmed the very small cases stay (one colored word, a 23-word letter, a two-word inline span), a background pair stays, drop-cap and descendant rules stay, and with `keep_small_sections = false` the small ones go while the pair stays.

Ideas this opens (not built): the same "reader decides" rule fits `font-size` and `font-family` declared on body text (Text Size and Font Strip already cover most of it), `background-color` on body text, and `text-align: justify` forced on every paragraph.

### Changed: Reader Settings also handles justification on paragraph classes and generic fonts (2026-10-28)

After the color change, a survey of the repaired output of the 24 example EPUBs (leaving out Gutenberg header/footer rules and converter cover rules) found very little left that fights a reading app's own settings. What remained: 21 `font-family` declarations in 6 books (plain `serif`, `sans-serif`, "Times New Roman" on titles, captions and other non-body classes), 7 `text-align: justify` declarations in 4 books (chapter-opening paragraph classes such as `.first1`, `.blocktext`, and an inline "About the Author" paragraph in both MM5 books), 28 `line-height` values and 8 `letter-spacing` values. Heading font sizes and title letter-spacing are deliberate and stay. `line-height` was not touched because the survey could not tell body classes from others.

Reader Settings (`modules/reader_settings_repair.py`) now also removes:
- `font-family` made only of plain serif or sans-serif names (serif, sans-serif, Times, Times New Roman, Georgia, Arial, Helvetica, Verdana, Tahoma, Palatino, Book Antiqua, Trebuchet MS, Calibri, Cambria), in stylesheets, embedded styles and inline styles on any element. Monospace and cursive/fantasy stacks, named display fonts (a Baskerville drop cap) and `@font-face` rules are kept.
- `text-align: justify` on any class used only on plain paragraphs, divs or block quotes outside headings, in stylesheets and in inline styles on such paragraphs. Left, start and center on those classes stay, since they can be deliberate (a left-aligned poem inside a centered block). A rule that also names a heading class is left alone.

Result: justify declarations in the examples went from 7 to 0; the leftover generic fonts are now only on fixed-layout pages (skipped by the fixed-layout guard) and named display fonts. Checks: `repair` run twice on all 24 examples plus a synthetic book (justified first-paragraph class, justified block quote, centered and left classes, a justified heading, monospace, cursive, Baskerville, Georgia inline, `!important` Times). Visible word counts match the previous output exactly, every page parses as strict XML, and the second run changes nothing. The synthetic book removed exactly the intended declarations and kept the monospace, cursive, Baskerville, centered, left and heading cases.

### Changed: embedded fonts are removed unless they are code, handwriting or symbols (2026-10-28)

Same idea as the color change, and Jacob's call: the reading app's own font should win. The 9 embedded-font findings left for review in the 24 example EPUBs were all small display uses: Ravaged Land's title pages in the Alegreya face (about 115 words in a 93,000-word book, 5 rules) and the synthetic font book's drop cap, quote, shared heading and front-matter styles (4 rules). A size rule like color's would have kept every one, so he chose to remove them too, which also lets the font file go.

`fonts.py` now calls an embedded font usage confident unless: the font stack ends in `monospace`, `cursive` or `fantasy` (code, a handwritten letter); the text it reaches contains private-use characters (U+E000 to U+F8FF), meaning the font draws symbols or icons and the reading app's font would show empty boxes; or the selector is too complex to measure what it reaches (descendant selectors, pseudo-elements). Everything else is removed, including headings, titles, drop caps and nested spans anywhere in the book. `modules/font_strip.py` recomputes this fresh each pass with the same `ColorReach` measurement Color Strip uses (`color.py` gained `matched_group`, which `measure_group` now builds on). As before, a font file, its `@font-face` rule, manifest entry and any `encryption.xml` reference are deleted only once every usage of that family is removable.

Result: font review items in the examples went from 9 to 1 (the synthetic cursive drop cap, kept on purpose). Ravaged Land lost its embedded Alegreya file (1 font file to 0) and the synthetic font book went from 5 font files to 1 (the cursive one stays with its `@font-face` rule). A second synthetic variant with private-use characters in the drop cap kept its font file and rule. Checks: `repair` run twice on all 24 examples plus the synthetic books. Visible word counts match the previous output exactly, every page parses as strict XML, and the second run changes nothing (zip contents compared, not just text). The config comments for `[font_repair]` were rewritten to match; the encryption.xml cleanup is still verified only against synthetic fixtures.

### Changed: front and back matter labels no longer ask for review unless a repair could remove the page (2026-10-28)

Counted first: 66 front/back matter pages sat in the Review tab across the 24 example EPUBs (an earlier rough count of 257 was wrong; the real figure matches the 66 from the 2026-10-26 survey). Tracing every use of a page label in the code showed only two things act on one: the zone (front, back or main) that decides which pages the other repairs skip, and Extra Content Removal, which removes pages labeled advertisement, newsletter, teaser chapter, books by the author, about the author, publisher info or colophon. The zone comes from where the page sits against the confirmed chapters, not from the label guess. So for 61 of the 66 items the person was being asked to choose between "title page", "front matter" and "back matter" for a page where nothing reads the choice. The worst a wrong guess does is make repairs skip that page.

Change (`gui/app.py`, `_frontmatter_review_groups`): only a page whose label is one Extra Content Removal can remove is listed for review. That is the one case where the label can cost a person content. The Review tab, its count and the overview all read this one function, so they agree.

Result: front/back matter review items went from 66 to 5 (Tarzan 3 publisher pages, Watermarks 1 publisher page, Images-PageNumbers 1 books-by-the-author page). No repair code changed, so book output is unchanged; the repair checks were not rerun for this reason. Tradeoff: a story page that sits outside the confirmed chapters, is under 600 words and has no front or back matter wording can still be labeled back matter at low confidence, and repairs such as scene break and paragraph cleanup will skip it without anyone being asked. The Review tab dropdown still lets a person set any label by hand through the Overview/Review flow for pages that are shown.

### Changed: a Part heading above its first chapter is no longer a separate boundary to review (2026-10-28)

Counted first: 53 chapter boundaries were still in the Review tab across the 24 example EPUBs (Omnibus-Tarzan 23, WarPeace-GoodCopy 17, RunTogetherText 5, Images-PageNumbers 5, The First Mountain Man 3). The War and Peace 17 were all Book and Epilogue headings ("BOOK ONE: 1805") with a real chapter ("CHAPTER I") directly below. Each was held for review only because the content-length and structure checks never run on Part headings, so a Part with a matching contents entry could not reach "corroborated". Accepting such a Part together with its chapter was also harmful: the split cut a three-word page holding just the Book heading before the chapter.

Change (`gui/app.py`, `_split_candidate_groups`, new `_absorb_heading_only_parts`): a Part node followed directly by a chapter node in the same file, with no more than 40 words between them (the heading and a short epigraph), is no longer listed. The chapter takes over: when it is split at, the cut goes above the Part heading, so the heading stays on the chapter's page. Each boundary item now carries `split_element` (the element to cut at), and Fix uses it. Parts with real text before the next chapter, or no chapter right after them, are left alone and still reviewed.

Result: Review chapter items went from 53 to 36 across the examples (War and Peace 17 to 0). Checks: every example split with all boundaries accepted, before and after the change; the only difference is War and Peace, which no longer gets 17 three-word Book pages (369 files stay 369, word count identical at 571177). Every other example produced the same file count and word count as before.

Still open in this area: Omnibus-Tarzan's 23 "Book N" headings (no contents match, "Book 19" is not found, the omnibus splitter already owns that job), RunTogetherText's 5 machination headings, and Images-PageNumbers' Part, Prologue and Epilogue headings.

### Changed: short named runs and their Prologue count as counting-run confirmation (2026-10-29)

Counted first: after the Part heading change, 36 chapter items were left in the Review tab. RunTogetherText's 5 were a clean run of named sections (Prologue, First Machination, Third to Seventh Machination) that the counting-run rule of 2026-10-26 rejected for two reasons: it needs 10 chapters, and the Prologue's number (1) repeats the First Machination's.

Change (`structure.py`, `apply_sequence_completeness`): a bare Prologue or Epilogue is set aside when counting. A run of 5 to 9 markers now counts as well as one of 10 or more, with a stricter size bar: at least 90 percent of the sections must hold 300 words or more (100 for long runs). Everything else is unchanged: no backwards or repeated numbers, at most one missing number per 25 chapters, every marker alone in its element, one style throughout, no weak sequence margin. A Prologue or Epilogue sitting before or after the run and holding at least 100 words is confirmed along with it.

Result: Review chapter items went from 36 to 31 across the 24 example EPUBs (RunTogetherText 5 to 0, Images-PageNumbers' Prologue now corroborated). Checks: every example split with all boundaries accepted gives the same file and word counts as before the change; RunTogetherText's default split (6 to 11 files) is stable on a second pass with no review items left. No other book gained items.

Still open in this area: Omnibus-Tarzan's 23 "Book N" headings, Images-PageNumbers' Part I to III headings and a 4-word Epilogue inside a table cell, and the First Mountain Man's 3 Book headings.

### Changed: lines of a contents list and unsplittable stray headings no longer ask for review (2026-10-29)

Counted first: 30 chapter items were left in the Review tab across the 24 example EPUBs (the 2026-10-29 entry above says 31; the true figure was 30): Omnibus-Tarzan 23, Images-PageNumbers 4, The First Mountain Man 3. Reading the text showed none of them are chapters. Tarzan's 23 "Book N" headings are one 189-word contents page ("Book 15. Tarzan Triumphant (1931) Book 16. ..."), the Mountain Man's first three Book headings and Images-PageNumbers' Part I to III and Epilogue are also lines of a contents list (the Epilogue sits in a table cell), and the omnibus splitter does its own detection of the real books.

Change (`gui/app.py`, new `_drop_unactionable_nodes`, applied before the Part heading rule): a boundary is left out of the Review list when (1) it is one of three or more boundaries in a row in the same file, each followed by 40 words or fewer before the next one or the end of the file (a stack of headings), (2) the text after it is 200 words or fewer, at least 12 words long, and a quarter or more of it is page numbers, or (3) it sits where a file cannot be cut (a table or list) and has 10 words or fewer after it. In each case there is nothing a person could usefully decide.

Result: Review chapter items went from 53 at the start of the round to 1 across the examples (the Images-PageNumbers Prologue, offered as a split from the front matter, which always needs an active choice). Checks: every example split with default choices and then split again; the second pass splits nothing in all 24, words identical to before the change except the same title text the splitter already adds. Omnibus-Tarzan's old accept-everything split would have cut its contents page into 23 pieces; it now stays at 659 files.

### Added: titled story sections confirmed by the contents page (2026-10-30)

Reported by Jacob on Twice-Told Tales (Hawthorne), a MOBI run through the fixer: the book kept its table of contents but the 34 stories had no page breaks between them. Cause: each story opens with a plain heading ("THE GRAY CHAMPION.") with no "Chapter" label and no number, so every detector in `chapters.py` came up empty and the whole book was read as one long chapter, even though the book's own contents page links to every story.

Change (new `titled_sections.py`, called as a fallback at the end of `analyze_book_chapters`): a page with 5 or more links into the book is read as a contents page. Its links are trusted when at least 80 percent land on a heading-sized element whose own text is the link text (ignoring case and punctuation), the headings sit in the book in the same order as the list, at least 80 percent share one tag, and none of them is part of the list itself (no link inside, not in a table or list). The matching headings become confirmed boundaries (`label_kind` "titled", no number), so Chapter Markup adds the page breaks and the Review tab and Fix split at them like any other chapter. It only runs when no numbered chapter run was found, so a book that detects the normal way is never changed. Nothing is invented: each boundary is a heading the contents page already points at. Analyze now reports "Chapters Detected: 34 (titled sections confirmed by the contents page)".

Second fix found on the way (`structure.py`): the whole-book coverage check failed by 1 to 2 words on this book and blocked every split. The MOBI converter writes each page's hidden `<title>` straight against the first heading, so the two words joined into one in the whole-page count and stayed two in the split count. The coverage counts now read the page body only, so a hidden title can no longer change them. The same bug had been failing the coverage check on MOBI-Example (28 words short before, 0 now).

Result on Twice-Told Tales: 34 boundaries found, 33 corroborated (the 34th, "Legends of the Province-House.", is a divider page that is not in the contents list and stays for review). Fix splits 33 stories into their own pages, the table of contents follows them, no words lost, valid XML, a second run changes nothing. Checks: structure output and the full repair output of the 24 example EPUBs and the 7 converted MOBI, AZW3 and FB2 examples are identical to before, except FB2-ForeignLanguage (Jane Eyre in Russian: its 38 "Глава" chapters, each already at the top of its own file, are now recognized and get chapter markup; text identical) and Twice-Told Tales itself (one "* * *" the old code put in front of the Legends heading is gone, since a story start is not a scene break). New example: `examples/MOBI-TitledStories.mobi`.

Still open: the four Legends of the Province-House stories ("I. HOWE'S MASQUERADE" and three more) are not in the contents list, so they share one section with their divider page. Split pages also keep the original page's hidden `<title>` text (eight stories carry "NATHANIEL HAWTHORNE."), which no reading app shows.

### Fixed: The Mist and Something Wicked This Way Comes (2026-10-30)

Reported by Jacob from two EPUBs. Nine causes, one round.

The Mist (Ragnar Jonasson):
- The title page was removed and the Before/After tab said it was "Gutenberg boilerplate". It was not Gutenberg. Cover Repair had taken it for a duplicate of the cover because the page holds an image, and the explanation in the tab was a fixed sentence. Fix (`modules/cover_repair.py`): a page that declares itself a title page (epub:type or its file name) is never a duplicate cover. Fix (`gui/app.py`, `gui/templates/before_after.html`): the tab now shows the real reason each page was removed, saved as `removed_reasons.json` when Fix runs.
- The "Mini TOC" ad page and the Newsletter Sign Up page were not labeled as ads. Fix (`frontmatter.py`): a page that is mostly links but has fewer than all of its links pointing into the book is no longer a contents page unless it has 8 or more links with 70 percent or more of its text in links. A high-confidence ad label now overrides a contents or title-page label in the front or back of the book. The about-author wording is read only near the top of the page, and creator names no longer count as title-page words.
- Leading blank lines were removed on pages such as dedication1, bm2 and the newsletter page. Those blanks are the page layout. Fix (`paragraphs.py`): Paragraph Repair no longer tidies pages outside the main text (blank paragraphs, spacer conversion and mid-sentence joining are all skipped there).
- A paragraph class with a deliberate large margin (the `.CO1` class, 8em) was being switched to the plain body class. Fix (`modules/body_variant_repair.py`): classes whose top or bottom margin differs from the body class by more than 0.75em are kept.
- Chapters were missed because each heading starts with an empty page-break span. Fix (`chapters.py`): empty child elements are ignored when deciding whether a heading holds a candidate.

Something Wicked This Way Comes (Bradbury): three Parts (roman numerals) with 54 chapters that are bare numbers, and a Prologue.
- The roman Part headings outscored the number run, so the numbers were never offered as chapters. Fix (`chapters.py`, `_chapters_under_numbered_parts`): when a long bare-number run (10 or more, median section 500 words or more) sits under a short roman run (12 or fewer), the numbers are the chapters and the roman headings become Parts.
- The splitter refused the book ("same container element") because every heading sits in one wrapper. Fix (`splitter.py`, `_shared_container`): the cut uses the lowest wrapper that holds all the markers.

Result: The Mist finds 48 chapters, the Prologue and 2 Parts, keeps its title page, labels the mini TOC and newsletter as newsletter sign-up and the ad card as books by the author, and keeps its leading blank lines. Something Wicked finds 54 chapters, 3 Parts and the Prologue, all corroborated, and the default split gives 57 files with identical text. Checks: valid XML, a second run changes nothing, and every example (24 EPUBs plus the converted MOBI, AZW3 and FB2) compared before and after. Differences are all intended: pages outside the main text keep their original blank lines and spacing, a few paragraph classes with deliberate margins are kept, and chapter markup now appears on MM5_Complete, which has empty-span headings.

Still open: split bare-number chapters get contents labels "2", "3" (chapter 1 shares the Part I file), the Mist's bm1 is still labeled title page at medium confidence, and the Legends of the Province-House stories are still one section.

### Fixed: the open items from The Mist, Something Wicked and Twice-Told Tales (2026-10-30, second round)

Three open items from the entry above, plus four problems found while fixing them.

- Short chapter held back (`structure.py`, `apply_sequence_completeness`): Something Wicked's chapter 31 is one line (11 words), so it was held for review as a stray heading and stayed glued to chapter 30. A chapter inside a counting run is now trusted when its number falls exactly between two full chapters. The first and last markers of a run are never trusted this way.
- Contents labels after a split (`crossref.py`): a new entry for a heading that is only a number reads "Chapter 2" instead of "2". A chapter that stays on its Part's page (1, 25 and 45 in Something Wicked) now gets its own contents entry that links to its heading, so it can be found from the contents list. New `anchor_element` and `anchor_tag` fields on `SplitMarker` carry this.
- Scene break above a chapter title (`modules/paragraph.py`): the blank line between a Part's subtitle and chapter 1 was turned into "* * *". A blank run directly above a chapter title or its wrapper is now left as spacing.
- Stories missing from the contents list (`titled_sections.py`): a heading with the same tag, class and style as the confirmed ones, between the first and last of them, is now added. Twice-Told Tales gets the four Legends of the Province-House stories and two titles that end in a footnote mark (40 sections, was 34). The footnote mark is dropped from the label.
- Contents links broke after a split when the book keeps its files in a folder (`crossref.py`): links are written relative to their own file ("part0002.xhtml") but were compared with the full path inside the book ("OEBPS/text/part0002.xhtml"), so they were never rewritten and the later link repair pointed them all at one file. Links are now resolved relative to the file they sit in and written back the same way. Twice-Told Tales: 98 internal links, 0 broken (was 43 contents links pointing at the wrong place).
- Title page rule counted as a scene break (`scene_breaks.py`): a decorative line above "Contents" in the opening file was turned into "* * *". A rule above the first chapter marker in the file that holds the book's first chapter is now left alone (Twice-Told Tales, Tom Sawyer, Call of Cthulhu).
- Long pages in front or back zones (`paragraphs.py`): Paragraph Repair skips layout pages, but a page of 600 words or more is story text whatever its label (Frankenstein's first letters read as a "dedication"), so it is tidied again.
- Bonus story label (`frontmatter.py`, `gui/app.py`): a short back page that announces an exclusive short story is labeled "bonus story" (never offered for removal), and the story text right after it too. The Mist's bm1 was "title page", and bm2 is now "bonus story" instead of "main content".

Checks: all 32 example books repaired before and after this round. Text is identical everywhere except the three title page rules above (the "* * *" no longer added), all with a second run changing nothing. Every example split with its default choices: text identical to the unsplit repair, no broken internal links. Something Wicked, The Mist and Twice-Told Tales verified by hand.

Still open: the Legends divider page (15 words) stays on Dr. Heidegger's page since it is too short to split on its own.

### Fixed: named entities were deleted when a book was loaded (2026-11-01)

Found by the content loss audit on Omnibus-Tarzan, one of the two books left out of the earlier audit (War and Peace came out clean).

- Cause (`parser.py`): the book declares an XHTML DOCTYPE but its DTD is never loaded, so named entities such as `&nbsp;`, `&mdash;` and `&hellip;` count as undefined. The loader runs in recover mode, which silently deletes anything it cannot resolve. Every non-breaking space and named dash in such a book was gone from the loaded copy, so as soon as any repair rewrote a chapter the words around it ran together ("the menzil of" became "themenzilof"). Tarzan lost 761 words' worth of spacing this way under Paragraph Repair and Whitespace Normalizer alone, and "Beyt" and "Shiftas" appeared as the most affected words.
- Fix: `resolve_named_entities()` turns every named HTML entity into its numeric reference before a chapter or a navigation document is parsed. The five entities XML defines itself (`&amp;`, `&lt;`, `&gt;`, `&quot;`, `&apos;`) and any name that is not an HTML entity are left alone.

Checks: audit rerun on Tarzan, per repair module run alone, plus a full auto-fix. Paragraph Repair and Whitespace Normalizer lose nothing now. The only differences left are intended ones (Gutenberg-style boilerplate, hyphen leftovers such as "zig-zag", "* * *" scene breaks). A second auto-fix run gives identical words. All 21 other example books give the same word counts before and after the fix.

### Fixed: Unused CSS removed a style a page uses and could leave broken rules (2026-11-01)

Before building the unused-class survey on top of Unused CSS, the module was tested to make sure it never removes a style that is in use. Two checks, both with an independent CSS matcher (cssselect) that knows nothing about the module's own "used class" list:

- Every selector the module removed, on all 24 example books, evaluated at the moment of removal inside a full auto-fix (all passes): none matched an element in any page, including pages outside the reading order. 8 of the books had removals (up to 301 selectors in OmnibusExample); the rest had nothing to remove.
- A stress test of tricky selectors found three problems in `modules/unused_css_repair.py`, all fixed:
  1. A class name with an escaped character (`.foo\:bar`, `.\31 0pt`) was read as `.foo`. When a page used `foo:bar`, the rule was deleted anyway. Selectors with a backslash are now never judged.
  2. A selector list was split at every comma, including the commas inside `:not(.b, .c)`, `:is(.a, .b)` and `:where(...)`. When the second half named an unused class it was dropped and the rule was left as broken CSS (`.a:not(.b { ... }`). Lists are now split only at top-level commas, outside brackets and quotes.
  3. A page that could not be loaded was skipped when collecting used classes, so every class only that page uses counted as unused. Such a page is now read from its raw file.

New fixture `examples/UnusedCss-Synthetic.epub` holds one of each tricky selector. The old module deletes the used escaped-class rule and corrupts two rules on it; the new one keeps all three. Real example books are unaffected: the stylesheets from the old and the new module are byte-identical on all 21 books compared.

Note for later: in auto-fix, a class can disappear from the pages after Unused CSS because Reader Settings removes the declarations the tool strips on purpose (justify, fonts), leaving an empty rule that Class Cleanup then drops with its class (OmnibusExample's `part` and `chapter` wrapper classes). That is intended behavior, not an Unused CSS removal.

### Fixed: a group title above its first story stayed on the previous story's page (2026-11-02)

The last open item from the Twice-Told Tales round. "Legends of the Province-House." (15 words, with the list of its four stories) sits between Dr. Heidegger's Experiment and "I. Howe's Masquerade". It has no "Part" or number, so it was found as a plain chapter heading that nothing confirms, held for review, and left at the end of Dr. Heidegger's page.

- Rule (`gui/app.py`, `_is_group_divider`, used by `_absorb_heading_only_parts`): a review-level chapter heading of 12 words or fewer, directly above a confirmed chapter in the same file with no more than 40 words between them (the heading included), is treated like a Part heading. It leaves the Review list and the chapter below is cut at the heading, so the heading rides with its first story. Any other review-level heading is untouched.
- Result on Twice-Told Tales: the Legends heading and the list of four stories now open the "Howe's Masquerade" page, and Dr. Heidegger's page ends with its own story. The Review list goes from 40 to 39 items, the contents list stays at 95 entries, and the whole book keeps exactly the same words (152,480). After the split the old code still offered 2 stale candidates; the new code offers none.

Checks: the Review candidates and cut points of all 32 example books (EPUB, MOBI, AZW3 and FB2, the last three converted first) are identical before and after the change except for that one item.

### Added: embedded fonts and SVG in AZW3 conversion (Phase 8, 2026-11-02)

Three new AZW3 samples arrived. One of them, "With This Kiss" (a 10-author romance collection), was the first book to carry what Phase 8 was waiting for: it converted with the note "2 image references pointed at a missing or unsupported image" and "38 references to embedded content this converter doesn't handle yet (such as embedded SVG)". The other two ("The Height of Happiness", with HUFF/CDIC compressed text, and L. M. Montgomery's 4,457-record Complete Works) already converted cleanly and come out identical.

- Fonts (`mobi/reader.py`, `decode_font_record`, `_read_fonts`): the book's two `FONT` records are decoded (the first 1,040 bytes are XORed with a short key, then zlib-compressed) and written to `OEBPS/fonts/` as real `.ttf`/`.otf` files with manifest entries. Both decoded fonts match the sizes their record headers promise (142,392 and 155,392 bytes) and open as valid fonts ("IM FELL Double Pica PRO" and "IM FELL DW Pica PRO", 483 glyphs each). `kindle:embed` references in the `@font-face` rules now point at them.
- SVG (`mobi/kf8.py`, `rewrite_svg_flow_refs`; `kf8_convert.py`): `kindle:flow:...?mime=image/svg+xml` references are rewritten and each SVG flow is written to `OEBPS/images/flowNNNNN.svg`. The sample has 9: a decorative title-page background in the stylesheet and 8 social-media icons used as `<img>` in the author pages. Pictures an SVG itself points at are carried along. The leftover-reference note now only mentions audio, video or other flows, and the sample reports none.
- `epub_builder.py`: new `fonts` list on the EPUB spec (written to `fonts/`), SVG files are compressed in the zip.

Checks: every `url()` in the converted stylesheet resolves to a real file, every SVG parses, no `kindle:` reference is left in any page or stylesheet. All other example conversions (AZW3, MOBI, FB2) are byte-identical to before.

### Improved: descendant and child selectors can now be measured (2026-11-02)

With its fonts present, the converted book put 7 font usages in Review ("selector too complex to measure what text it reaches"): chains such as `.element-container-group .heading .title`. `ColorReach.matched_group` (`color.py`, shared by Color Strip and Font Strip) now understands descendant (`.a .b`) and child (`.a > .b`) chains of tag, class and id selectors. Sibling combinators, `:not()`, `::first-letter` and similar are still left for review.

Checks: all 575 measurable selectors in the example books' stylesheets (181 of them chains) were compared with an independent CSS matcher (cssselect); every chain selects exactly the same elements. Font Review items across the examples go from 8 to 1 (the intentional FontEmbed-Synthetic one), color from 6 to 5; the converted sample goes from 7 font and 1 color item to none. Auto-fix on all example books gives the same words and stylesheets as before, and a second run changes nothing.

### Fixed: sentences split before a firearm caliber such as ".44" (2026-11-02)

In Pursuit of the Mountain Man the source had two sentences cut in two right before a caliber ("...the butt of a" / ".44 against Gunter's head"). Paragraph Repair only joined a split when the next paragraph began with a lowercase letter, so these stayed broken. A paragraph that opens with a decimal point and two or three digits (".44", ".38", ".44-.40") now counts as a continuation, in both the join check and the dangling-ending check (`starts_mid_sentence` in paragraphs.py). The same split was also sitting in the BrokenSentences example (".38 in a shoulder holster").

Checks: both splits in the Mountain Man book now join into one paragraph, no other split sentences remain in it, and no other text changed.

### Added: HTML to EPUB conversion (2026-11-02)

Two HTML books ("Monster" by Naomi Kritzer, a short story, and "Glenraven" by Marion Zimmer Bradley and Holly Lisle, a 76-chapter novel) were the first HTML files to arrive. HTML is now a fourth input format next to MOBI/AZW3, FB2 and PDB. It uses the same shared EPUB builder, so the whole analysis and repair pipeline works on the result.

- New package `ebook_fix/html/`: `reader.py` decodes the file and cleans it, `convert.py` splits it into pages and assembles the EPUB. `convert_html_to_epub` is wired into the `convert` command and into the GUI's file picker and open step (`.html` and `.htm`), the same way FB2 is.
- Decoding: real UTF-8 is used when the bytes are UTF-8, otherwise the declared character set, and a declared "us-ascii" or "iso-8859-1" is read as Windows-1252, because such files nearly always hold curly quotes and dashes that ISO-8859-1 has no place for (both samples declare a wrong character set).
- Cleanup: styles, scripts and layout wrappers (`div`, `span`, `font`, `center`) are dropped and their text kept; bold/italic spans and `text-align: center` become `strong`, `em` and a `center` class; a `div` of plain lines separated by `<br>` becomes paragraphs (two breaks in a row start a new one); runs of whitespace collapse as a browser would show them; stray `<br>` between blocks are removed. Scene-break rules (`<hr>`) are kept, and Scene Break Normalizer turns them into `* * *`.
- Chapters: the shallowest heading level (h1, then h2, ...) with at least three headings that each start a real run of text is used. A heading with no text before the next heading (a title page's author line) stays with the page before it. Each chapter becomes a page with a contents entry. A book with no such headings stays one page with no contents list, which is the state Table of Contents Generation looks for.
- Metadata: `<meta>` tags first, then a file name shaped like "Author - [Series 01] - Title (v1.5) (html)", then the page's `<title>`. Series name and number come from the bracket part of the file name. Local pictures next to the file are carried in; online-only or missing ones are left out with a note. Links between chapters are rewritten to the new pages.

Checks: Monster converts to one page (word count identical to the source, 17 rules become 17 scene breaks). Glenraven converts to a title page plus 76 chapters (all 76 have contents entries, word count identical). The converted EPUBs pass the file-integrity check, a full repair on each runs cleanly, and a second repair changes nothing. The FB2 and MOBI example conversions are unchanged.

Known limits: tables, lists and block quotes are carried over as they are but not restyled. Nothing in an HTML file says what language it is in unless it declares one, so the language stays "und" until set with the default-language button.

Open item: in Glenraven, Paragraph Repair merges 8 deliberately broken lines in two stream-of-consciousness passages (pages `part0061` and `part0068`) because the lines have no ending punctuation. This is the existing module's behavior, not part of the HTML converter.

### Fixed: Paragraph Repair glued together deliberate fragment lines (2026-11-02)

The open item from the HTML round. Glenraven has two stream-of-consciousness passages written as one short line per paragraph ("free I am free I am free" / "lighter than air, floating" / "no one can make me go back there"). Paragraph Repair saw lines with no ending mark followed by lines that start lowercase and merged 8 of them into run-on paragraphs.

- Rule (`paragraphs.py`, `starts_fragment_run`, used by both the analysis and `modules/paragraph.py`): a run of linked mid-sentence pairs is left alone when its first paragraph itself starts lowercase AND its last paragraph ends with no sentence-ending mark and not on a word such as "and" or "was". A real cut sentence starts with a capital at the head of the run and is finished (or cut again on a function word) at the end, so it merges exactly as before. A run that starts lowercase but ends with a full stop or closing quote still merges: that is a line cut after an abbreviation ("...the U.S." / "helicopter strayed over...").
- Result on Glenraven: 0 merges (was 8); a second repair changes nothing.

Checks: the first version of the rule (lowercase head only) wrongly skipped a real split in Sidewinders and AdParts, 13 in BrokenSentences, and 2 poem lines in AZW3-FontsSvg, which is why the end-of-run test was added. With the final rule, every one of the 35 example books (EPUB, MOBI, AZW3, FB2 and HTML, the last four converted first) merges exactly the same paragraphs as before; the only change anywhere is Glenraven. New fixture `examples/StreamFragments-Synthetic.html` holds a stream-of-consciousness passage next to a real split: the old code makes 4 merges on it, the new code makes 1 (the real one).

Known limit: a poem whose last line ends with a full stop and whose lines start lowercase (the AZW3-FontsSvg poem) is still joined into prose, as before.

### Added: language detection for books with no language (2026-11-02)

HTML books, and many converted MOBI and FB2 books, carry no language, so they were written out as "und" and the only fix was the Metadata tab's default-language button. The program now works out the language from the text.

- New module `ebook_fix/language_detect.py`, hand-rolled (no outside library). Step one is the script: Greek, Hebrew, Devanagari, Thai, Hangul, Armenian, Georgian, Bengali and Tamil each name their language; Japanese is told from Chinese by kana; Cyrillic is split into Russian, Ukrainian, Belarusian, Serbian and Bulgarian by letters only one uses (ї, ў, ј, ы and so on); Arabic script into Arabic, Persian and Urdu the same way. Step two, for Latin script, is the share of the text made of each language's most common small words, for English, Spanish, French, German, Italian, Portuguese, Dutch, Swedish, Danish, Norwegian, Polish, Czech, Finnish, Turkish, Hungarian and Romanian. Words used by more than two of those languages are left out of every list.
- An answer is only given when it is clear: at least 250 words, a share of 10% or more, and a lead of at least 1.35 times the runner-up. Danish and Norwegian share most small words, so between those two only the words each owns alone count, and the winner needs twice the other's hits. Otherwise the result is "can't tell", which is a normal outcome and leaves the book as it was.
- Converters (`epub_builder.py`, `fill_language_if_unknown`, called by `write_epub`): when the source carries no language (blank, "und", "unknown" and similar), the detected language is written to the OPF and to every page. Because it sits in the shared builder, MOBI, AZW3, FB2 and HTML conversion all get it. A book that declares a language is never changed.
- Metadata tab (`gui/app.py`, `gui/templates/details.html`): when the text clearly looks like a language other than the one set (including "und"), a "Use detected language (English)" button appears above the default-language button, with a note. It only fills the dropdown; nothing is saved until the page is saved, as with every other field. The default-language button and its `default_language` setting are unchanged.

Checks: on the 36 example books (the 35 files in `examples/` plus HTML-Synthetic, converted first where needed) the detected language equals the declared one on all 29 books that declare one and are large enough to judge (28 English, 1 Russian; en-GB counts as English), the 2 books with no language (MOBI-TitledStories and GutenbergText-ChapterSplit) are read as English, and the 5 small synthetic test books correctly give no answer. The two HTML books (Monster, Glenraven) now come out as English, MOBI-TitledStories as English, and the Russian FB2 stays Russian. Ten Latin-script languages were also tried on passages written for the test (Spanish, French, German, Italian, Portuguese, Dutch, Swedish, Danish and Polish correct; the Norwegian passage gave no answer rather than a wrong one). The Metadata tab shows the hint for a book set to "und" and for an English book wrongly set to French, and shows nothing for a correctly set English book.

Known limits: only Russian was tried on a real book in a language other than English; the other languages were tried on short passages. A Norwegian book may get no answer. A book with two languages in roughly equal amounts gets none.

### Changed: planning docs consolidated (2026-11-03)

The four remaining plan docs (`gui_plan.md`, `xhtml_recoder_plan.md`, `CSS_ANALYZER.md`, `CSS_WORKFLOW.md`) were retired. Everything still open from them, plus the old candidate lists at the top of this file, is now in `docs/future_plans.md`, organized by area. Comments, messages and help text that pointed at the retired docs no longer do. Behavior is unchanged: 13 test books converted and repaired with the old and the new code came out the same, apart from the file's own modified time.

### Fixed and added: Bite Back box set round (2026-11-03)

Jacob's test book was Mark Henwick's "Bite Back Box Set 1" (three novels, 190 pages).

- Scene break after a chapter subtitle (`modules/paragraph.py`): each chapter opens "Chapter 28" then a day line ("THURSDAY") then a blank line. The blank line under the day line was read as a scene change and turned into "* * *" in every chapter that has one. The rule that already protected the blank line under a chapter header now also covers a short title-like line (up to 60 characters and 8 words, not a sentence, or all capitals) sitting under a header, up to three such lines, with only blank lines between. The blank line under the day line is also kept now (`is_header_gap`), in line with the rule that space after a chapter header is never removed.
- The book's own scene break is reused (`modules/scene_marker_repair.py`, `house_marker_text`). The book marks scene changes with "∞ ∞ ∞ ∞ ∞" (49 times). The old code removed the blank lines around those markers, so they ran into the text, and every other scene break it made was "* * *". The most common marker line in the main story (a short row of ornaments or decorative symbols, used at least twice, never a drawn line of dashes, underscores or box characters, and not longer than 9 glyphs) is now the book's marker. Scene Break Markers, Scene Break Normalizer (`<hr>`), Paragraph Repair (blank spacers) and Scene Opener Markers all use it, and each marker gets the usual centering and 1em above and below. A book with no marker of its own, or only one, still gets "* * *". `linebreaks.is_scene_break_marker` also recognizes a row of three or more decorative symbols now, so Scene Opener Markers does not add a second marker next to an existing one.
- Lookup messages (`isbn_lookup.py`): Open Library does not list this box set under its ISBN (9781912499113, a valid number) and a title search for a box set finds nothing, which is expected for bundles. When the title looks like a box set, omnibus, collection or "Books 1-3", the "not found" message now says so and suggests the title of the first book. Not tested against the live site (the workspace has no access to it).
- GUI (`templates/base.html`): the Fix This Book progress text no longer goes inside the button. It shows in its own row under the title and above the tabs (hidden until a repair starts), and the button keeps a fixed minimum width and says "Fixing..." while it runs.

Checks: on the box set all 107 scene breaks (49 original and 58 made from blank lines) now read "∞ ∞ ∞ ∞ ∞", none follows a day line, and a second repair changes nothing. Across the 25 example EPUBs repaired with the old and the new code, the only differences are the modified time and Omnibus-Tarzan, whose own "* * * * *" marker is now kept instead of being cut to "* * *".

### Changed: faster Fix runs, and a page break loop stopped (2026-11-04)

First stretch of the efficiency work. Timing every example showed most books take 2 to 8 seconds, but the Tarzan omnibus (7.5 MB) took 26 seconds to analyze and 103 seconds to auto-fix, and War and Peace 30 seconds.

- Page break loop (`page_breaks.py`, `chapter_break_target`): Fix runs repeat the whole analysis until a pass changes nothing, and Tarzan always ran all 5 passes. From pass 3 on, Class Standardize added a page break after the last block before a heading and Extra Page Break Removal took it off again, 20 times per pass. Two causes. A heading with nothing visible after it to the end of the file (an empty heading at the end) got a break that the removal rule calls empty. And when the chapter class sat on a span inside a heading, the check looked at the heading's own earlier words instead of what comes before the heading. Both now follow the removal rule, so Tarzan settles in 3 passes (the minimum: one to fix, one to catch what the fix uncovered, one to confirm nothing is left).
- Side effect, intended: the old output kept 20 breaks in Tarzan that were left over from the last pass of the loop, each one in front of an empty page at the end of a file. Those are now gone. Every other example is byte-identical.
- Apostrophe check (`apostrophes.py`): the "don t" pattern stopped at every pair of neighbouring words in the book and looked the pair up afterwards (1.5 million lookups on Tarzan). The pattern is now limited to words that can be in the list, with the same exact-pair check as before. Compared against the old pattern on 424,544 pieces of text (every text in the examples plus random text): no difference.
- Typography (`typography.py`): control characters were counted one character at a time; now one pattern does it (checked against all Unicode characters).
- Gutenberg search (`gutenberg.py`): a file without the words "Project Gutenberg" or "small print" is skipped without walking its elements.
- Report file (`serialize.py`): the analysis cache is written compactly with Python's fast writer instead of indented.

Checks: auto-fix of all 25 example EPUBs, old code against new, identical apart from the modified time (and the 20 Tarzan breaks above). `analyze --details` text identical on all 25. Second auto-fix run identical on all 25. Timing, analyze / auto-fix: Tarzan 26s / 103s to 23s / 61s, War and Peace 8.6s / 30.5s to 7.8s / 29.0s, Images-PageNumbers 4.4s / 11.9s to 3.8s / 11.0s.

Still open for the efficiency work: each analysis walks the text of every file many times (whitespace, typography, front/back matter, paragraphs, scene openers each do their own walk), Mid-Word Hyphen Repair, and the class profile that is rebuilt more than once per pass.

### Added: Fix a Folder, bulk mode in the GUI (2026-11-04)

Jacob wanted bulk work and said the GUI is the main way he uses the program, so the design is built around it. The start page has a second card, "Fix a Folder of Books": Browse for a folder, tick whether to include subfolders, whether to replace the original files, and whether to include HTML files, then start. The books are fixed one after another on a background thread and a results page fills in as it goes.

- Same fix as the button (`gui/app.py`): the body of the Fix This Book route moved into `_run_fix`, and opening a book (conversion included) into `_start_session`. The button, the start page and Fix a Folder all call them, so there is one place that decides what a fix does. Fix a Folder is what the button does with nothing changed on the Metadata, Review or Overview tabs: the repairs the config file has on, and the chapter splits the project calls safe.
- Finding the books (`gui/bulk.py`, `find_books`): EPUB, MOBI, AZW, AZW3, PRC, PDB and FB2, plus HTML only when asked (a folder of web pages is usually not books). Skipped with a reason shown: a book that already has a `_fixed` copy beside it, and a MOBI or FB2 when an EPUB of the same name is there. The program's own files (`_fixed`, `_original`, `(converted)`) and folders starting with a dot are left out, so running the same folder twice does not fix the fixes.
- Each book (`bulk_fix_one`): opened, fixed, and the result recorded. A book with nothing to fix gets no copy and is left alone, also in replace mode. A converted book always keeps its fixed EPUB, since that is the only EPUB there is. With "Replace the original files" ticked the original is swapped as the Replace original button does it, with the untouched file kept as `_original`; if the swap fails, the fixed copy stays beside the original and the row says so. Calibre sync runs as for the button.
- Results page (`gui/templates/bulk.html`): progress bar, counts, the book being worked on and the program's own progress line, one row per book with what happened, how long it took, and an Open button that opens that book in the normal tabs. "Stop after this book" finishes the current book and stops. A filter shows only books that need a look or failed. A book is marked "to look at" when it has structure or styling items waiting on the Review tab, or when it looks like an omnibus (open it and use the split button). The optional possessive-word candidates do not count.
- A book that fails (a damaged file, a locked file) is listed with the reason in plain words and the run goes on. Only one run can work at a time; starting another goes back to the one in progress.

Checks: a folder of 17 files (EPUB, MOBI, FB2, AZW3, an HTML file, a subfolder, a hidden folder, a damaged EPUB, and leftovers `_fixed` and `_original` files) gave 11 fixed, 1 failed (the damaged one), 1 skipped, and nothing for the hidden folder, the leftovers or the HTML file. Six of those books (EPUB, MOBI and FB2) were also fixed through the Fix This Book route on a second copy: the outputs are byte-identical. A second run of the same folder skips everything it did. Replace mode kept `_original` for the dirty book and left two already-clean books untouched with no extra files. Stop after the first book finished the book in progress and marked the rest as not run.

Known limits: the books are done one after another (a parallel run would multiply the memory used and the progress line is shared), and each book is analyzed twice, once for the Overview that decides the default repairs and once inside the fix, as the button does. The results list lives in memory, so it is gone when the program is closed. Each book leaves a small temporary working folder behind, like opening it by hand does.

### Changed: Fix reuses the Overview's analysis (2026-11-04)

First phase of "only one analysis pass". Counting showed a single book fixed in the GUI was read once and analyzed 4 to 5 times: once for the Overview, once at the start of Fix, and once for every extra repair pass (a book that settles in 3 passes pays for the Overview, the Fix's first analysis, and two re-checks).

- `gui/app.py`: when the Overview works out a book it now keeps the parsed book and its analysis in memory (the latest book only, since a big book is large). Fix and Fix a Folder start from those when nothing has changed the book since: no staged metadata, cover or Review choices, and no chapter split to make. The file is not read a second time and the first analysis is not repeated. If anything was staged, a split is due, or the file changed on disk, Fix reads the book fresh and analyzes it as before, so every other case behaves exactly as it did. The kept book is used once and then dropped, since Fix changes it.
- Result per book: one analysis fewer (3 to 2 on MM5, Images-PageNumbers; 4 to 3 on War and Peace) and one parse fewer.

Checks: all 25 example EPUBs run through the real GUI routes (open, Overview, Fix), old code against new: the fixed files are identical (modified time ignored). Total time for the 25 books 360s to 326s.

Next phases, not started: (2) the repair passes. Pass 2 and the final confirming pass each repeat the whole analysis; most checks that only look at one page could keep their answer for pages no repair touched (`chapter.modified` already says which), so the confirming pass would cost almost nothing. (3) The Overview's own per-repair checks, which repeat scans the analysis has already done.

### Changed: repairs settle in one pass, the second pass only confirms (2026-11-04)

Second phase of "only one analysis pass". A Fix repeats the whole analysis and every repair until a pass changes nothing. Surveying the example books showed why almost every one needed three passes (one to fix, one for what the first left behind, one to confirm nothing was left): a handful of repairs read findings made before the earlier repairs of the same pass ran, so the work those repairs created waited for the next pass. Pass 2 changed only the same few things each time (Reader Settings 5 changes, Class Cleanup, Chapter Header Spacing 1, Unused CSS 1, and on some books Paragraph Repair, Ellipsis and Whitespace).

- `engine.py`, `_run_repair_passes`, two rules. (1) Before Ellipsis Normalizer, Apostrophe Repair and Whitespace Normalizer run, and when something has already changed the book this pass, their own findings are worked out again from the current text (one check, not the whole analysis). (2) When a pass has changed anything, a settling step then runs Paragraph Repair, Chapter Markup, Chapter Header Spacing, Reader Settings, Class Cleanup, Unused CSS, Apostrophe Repair, Ellipsis Normalizer and Whitespace Normalizer once more, in their normal order, each with its findings refreshed first where it reads them (paragraph findings for Paragraph Repair, chapter findings for Chapter Markup and Chapter Header Spacing). The next pass still runs as the check that nothing is left, so a book the settling step does not fully settle takes one more pass exactly as before; nothing relies on the settling step being right.
- Result: all 25 example books now take 2 passes (before: 22 of 25 took 3 or 4). The second pass is pure confirmation: no repair changes anything in it.
- A per-page answer cache for the analysis was tried first and removed. Pass 1 edits nearly every page, so almost no answer could be reused.
- Side effect, an improvement: two books (Images-PageNumbers, ChaptersNotAligned-New) lost a space in front of an italic word in the old multi-pass sequence ("of the<span>", "the<i>Guardian</i>"); the original books have the space and the new output keeps it.

Checks: auto-fix of all 25 example EPUBs, old code against new, identical apart from modified time and the two spaces above. A second auto-fix run of every output changes nothing. Time, old to new (alternating runs): MM5 5.0s to 4.2s, Sidewinders 6.7s to 5.8s, Images-PageNumbers 16.4s to 15.1s, War and Peace 43s to 31s, Tarzan 90s to 79s.

Still open for "only one analysis": the confirming second pass is a full analysis plus every repair. It could be skipped when the settling step changed nothing the analysis reads, or made cheap by checking only the pages the settling step touched. That needs a list of which findings each repair can invalidate, so it is the next phase.

### Changed: cheaper front matter and Gutenberg checks (2026-11-05)

Third phase of "only one analysis pass". Timing a whole analysis of Tarzan showed two checks spending most of their time running long regular expressions over the full text of every page: front and back matter detection (`frontmatter.py`) and Project Gutenberg marker detection (`gutenberg.py`). Since a Fix analyzes the book at least twice, every second saved here is saved at least twice.

- `frontmatter.py`, `_label_from_text`: the page text is lowercased once, and each phrase check (copyright, acknowledgments, afterword, colophon, fiction disclaimer, publisher wording, dedication) first looks for a plain keyword. The full pattern only runs on pages that contain the keyword. The keywords are necessary parts of each pattern, so a page that would match still matches; the same label is chosen.
- `gutenberg.py`: whether a page mentions "project gutenberg" or "small print" at all is now worked out once per page, instead of once for each of the four fallback searches. The searches only visit pages that mention either phrase.
- Result: a single analysis of Tarzan 32.8s to 29.2s (alternating runs).

Checks: auto-fix of all 25 example EPUBs, identical to the previous version's output, and a second run of two outputs changes nothing.

Still open for "only one analysis": the confirming second pass itself. It needs a list of which findings each repair can invalidate before it can be skipped or limited to the touched pages.

### Changed: Text Size also fixes a book whose text is sized too large everywhere (2026-11-05)

Jacob's "The Loner: Inferno" showed a large font in the reading app and the repair did nothing. Cause: the stylesheet has `.calibre1 { font-size: 1.8em; }` and every piece of text sits in a span with that class, but the page body has no size at all. The earlier Text Size rule only acted when a body size and an inner size cancelled each other (the Crossfire book: 0.41667em times 1.8em). Here nothing cancels, so every reading app shows the text at 1.8 times its own size, and the module saw "no body factor" and gave up.

- `modules/text_size_repair.py`, `find_text_size_problem`: a second shape is now recognized. When the body factor is plain (0.9em to 1.1em), the inner factor is outside 0.77em to 1.3em, the combined size is between 0.5em and 2em, at least 70% of the book's text is in that one size, and no size class sits inside another, every size class is divided by the inner factor, so the main text becomes 1em and bigger or smaller text keeps its proportion.
- For this shape the original rule is edited where it is written (a size that comes out at 1em is removed from the rule, anything else is rewritten). The earlier method of adding a rule at the end of the stylesheet does not work here, because Reader Settings removes a leftover `font-size: 1em` rule on the next pass, and the repair then added its comment again on every pass. The cancelling case (Crossfire) still uses the closing-rule method as before.
- The finding reads "Text size depends on the page body size" with its own wording for this case: nearly all of the text is sized 1.8em with nothing on the page body to bring it back down.

Result: Inferno's stylesheet loses the 1.8em, the wrapper spans that no longer do anything are cleaned up by Span Cleanup, and a second repair changes nothing. Checks: the visible text of all 36 pages is identical before and after (compared with strict XML parsing), and the problem finder run over all 25 example EPUBs flags none of them, so no other book changes.

### Changed: unchanged pages keep their whitespace, ellipsis and apostrophe findings (2026-11-05)

Fourth phase of "only one analysis pass", aimed at the confirming pass. Timing a Fix of Tarzan showed what the confirming pass repeats: a full analysis plus every repair. Of that analysis, the three biggest per-page checks (whitespace 2.3s, apostrophes 1.0s, ellipsis 0.2s of 8.3s) depend on nothing but one page's own markup, and the settling step has just worked them out again from the current text.

- New `finding_cache.py`, `PageFindingCache`: keeps a page's findings together with a fingerprint of its markup. A later request for the same page gets them back only if the markup serializes to the same bytes, the page's document is the same object, and every element a finding points at is still part of that document. Otherwise the page is read again exactly as before. The cache lives for one repair run.
- `whitespace.py`, `ellipsis.py`, `apostrophes.py`: `analyze_book_*` take an optional `cache`. `analyzer.py`: `analyze` passes it on. `engine.py`, `_run_repair_passes`: makes one cache per run and uses it for the confirming analysis and for every refresh before a repair.
- Checking whether an element is still attached walks up to the top of its own branch. Asking lxml for the document root does not work for this: a removed element still names the document it came from. A direct test caught this before delivery.
- A page changed by any repair since it was last read is always read again, so pass 1 gets almost nothing from the cache (the repairs touch nearly every page). The gain is in the confirming analysis: every page the settling step left alone is reused for all three checks.
- Result, alternating runs, old to new: Tarzan 36.3s to 33.4s, War and Peace 14.1s to 13.7s, Images-PageNumbers 6.5s to 6.5s. Small books gain nothing measurable. About a third of all page lookups are reused (Tarzan 1,977 of 5,931).

Checks: auto-fix of all 25 example EPUBs, old code against new, identical apart from the modified time in the OPF. Direct tests of the cache: unchanged page reused, edited page read again with the right result, identical-looking rebuilt page read again, element swapped for an identical copy detected, the three checks kept apart, a page with no document, and no cache at all.

Still open for "only one analysis": the confirming pass is cheaper but still runs. Its remaining cost on Tarzan is spread over many checks (paragraphs 1.1s, typography 0.5s, chapters 0.5s, color 0.5s, front matter 0.4s, fonts 0.3s) and the live scans in the repairs (Mid-Word Hyphen Repair 1.1s, Scene Opener Markers 0.8s, Scene Break Markers 0.5s). Skipping the pass outright needs a list of which findings each repair can invalidate. Reading the repairs for this does not give a trustworthy list, because several hand the whole analysis to helper functions, and a record of what they read on the example books does not cover rarely used branches. The other lever is faster whitespace analysis itself: it is the largest single cost and runs three times per Fix.

### Changed: one store for the page findings, and an inventory of all 42 repair steps (2026-11-06)

Stretch 1 of `docs/single_analysis_plan.md`. The whitespace, ellipsis, apostrophe and possessive findings used to be worked out in three different places (the analysis, the refresh tables in the engine, the confirming pass). They now come from one place.

- New `analysis_store.py`, `AnalysisStore`: asking for a finding gives the answer for the book as it is right now. A page that has not changed since the finding was made for it keeps that answer, and any other page is read again. It is built on `PageFindingCache` and keeps the same rules for when a kept answer is trusted.
- `analyzer.py`: `analyze` takes an optional `store` and makes the four findings through it. The analysis report carries its store (`report.store`). The store is not part of the report's saved form, so saved reports and the GUI's report display are unchanged.
- `engine.py`: `_run_repair_passes` uses the store the analysis report carries, so a Fix that starts from the Overview's analysis keeps what that analysis found. The refresh tables for ellipsis, apostrophes and whitespace now just ask the store.
- `finding_cache.py`: possessive candidates are checked for attachment as well as issues. `apostrophes.py`: `analyze_book_possessives` takes the cache.
- Inventory: what every repair step reads and changes was recorded on the 26 example books and written into the checklist in the plan. No step moved between stretches. Seven steps changed nothing on any example, so they need synthetic tests later.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; 17 direct tests of the store (an edited page read again, an element swapped for an identical copy detected, the report's saved form unchanged, a second analysis with the same store reads no page again). There is no speed gain yet, as planned: the savings arrive in Phases 2 and 3.

### Changed: chapter and front matter findings come from the store (2026-11-06)

Stretch 2a of `docs/single_analysis_plan.md`. The chapter and front matter findings depend on more than one page, so they could not be kept per page like the whitespace and ellipsis findings. The store now keeps them as whole-book findings.

- `analysis_store.py`: `AnalysisStore.findings` also answers `chapters` (the chapter starts plus the contents-page confirmed titles, exactly as the analysis made them) and `frontmatter`. Each is kept with a fingerprint of the whole book (every page, the package and contents documents, the metadata, spine and contents list, and every file this tool added, changed or removed) and with the numbers of the findings it is made from. A kept answer is reused only while all of that is unchanged, the person's front matter choices (Review tab) are unchanged, and every element it points at is still on a page. Otherwise it is made again.
- The fingerprint is coarse on purpose: a change anywhere makes the finding again, so a kept answer can never be out of date. Finer inputs per finding come later in the plan.
- `analyzer.py`: `analyze` reads both from the store. `engine.py`: the chapter refresh before Chapter Markup and Chapter Header Spacing asks the store, and `_refresh_chapters` is gone.
- Front matter choices count only as an input to front matter, not to the chapters it is made from. A direct test caught this before delivery: a changed choice made the chapters again.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; direct tests on three books (an unchanged book reuses both findings, an edited page, a package change, an added file, a changed front matter choice and a detached element each make the right findings again, and a kept answer equals a fresh one). No speed change is expected from this half.

### Changed: paragraph, line break, scene break, color and font findings come from the store (2026-11-06)

Stretch 2b of `docs/single_analysis_plan.md`. Together with 2a, every finding the repairs read from the analysis now comes from one place, `AnalysisStore.findings`.

- `analysis_store.py`: `paragraphs`, `linebreaks`, `scene_breaks`, `color` and `fonts` are stored as whole-book findings made from the chapter and front matter findings. Whenever one is made, the chapters and front matter it needs are asked from the store too, so they are made from the book as it is now. The person's front matter choices (Review tab) are kept on the store (`store.overrides`, set by each analysis) and count as an input to front matter and everything made from it. The book's fingerprint is worked out once per request, not once per finding it is made from.
- `analyzer.py`: `analyze` reads all of them from the store. `engine.py`: `_REFRESH_BEFORE` and `_SETTLE_REFRESH` now only name which finding to ask the store for before a repair runs. The paragraph and chapter refresh functions and `_fresh_findings` are removed.
- Result on the repairs: none. The outputs of all 26 example books are the same as before, so asking for the chapters fresh did not change what Paragraph Repair does.
- Speed: no gain yet, as planned (Tarzan 34s to 35s, within the noise of repeated runs). Whole-book findings are reused only when nothing in the book changed since they were made, which a Fix rarely allows. The savings come when the self-scanning repairs move onto shared indexes (Stretches 4 to 10) and the confirming pass is replaced (Stretch 11).

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; direct tests on three books (reuse when nothing changed, a made-again finding when a page, the package, an added file or a front matter choice changes, a detached element, and a kept paragraph finding equal to a fresh one).

### Changed: shadow check for the confirming pass (2026-11-06)

Stretch 3 of `docs/single_analysis_plan.md`. The Fix ends by running every repair once more to see whether anything is left. Before that pass can be replaced by a check of what is dirty, the check has to prove it predicts correctly, so it now runs beside the real pass and writes only to the Fix log.

- New `dirty_check.py`, `DirtyTracker`: remembers, for each repair, the book state at which it last found nothing to do. Before each run it predicts "clean" when the book is unchanged since then. After the run it compares: a clean-predicted run that found nothing is an agreement (a run a skip would have saved), and a clean-predicted run that changed something is a disagreement. At the end of each pass it also checks that the book did not change without a repair reporting it, which would make every prediction unsafe.
- `engine.py`, `_run_repair_passes`: runs the tracker next to every repair, settling runs included, and writes `[Shadow check]` lines to the log (one per disagreement, and one summary line at the end). Nothing a repair sees or does depends on it. The command line `repair` also keeps the analysis store when it analyzes again after applying splits.
- The Overview, Fix This Book, Fix a Folder and the command line already share one store through the report they pass along (earlier stretches). Front matter choices from the Review tab reach every finding through `store.overrides`.

Result on all 26 example books: 2,356 repair runs, 0 wrong predictions, 0 passes where the book changed without a repair reporting it. Only 4.7% of runs (110) were skippable. The check is correct but cautious: it fingerprints the whole book, so any change anywhere makes every repair dirty. The savings need each repair to have its own inputs, which is what Phase 2 builds (Stretches 4 to 10).

Checks: auto-fix of all 26 example EPUBs, identical to the previous version apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; direct tests of the tracker (clean and dirty, a wrong prediction, an unreported change, no false alarm). The tracker adds about 1 second to a Fix of Tarzan (35.6s against 34.5s).

### Changed: Class Cleanup, Span Cleanup and Unused CSS read a shared page index (2026-11-06)

Stretch 4 of `docs/single_analysis_plan.md`. None of the three repairs used the analysis. Each walked every element of every page to find the same few facts, so the first of the self-scanning repairs now share one record per page.

- New `class_usage.py`, `PageClassUsage`: for one page, every class name on it, the class names on spans, how many spans carry nothing but a class, whether any element has an empty `class=""`, whether it has a script, the text of its style blocks, and whether it has a style block at all. The analysis store keeps it per page (`class_usage` finding) and works a page out again only when the page changed.
- `class_cleanup_repair.py`: the CSS text and the list of mentioned classes come from the records, and a page whose classes all have a rule (and has no empty `class=""`) is not opened.
- `span_cleanup_repair.py`: the classes used on spans and the CSS text come from the records, and only pages with a span that could be removed or unwrapped are opened.
- `unused_css_repair.py`: the used classes and the script check come from the records (a page that failed to load is still read from its raw file), and only pages with a style block are looked through for embedded styles.
- The three repairs take the store from the analysis report they are given. Without one (called on their own) they read the pages themselves, so the Overview's per-repair checks, Fix and any outside caller work either way. What each repair removes is unchanged.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; the three repairs, old against new, on 24 example books twice over (with and without a script) after injecting an empty class, an unused class, a span with an id, an empty span and a style block: identical pages, files and counts in all 48 cases, and a second run finding nothing; direct tests of the page records (equal to a fresh read, no page read again when unchanged, an edited page read again). Time on Tarzan is about 0.6 seconds more, within run-to-run noise: these three repairs were never the slow part there (each under 0.3 seconds). The point is that they now take their facts from the shared index, which is what lets Stretch 11 skip them when nothing they read has changed.

### Changed: Line Height, Text Size, Embedded Stylesheet Consolidation and Body Paragraph Look read the page index (2026-11-06)

Stretch 5 of `docs/single_analysis_plan.md`. The page record added in the last stretch (`class_usage.py`) now also answers what these four repairs used to walk every page to find. None of them reads the analysis report, so each now asks the analysis store (through the report it is given) for the records.

- `class_usage.py`: each page's record also holds the classes on non-inline elements and on anything inside a heading, whether an element has a line height or a font size (with text) in its own style, how many elements have text and how many characters, how many pieces of visible text count for Text Size and how many characters, and the class of each one-class paragraph that has text. The tag lists the repairs share (headings, inline tags, the tags Text Size ignores) live in this file so the records and the repairs agree.
- `line_height_repair.py`: the heading classes come from the records, and only pages with a style block or an inline line height are opened.
- `text_size_repair.py`: a page with no class that has a font size is not walked. Its text is added to the totals from the record, at the same place in the order, so a tie between two sizes is still broken the way it always was. A page with an inline font size on text still ends the search at once, as before.
- `body_variant_repair.py`: only pages that have a paragraph of the variant class are opened. The records are asked for again for each variant, because switching one variant's paragraphs changes the pages the next one looks through.
- `stylesheet_dedupe_repair.py`: only pages with a style element are looked through.
- `paragraph_indent_repair.py`: `_book_rules`, which Text Size, Header Spacing and Paragraph Indent share, can take the records for the style blocks. Only Text Size passes them for now.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; the four repairs and Text Size's two findings, old against new, on 24 example books in five variants (plain, text in a big-sized class on every page, small-cap runs in a small-sized class, the same embedded stylesheet on every page, inline line heights): 120 cases identical (pages, files, counts), including 16 where Text Size changed a book, 23 where the repeated stylesheet was moved and every one of the line height and body paragraph variants; direct tests of the new record fields. Time on Tarzan is unchanged (38.7s against 38.6s).

### Changed: Reader Settings, Paragraph Spacing and the class profiles read the shared index (2026-11-07)

Stretch 6a of `docs/single_analysis_plan.md`. The class profiles (which classes are paragraphs, headings, and so on) used to be rebuilt by each step that needed them. The analysis store now builds them once for the book as it is and hands the same copy to every step that asks (`class_profiles_for` in `class_map.py`).

- `class_usage.py`: each page's record also holds the classes on elements that are not paragraphs or inside a heading, the classes on the body, whether a paragraph or the body has an inline style, and whether another element sets a font family inline.
- `analysis_store.py`: the color and font findings share one profile build, and it is reused until the book changes.
- `reader_settings_repair.py`: opens only pages that have a style block, an inline body or paragraph style, or an inline font family. The paragraph and heading class lists come from the records.
- `paragraph_spacing_repair.py`: opens only pages that have a style block.
- `body_variant_repair.py` and the automatic Class Standardize in `engine.py`: take the shared profiles.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; Reader Settings, Paragraph Spacing, Body Paragraph Look and the cleanup steps, old against new, on 24 books in five variants (120 cases): identical pages, files and counts; direct tests of the new record fields and the shared profiles. Time on Tarzan is unchanged within noise.

### Changed: Class Standardize reads the page index (2026-11-07)

Stretch 6b of `docs/single_analysis_plan.md`, which finishes Stretch 6. Class Standardize (the mapping applied by the automatic fix and by a mapping file) used to walk every element of every page, both to count and to repair.

- `class_standardize.py`: the count looks only at pages whose record lists the mapped class. The repair opens a page only if its record shows a style block, a mapped class, or a class that already has a chapter heading's new name (the chapter break marking needs those). The results and their order are the same as before.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; Class Standardize, old against new, on 24 books with and without injected edge cases (48 cases, 36 of them changing the book): identical pages, files and counts, and nothing left for a second run. The shadow check still shows 0 wrong predictions.

### Changed: Dead Link Cleanup, TOC Cleanup, Page Titles and Cover Repair's links read a shared page index (2026-11-08)

Stretch 7 of `docs/single_analysis_plan.md`. These steps used to walk every element of every page to find links, ids, titles and empty pages. The analysis store now keeps one record per page (`link_index.py`, the `links` finding), and each step opens only the pages its record says can have something to do.

- `link_index.py` (new): each page's record holds its ids and anchors, whether it is the navigation document, the links that could be dead, the files its links go to, the first few text blocks as heading keys with their anchors, the book paths its links reach, whether its body is empty, the text of its `<title>`, and the picture and link addresses Cover Repair looks at. The helpers that Dead Link Cleanup and TOC Cleanup used to keep for themselves (heading keys, anchors, the empty page test) live here so the records and the steps agree.
- `dead_link_repair.py`: a page is opened only when a link on it goes to a missing file, or to a spot that is missing from a page of the book. The heading index used to repoint links is built from the records.
- `toc_cleanup.py`: the empty page test and the check that nothing links to an empty page read the records.
- `page_title_repair.py`: a page that already has a real title is not opened.
- `cover.py` and `cover_repair.py`: the stale cover link repair, the picture rewrite after a rename and the unused image check skip pages whose records show nothing to change. The duplicate page search still reads the few pages after the cover.
- `analysis_store.py`: the `links` finding is stored per page like the class usage records.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; the four steps, old against new, on 572 cases (26 books with injected dead links, placeholder titles, empty pages, repeated and blank contents entries and stale cover links, with and without a store) plus 40 cases on 20 books made to hold a duplicate cover page: identical pages, files, counts and report lines. The shadow check still shows 0 wrong predictions in 2,356 runs. Time on the examples is unchanged within noise.

### Changed: Mid-Word Hyphen, Quote Style, Div Paragraphs, Extra Page Break Removal and Chapter Title Cleanup read a shared text index (2026-11-08)

Stretch 8 of `docs/single_analysis_plan.md`. These steps used to walk every element of every page to look at its text. The analysis store now keeps one record per page (`text_lines.py`, the `text_lines` finding), and each step opens only the pages its record says can have something to do.

- `text_lines.py` (new): each page's record holds its words and hyphen pairs, its quote counts, its count of text paragraphs and its text-only divs with their classes, whether any element forces a page break, its leading headings with the separator each numbered title uses, and the files its links go to as a whole. The helpers these steps used to keep for themselves (the hyphen chain patterns, the quote slots, the div tests, the heading finder) live here so the records and the steps agree.
- `hyphen_leftover_repair.py`: the word and pair counts are added up from the records, and a page is opened only if it holds a pair that will be joined.
- `quote_style_repair.py`: the curly and straight totals come from the records, and a page is opened only if it has a straight quote of a kind being converted.
- `div_paragraph_repair.py`: the plan for the book is built from the records, and a page is opened only if it has a div of a planned class.
- `extra_page_break_repair.py`: a page is opened only if some element on it forces a page break.
- `chapter_title_cleanup.py`: the navigation page flag comes from the link records, the title style and the headings that need a new separator come from the text records, and the check for links to a whole file runs only for a contents entry that passed every other false chapter test.
- `analysis_store.py`: the `text_lines` finding is stored per page like the other page records.

Checks: auto-fix of all 26 example EPUBs, old code against new, identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; the five steps, old against new, on 1,820 cases (26 books with injected hyphen pairs, mixed quotes, text-only divs, forced page breaks and mixed title separators, with and without a store) plus a made-up false chapter, one merged and one blocked: identical pages, files, counts and report lines. The new page record was also compared with the old per-step reading on every page of the examples. The shadow check still shows 0 wrong predictions in 2,356 runs. Time on the examples is unchanged (226s against 233s for all 26).

### Fixed: chapters counted across Parts, a sparse table of contents, and Part links (2026-11-09)

Found in Altered Carbon (Richard Morgan, a Calibre conversion of a MOBI, added as `examples/AlteredCarbon-PartsTOC.epub`). The repair added no space under the chapter headers, left all 42 chapters out of the contents, and the Part entries opened the last page of the section before each Part. Three separate causes:

- `chapters.py`: the book numbers its chapters straight through (Chapter Fifteen ends Part 2, Chapter Sixteen opens Part 3). The sequence search only let the count restart near 1 when it crossed a Part, so it broke at every Part and kept just the longest piece (Chapters 16 to 26 of 42). Chapters nested under a Part may now also keep counting up across the break, but only when both ends carry a label word ("CHAPTER SIXTEEN"), and a run of bare numbers is never linked to labeled chapters across a Part. Chapter Markup and Chapter Header Spacing only act on confirmed chapters, so this is why the spacing never appeared. Images-PageNumbers now finds its Chapters 1 to 9, which the old search lost for the same reason.
- `chapters.py`: one line of story text, "Volume II" (an in-story book title), passed as a Part of its own. A lone Part marker that uses a different label word than a real run of three or more Parts ("PART 1" to "PART 5") is now dropped (`_drop_stray_singleton_parts`).
- `toc_supplement.py` (new) and `modules/toc_generation.py`: a table of contents with more than two entries was always taken as the book's own and left alone. It is now rebuilt from the detected chapters and Parts when it lists fewer than half as many entries as there are confirmed chapters (at least 5). Original entries with no counterpart (Acknowledgements) are kept and put in reading order, label spacing is tidied the way the Whitespace Normalizer would ("PART 1 : ARRIVAL" to "PART 1: ARRIVAL"), and the book's own contents page (a run of one-link paragraphs) is pointed at the rebuilt places, since it carried the same stale Part links. The Part links were stale because Calibre leaves each Part's anchor at the end of the file before the Part's title page.

Checks: all 26 example EPUBs repaired with the old code and the new, outputs compared file by file. Identical except Altered Carbon (new), Images-PageNumbers (Chapters 1 to 9 now marked and spaced) and BiteBack-BoxSet (contents of 5 entries rebuilt to 79, with the three book titles and Acknowledgements kept). Repairing each of those three outputs again changed nothing.

### Changed: Scene Opener Markers, the book's own scene marker, Scene Break Markers and Chapter Header Spacing read a shared scene index (2026-11-09)

Stretch 9 of `docs/single_analysis_plan.md`. These steps used to walk every paragraph of every page to find the few pages with a scene opening in capitals, a row of ornament glyphs or a chapter header. The analysis store now keeps one record per page (`scene_index.py`, the `scene_index` finding), and each step opens only the pages whose record shows something that can change.

- `scene_index.py` (new): each page's record holds its count of paragraphs with text, how often each paragraph class and each wrapper element is used, how many paragraphs open with capitals, whether any paragraph is an opener candidate, whether any paragraph could be a scene break marker or the book's own marker line, and whether any element carries a chapter marker stamp.
- `scene_openers.py`: the test for an opener candidate is one shared helper (`opener_candidate`) used by the records and the page scan. The book-wide checks (enough openers, not too many, one look, a distinctive look) add up the records, and only a page with an opener candidate is scanned for the openers themselves.
- `modules/scene_opener_repair.py`: passes the records in.
- `modules/scene_marker_repair.py`: `house_marker_text` and `find_markers` skip a page whose record shows no paragraph that could be a marker. Scene Break Normalizer, Paragraph Repair and Scene Opener Markers get the same saving through `house_marker_text`.
- `modules/header_spacing_repair.py`: a page is opened only if its record shows a chapter marker stamp or it holds one of the chapter analysis's marker elements. Without a store every page is read, as before.
- Extra Content Removal reads only the front matter labels and a few front and back pages, so nothing in it was moved.
- `analysis_store.py`: the `scene_index` finding is stored per page like the other page records.

Checks: all 27 example EPUBs repaired with the old code and the new, outputs identical apart from the modified time in the OPF; fixing the fixed outputs again changed nothing; opener findings, the book's marker text and the marker lists compared old against new on 30 books (the examples plus three made-up books: one whose scene changes open with capitals and which qualifies, one with a row of "∞ ∞ ∞" markers, and a plain one): identical. The shadow check is unchanged: 0 wrong predictions in 2,397 runs.


### Fixed: missing space after a title such as "Mrs." (2026-11-09)

Found in Altered Carbon: 147 names written with no space after the title ("Mrs.Bancroft", "Mr.Dimitri", "Ms.Kawahara"). They were already glued in the book as it came in (Calibre conversion of a MOBI), so the repair did not cause them, but the Whitespace Normalizer would not fix them either: its missing-space rule deliberately skips any word in its abbreviation list, which includes every title, so that initials and abbreviations are never mangled.

- `whitespace.py`: a capitalized title (`HONORIFICS`: Mr, Mrs, Ms, Mx, Dr, Prof, Rev, Capt, Col, Lt, Sgt) followed by a period and a capitalized word with no space now gets the space ("Mrs. Bancroft"). A title can only be followed by a name, so this is never the end of a sentence. The word before the period must be the whole title, in capitals as written, so "mr.Smith", initials ("J.Smith"), acronyms ("U.S.A.Then"), "etc.Then" and "St.Louis" are left as they were. It rides the existing "Missing space after punctuation" setting and report line.

Checks: the new rule on 10 hand-written cases (titles fixed; lowercase, initials, acronyms, other abbreviations and an already spaced title unchanged). Altered Carbon repaired: 147 glued titles before, 0 after, and repairing the output again changed nothing. No other example EPUB contains a glued title, so none of the other 26 can change.


### Changed: Junk File Removal, Color Strip and Font Strip read shared page records (2026-11-10)

Stretch 10 of `docs/single_analysis_plan.md`. Junk File Removal used to open every page to see which files it points at, and Color Strip and Font Strip walked every page looking for inline colors and fonts. The analysis store now keeps the facts per page, and each step opens only the pages that can have something to do.

- `file_refs.py` (new): the files each page points at (pictures, other files, stylesheet `url(...)` values), kept by the store as the `file_refs` finding.
- `modules/junk_file_repair.py`: decides which files are in use from the records, and rescans only pages whose record names a file it is about to change.
- `class_usage.py`: each page record also says whether it has an inline color, an inline font family, a `<font>` tag with a color or face.
- `modules/color_strip.py`, `modules/font_strip.py`: open only pages where the record shows one of those, or a style block.
- `analysis_store.py`: the `file_refs` finding is stored per page like the others.

Checks: all 27 example EPUBs repaired with the old code and the new, outputs identical apart from the modified time in the OPF. Color Strip and Font Strip run with and without the store on the 27 examples and 5 made-up books: identical pages and reports. The other steps in the stretch (Title Cleanup, Identifier Standardize, Author Initials, Metadata Sync, EPUB 3 Upgrade, Image Repair) read no pages, so they were not changed.


### Changed: the Fix skips repairs that have nothing new to look at (2026-11-10)

Stretch 11 of `docs/single_analysis_plan.md`. After a pass changed something, the Fix used to run a group of repairs a second time inside the pass (the settling step) and then every repair again in the next pass. Now the next pass skips any repair that found nothing to do while the book has not changed since.

- `engine.py`: the settling step and its two lists are removed. A repair that is clean for the current state of the book is skipped, and the Fix log ends with a "[Dirty check]" line saying how many repair runs were skipped. The cap on passes stays as a safety net.
- `dirty_check.py`: the tracker now decides what to skip instead of only watching. If the book ever changes without a repair reporting it, the tracker forgets what it knew, so nothing is skipped on stale information.

Checks: all 27 example EPUBs repaired with the old Fix and the new, outputs identical apart from the modified time in the OPF; fixing 8 of the fixed outputs again changed nothing. Time was not compared.


### Changed: clean-up after the single analysis work (2026-11-10)

Stretch 12 of `docs/single_analysis_plan.md`, the last one. A scan for code that nothing calls found a few leftovers.

- `contents_filter.py`: `filter_contents_page_candidates` removed (the detector class it wrapped is still used).
- `headings.py`: `is_marked_header` removed.
- `isbn_lookup.py`: `extract_isbn_from_epub` removed (`find_isbn_candidates` is what the ISBN lookup and the omnibus splitter use).
- `serialize.py`: `load_report` removed (nothing reads the saved report file back; it is still written).
- `structure.py`: `_text_from` removed.
- `report.py`: unused `Table` import removed.
- `README.md`: a short paragraph on the one-analysis idea.

Kept on purpose: `PageFindingCache` (the analysis store is built on it and every page index uses it) and `_REFRESH_BEFORE` in `engine.py` (three names, still used before the three text repairs).

Checks: all 27 example EPUBs repaired with the old code and the new, outputs identical apart from the modified time in the OPF; fixing 8 of the fixed outputs again changed nothing. Measured on the same machine against the code from before Stretch 11, the Fix on Tarzan, War and Peace and Images-PageNumbers now takes 3 passes instead of 2 and 9% to 22% longer. The figures and the open question are in `docs/single_analysis_plan.md`.

### Added: Bold Text (2026-11-10)

Reported by Jacob on Die Trying (Lee Child, a conversion from MOBI): the repair left the whole book in bold. Every paragraph is wrapped in `<span class="bold">` and the class only says `font-weight: bold`, so 100% of the 762,808 characters of body text were bold and no repair looked at it. New module Bold Text (`bold_text_repair`, on by default) unwraps bold wrappers when they cover at least 85% of the book's body text and the body text is at least 3,000 characters long (`min_share` and `min_chars` in `[bold_text_repair]`). A book that is bold from cover to cover has no real emphasis left to protect.

- A wrapper is a `<b>`, `<strong>` or `<span>` that carries nothing but a class that only makes text bold (every rule that names the class is a plain `.class` rule holding only `font-weight: bold`, bolder or 600 and up, and no other selector reaches it). A wrapper with an id, a style, a language or any other attribute is never touched.
- Left alone: anything inside a heading (h1 to h6), the paragraph Chapter Markup marked as a chapter title, and any short block (80 characters or fewer) whose class differs from the class of the book's main text, so title lines, part names and bylines keep their bold. Those short blocks are also left out of the 85% count.
- The stylesheet reader skips the first rule after a one-line `@namespace` statement, which Calibre writes at the top of its stylesheets (in Die Trying that rule is `.bold`). Bold Text strips such statements before it reads the rules; the shared rule reader in `paragraph_indent_repair.py` was not changed.
- The text of each page is compared before and after, and the page is left alone if it would change. Skipped on fixed-layout books. It runs just before Class Cleanup and Span Cleanup, and Unused CSS drops the `.bold` rule later if no title still uses it.
- `config.py`, `ebook_fix.toml`, `engine.py`, `gui/app.py` and `gui/overview_view.py`: the module is registered like the other style repairs (Styling and Fonts group in the GUI overview).

Result on Die Trying: 5,134 bold wrappers across 44 pages removed, the 53 left are the chapter titles, the book title and author lines and the converter notes at the back. The visible text of every page is identical, and a second run finds nothing. Checks: the module's logic was run on the Die Trying pages and stylesheet on its own; the full repair across the example EPUBs was not run for this change.

### Added: Blockquote Paragraphs (2026-11-20)

Reported by Jacob on Altered Carbon (Richard Morgan, a Calibre conversion from MOBI): after the repair the last paragraph of every chapter had strange spacing. Cause: that paragraph is a `<blockquote class="calibre5">` while every other paragraph is a `<p class="calibre6">`, and the blockquote class carries `margin-left: 2em` and `text-indent: 1em`, so the end of each chapter sat further in than the text above it. No repair looked at it because the pages looked like ordinary paragraph pages. New module Blockquote Paragraphs (`blockquote_paragraph_repair`, on by default) turns those blockquotes back into normal paragraphs.

- The book's body class is the class most paragraphs of 20 characters or more use (at least 50 of them, and at least half of all such paragraphs).
- A blockquote is a match when it holds only text and inline tags (no paragraphs, no line breaks), has no style attribute, sits directly in the body or a plain wrapper div, has a body paragraph just before it and no body paragraph just after it. A real quotation inside the story is followed by more paragraphs, so it does not match.
- A class is converted only when at least 5 of its blockquotes match and they are at least 70% of that class's blockquotes in the whole book. The dedication and title page blockquotes in Altered Carbon (4 of 48 for that class) stay as they are.
- A converted blockquote becomes a `<p>` with the book's body class. Its id and other attributes stay, and the text of each page is compared before and after (the repair stops with an error if it would change). Skipped on fixed-layout books. It runs right after Div Paragraphs, so Paragraph Repair and the style repairs see a normal paragraph.
- `config.py`, `ebook_fix.toml`, `engine.py`, `gui/app.py` and `gui/overview_view.py`: the module is registered like Div Paragraphs (Text and Paragraphs group in the GUI overview).

Result on Altered Carbon: 44 blockquotes (prologue, 42 chapters, epilogue) became paragraphs in 44 pages; the visible text of every page is identical and a second run finds nothing. A test with 8 real mid-story quotes added to the book, and another with only 3 chapter-end blockquotes, converted nothing.

### Added: Opening Quotes and Contents Page (2026-11-21)

Follow-up on Altered Carbon after the Blockquote Paragraphs fix. Two more problems Jacob agreed to have fixed.

**Opening Quotes** (`opening_quote_repair`, on by default). The first paragraph of Chapter Four (`You seem ill at ease, Mr. Kovacs. Are you?”`) and Chapter Twenty-One (`You know anything about synamorphesterone?”`) have a closing curly quote and no opening one; the original MOBI already lacked it. The module looks only at the first paragraph after a chapter heading (heading marked by Chapter Markup or an h1 to h6, blank gap paragraphs skipped) and only in a book with at least 10 opening and 10 closing curly quotes. It adds `“` at the start of the paragraph's text when the paragraph starts with a letter, holds exactly one `”` and no `“`, `‘` or straight `"`, and the `”` ends the paragraph right after `.` `?` `!` `,` a dash or an ellipsis. The page text is checked to differ by that one character. It runs after Quote Style. Found three in Altered Carbon: Chapters 4 and 21, and Chapter 15 (an italic quotation from Quellcrist Falconer). Mid-chapter paragraphs are never touched (`I got as far as the door—”` in Chapter 42 stays).

**Contents Page** (`contents_page_expand`, on by default). The book's own "Table of Contents" page, the last page of the book, listed Acknowledgements, Prologue and the five Parts and none of the 42 chapters. When a run of at least 3 neighbouring link-only lines all match entries of the book's table of contents (same labels, same order, labels unique) and at least 3 entries are missing, the missing ones are added in table of contents order as copies of a neighbouring line (same class and markup) pointing at the entry's page and anchor. Existing lines are not changed. It runs right after TOC Generation, so the table is final. Result: 7 lines became 50. The chapter-title rules came from the example run: without them the module also expanded the box set BiteBack (a list of 4 book titles, 79 chapters added), MM5_Incomplete (a Cover/Title Page/Dedication list) and the Tarzan omnibus.
- `contents_filter.py`: `drop_link_list_candidates` now also drops a chapter candidate that is a link-only line when five or more different link-only lines sit beside it, even if fewer than five of them are candidates. Without this, the expanded page made Chapter Markup and Header Spacing treat PROLOGUE, PART 1 and EPILOGUE on the contents page as chapter headings, add blank gap lines and then insert the entries a second time.
- `config.py`, `ebook_fix.toml`, `engine.py`, `gui/app.py` and `gui/overview_view.py`: both modules are registered like the other repairs.

Checks: all 27 example EPUBs repaired before and after: only Altered Carbon changed (Chapters 4, 15 and 21 and the contents page), plus the Tarzan omnibus, whose contents list no longer gets blank gap lines added to it by Header Spacing (a side effect of the `drop_link_list_candidates` change, an improvement). Altered Carbon repaired from the previous output: only 4 pages changed besides the blockquotes (three quote pages and the contents page), the visible text differs only by the three quote marks and the new contents lines, and a second run finds nothing.

### Added: Recurring Name Repair (2026-11-23)

Reported by Jacob on Die Trying (Lee Child): slight scan errors in names, such as "Readier" for "Reacher" and "Clock 17" for "Glock 17". New module Recurring Name Repair (`modules/recurring_name_repair.py`, `recurring_name_repair`, on by default) fixes the kind the book itself can prove. No name list is typed in: `name_stats.py` keeps, per page, how each word of five letters or more is written (capitalized in the middle of a sentence, capitalized at a sentence start, or lowercase), and the module reads those counts from the analysis store like the other page records.

- A name is a word capitalized in the middle of sentences (after a word, a comma or a semicolon) and never written in lowercase. A capital at a sentence start proves nothing and is not counted.
- A wrong spelling is replaced only when all of these hold: the name is written at least 100 times (at least 12 capitalized mid-sentence) and at least 10 times as often as the wrong spelling, so it is one of the names the book is built around; the wrong spelling is never written in lowercase; it has the same length as the name and differs only by one or two look-alike letter pairs (c/e, c/o, c/d, g/c, i/l, i/t, h/n, n/u and a few more) or a letter group a scan reads as one ("rn" as "m", "cl" as "d"); no second name is nearly as close; and the sentence holding it does not also hold the name. A scan that misreads one name the same way many times is therefore fixed (Die Trying: "Readier" 54 times against "Reacher" 988), because a book built around one name does not also have a second major character whose name differs only by look-alike letters. The first version only allowed 3 wrong spellings, and a test on Die Trying showed it fixed nothing.
- Differences that are not scan mix-ups are never treated as errors: a letter added or dropped ("Margraves"), a changed accent ("Kremlin" and "Krémlin") and a swap between two vowels ("Carrie" and "Corrie", "Russie" and "Russia", "Thebes" and "Thobos"). The first version allowed these and the example books showed it changing real names, so it was tightened.
- Words that are also ordinary words in the book ("Clock" for "Glock", where "clock" is a real word) and names that appear only a few times are never changed. They are listed by `review_candidates()`, which the command line analysis prints as "Possible misspelled names" (with `--details` the full list with context). They are not counted as issues, so the repair loop and the dirty check never see them.
- Words under five letters, headings, code and style blocks are never read or changed. A possessive keeps its ending ("Readier's" becomes "Reacher's").
- `analysis_store.py`: `name_stats` is added to the page findings. `config.py`, `ebook_fix.toml`, `engine.py`, `gui/app.py` and `gui/overview_view.py`: the module is registered like Mid-Word Hyphen Repair (Text and Typography group), skipped on fixed-layout books.

Checks: a made-up book with Readier, Clock 17, a real clock, Margraves, Keller and Kellen, Mario and Maria and a heading: only the clear Readier cases changed, the rest were left or listed, and a second run changed nothing. Die Trying (Lee Child) through the command line `repair`: 54 "Readier" became "Reacher", a word-by-word comparison of the whole book before and after showed no other text change, and a second run finds nothing. All the example EPUBs were analyzed (not repaired): one automatic change (Chisurn to Chisum in MM21); the other possible scan errors (Golbey, Doian and so on) were not changed because the name is in the same sentence, and are listed for review. Not fixed: "Clock 17" for "Glock 17" in Die Trying. "Clock" is written about 40 times capitalized mid-sentence, more often than "Glock" (12), and "clock" is also a real word there (40 lowercase), so the book's counts cannot settle it. Not built: showing the possible misspelled names in the GUI (command line only for now).

### Added: Possible Misspelled Names on the Review tab (2026-11-24)

The names Recurring Name Repair will not change on its own (the name is in the same sentence, the wrong word is also an ordinary word, or the name is rare) now appear on the GUI Review tab as "Possible Misspelled Names". Each row shows the wrong spelling and the name, how many places it is in, how often the name appears, why it was not changed and up to three sentences of context. Ticking a row replaces every capitalized use of that spelling when Fix This Book runs.

- `RecurringNameRepair.review_groups()` builds the rows (id "wrong>name") and `apply_accepted()` applies the ticked ones. The pairs are worked out again from the book as it is at Fix time and an id that no longer matches is ignored, the same way the color and font choices work. A ticked row is changed even if the module is switched off, because the person asked for it.
- `gui/app.py`: `_name_review_groups`, the Review count, the staged choices (`accepted_name_ids` in `staged_review.json`, form field `name_accept`), the Fix step and `name_review_count` on the result page. `templates/review.html` and `templates/fix_result.html` carry the section and the result line.

Checks: on the made-up book the rows were "Readier to Reacher" (name in the same sentence) and "Clock to Glock", ticking both changed only the capitalized words (the lowercase "clock" and the sentence-start "Clock hands" stayed), a second listing was empty, and an unknown id changed nothing. Die Trying shows no rows, since "Clock" is left alone by design.

### Added: Glued Word Repair (2026-11-24)

Found while surveying the example books: words a bad scan ran together, like "anthropologistfrom" and "aboutfive" in `RunTogetherText.epub`, "hisguns" and "thebetter" in MM21 and "thedoor" in Die Trying. No existing module handled it. New module Glued Word Repair (`modules/glued_word_repair.py`, `glued_word_repair`, on by default) puts the space back. `word_stats.py` keeps, per page, how each word of three letters or more is written (the same record as `name_stats.py`, with shorter words) and the module reads it from the analysis store.

- A first survey allowed any split into two common words and mostly found real compounds ("fireplace", "nighttime", "downright", "overheard"), so it was narrowed to splits where one piece is a small function word.
- A word is split only when the book writes it at most twice and never capitalized mid-sentence; one piece is a function word ("the", "his", "they", "them", "was", "had", "has", "she", "you", "but", "that", "this", "about", "across", "their", "would", "could", "should", "been", "and" or "from" at the start; "the", "and", "from", "that", "this", "you" or "but" at the end); the other piece has at least four letters, appears on its own at least 20 times and at least 10 times as often as the glued word; there is exactly one such split; and the book is English ("the" at least 100 times).
- Words that open with "with", "what", "some", "over", "under", "for" and similar are never split ("withdrew", "somewhat", "overheard", "forgave"). "thataway", "hisself", "therefrom" and "wherefrom" are left alone. Only the space is added, so capitals are kept.
- `analysis_store.py` (`word_stats`), `config.py`, `ebook_fix.toml`, `engine.py`, `gui/app.py` and `gui/overview_view.py`: registered like Recurring Name Repair (Text and Typography group), skipped on fixed-layout books.

Checks: all the example EPUBs and Die Trying were analyzed. RunTogetherText: 60 places in 53 words found and split, a word-by-word comparison showed only those splits, and a second run finds nothing. Die Trying: "thedoor" became "the door" and nothing else changed. MM21: nine words (themthat, theranch, hismule, findyou, thebetter, hisguns and so on). Images-PageNumbers: "thestaff". Every other example had no changes, including the two with real "therefrom" and "wherefrom" words. Not fixed: "wherethe" in Die Trying (the old-fashioned stem "where" is excluded on purpose) and glued words with a piece under four letters or that are not built on a function word.

### Added: Garbled Text detection (2026-11-30)

Reported by Jacob on Die Trying (Lee Child): the start of chapter 26 is nonsense (`' " " " " IS NAME IS JACK REACHER,"`, `I I "Good call...`, `rem em-.1.` and `Abered him.`), the worst damage he had seen. It cannot be repaired from the text, so this only finds it. New `garbled_text.py` reads every paragraph and lists stretches that look like scan nonsense. Nothing is changed and nothing is counted as an issue, so the repair loop and the dirty check never see it.

- Clear signs (one is enough): three or more loose quote marks in a row; a hyphen followed by punctuation and a digit inside a word ("em-.1."); the same lone letter twice in a row with nothing between ("I I"). "I, I", "I? I?" and spaced ellipses are real speech and are not flagged.
- Signs that only count for the first paragraph after a chapter heading, where a lost drop cap leaves a broken first line: the line starts with a lone letter ("E NEED TO TALK"); a closing quote mark comes before any opening one (the opening quote was lost); a line of capitals broken by an ordinary word ("His NAME is JACKSON"). A chapter heading is a real one (chapter, part, number words, digits, roman numerals, the tool's own chapter marker or an h1 to h3), so a running page header like "26 Mickey Zucker Reichert" does not count.
- Weak sign: a lone letter other than "a", "A" or "I". Two weak signs are needed.
- Neighbouring damaged paragraphs are joined into one entry. A short paragraph right after one, holding a word the book never writes anywhere else ("Abered"), is taken to be the rest of the same damage.
- `engine.py`: the command line `analyze` prints "[Possible Garbled Text -- Manual Review]" with a count (with `--details` the page, the reasons and an excerpt). `gui/app.py` and `templates/review.html`: a read-only "Possible Garbled Text" section on the Review tab (page, excerpt and reasons, nothing to tick) that is also counted in the Review total.

Checks: Die Trying shows exactly 7 entries, all real: chapter 26, plus damaged openings in chapters 12 ("HELL IS THIS?"), 13 ("E NEED TO TALK"), 28 ("His NAME is JACKSON"), 34 ("R BACKER"), 35 and 38 (opening quote lost). All the example EPUBs were analyzed: the first version flagged 127 places in AdParts-Synthetic and 37 in Images-PageNumbers (spaced ellipses, "I, I" speech and page-split books), so those rules were narrowed, and the final run shows nothing in 25 of the 27 EPUBs. The rest are real: four chapter openings in Altered Carbon that lost their opening quote mark and one "I I" in Omnibus-Tarzan. Not built: fixing any of it. A missing opening quote at the start of a chapter ("WE'RE GETTING NO REACTION," in chapter 38 and "I REFUSE TO BELIEVE IT," in chapter 35) is the one case a repair could handle safely later; a lost first word ("HELL IS THIS?" for "WHAT THE HELL IS THIS?") would need the AI step in `docs/future_plans.md`.

### Changed: Opening Quotes now handles straight quotes (2026-11-30)

Follow-up to Garbled Text detection. Die Trying writes dialogue with straight quotes, and chapters 12, 35 and 38 open with only a closing quote (`I REFUSE TO BELIEVE IT," GENERAL GARBER SAID.`), which the curly-quote-only Opening Quotes module never looked at. `modules/opening_quote_repair.py` now picks a style per book: curly (at least 10 of each curly quote, as before) or straight (at least 20 straight quotes and fewer than 10 curly of either kind). In a straight-quote book, the first paragraph after a chapter heading is fixed when it starts with a letter and its first quote mark is a closing one (right after . ? ! , or a dash or ellipsis, then a space or the end). A straight " is inserted at the very start, and the same one-character check as before guards the change.

- A second fix in the same file: the empty `<a/>` anchor that sits between the heading gaps and the first paragraph in this book stopped the search, so no chapter was found. Empty anchors and spans are now skipped like blank gap paragraphs.
- Chapter 12 ("HELL IS THIS?" for "WHAT THE HELL IS THIS?") also gets its quote, but the lost words stay lost, and it no longer shows in Garbled Text because the quote problem is gone. Chapters 13, 26, 28 and 34 are still listed there.

Checks: Die Trying through the command line `repair`: exactly three one-character insertions (chapters 12, 35 and 38), a page-by-page text comparison showed nothing else changed, a second run reports no changes. All the example EPUBs were scanned: the only new hits are two real ones in Omnibus-Tarzan ("Weyley!" and "It looks like curtains," both chapter openings with a lost opening quote); the curly-quote books (Altered Carbon) behave as before.

### Changed: Opening Quotes now covers every paragraph, joins cut speech (2026-11-30)

Jacob saw many sentences missing their opening quote, some of them the end of a speech where a line break had been added by mistake. A survey of Die Trying found 381 paragraphs whose first quote mark is a closing one (the paragraph closes a quotation it never opened), which is far more than the 3 chapter openings fixed before. `modules/opening_quote_repair.py` now reads every paragraph with a small speech state (is a quotation still open from the paragraph before) and handles four kinds, all in the same module and under the same `opening_quote_repair` switch.

- **Dialogue lost its opening quote.** A paragraph that starts with a capital or a digit, closes a quotation it never opened, and either has the closing quote within its first 80 characters with a speech tag after it and at most one sentence before it ("That may not be the best option," he said.), or is all speech ending in the closing quote right after a paragraph that ended in a quote. The opening quote is added at the start. A paragraph of narration with a quotation lost in the middle is left alone, because the quote does not belong at the start (the first version put it there on MM5 and ChaptersNotAligned-New).
- **Speech that goes on from the paragraph before** (the paragraph before has an opening quote that is never closed, with any quote-free paragraphs of the same speech in between). The book's own habit decides what to do: if it writes real multi-paragraph speech (a paragraph after an unclosed one that starts with an opening quote, at least 5 times and at least 3 times as often as the lost ones), the opening quote is added (Omnibus-Tarzan 451 against 41, Altered Carbon 9 against 1). If it never does (Die Trying 0 against 120, Sidewinders 0 against 84), the line break was added by mistake and the paragraph is joined back onto the one before it with a space. The first plan was to add the quote everywhere; the counts showed that would have left the stray paragraph breaks in books that never write speech that way.
- **Cut mid-sentence.** The paragraph before does not end a sentence (no . ? ! quote or dash, or it ends with "Mr.", "Dr." and similar) and is a real paragraph of at least 40 characters and 6 words: joined. A shorter line before it is taken as a running header or page break and nothing is done.
- **Second opening quote after a speech tag.** `"The last five frames," McGrath said. That should just about cover it."`: a paragraph with exactly three quote marks (opening, a closing one followed by a tag of at most 8 words, a closing one that ends the paragraph) gets the missing opening quote at the start of the speech after the tag. This is the commonest case in Die Trying (165 of the 389 additions).
- Curly-quote books skip any paragraph that holds a straight quote (MM5 mixes them). A book is skipped entirely when its candidates are more than 30% of its paragraphs that open with a quote, because it probably writes quotations another way. Blockquotes, code, lists and table cells are not touched, and the text of each paragraph is checked to change by exactly the one quote mark (or the one paragraph break).
- A run can create the conditions for a few more fixes (Omnibus-Tarzan: 64 changes, then 1, then 0), so it takes two passes; the repair loop already runs until nothing changes.

Checks: Die Trying through the command line `repair`: 389 opening quotes added (3 chapter openings, 221 at paragraph starts, 165 after a speech tag) and 152 paragraphs joined, a whole-book text comparison ignoring quote marks and white space was identical, paragraphs with an odd number of quotes dropped from 588 to 37, and a second full run reports no changes. The module alone on every example EPUB: text identical after the change on all 11 books with hits (Sidewinders 109 joins, AdParts-Synthetic 109, ChaptersMisaligned 43, Omnibus-Tarzan 64, Images-PageNumbers 16, Altered Carbon 2, and a few single fixes). Not fixed: the 37 paragraphs in Die Trying with an odd quote count that fit none of these shapes (a single quote used as the opener, a tag longer than 8 words, three speakers in one paragraph), and speech where the opening quote was lost in a paragraph that also has no closing quote.


### Changed: Opening Quotes fixes speech cut after a tag and single-character quote slips (2026-12-01)

Follow-up on the 37 Die Trying paragraphs still left with an odd number of quote marks. `modules/opening_quote_repair.py` handles most of them under the same `opening_quote_repair` switch.

- **Speech after a tag cut by a paragraph break** (22 in Die Trying, the largest group). A paragraph that opens with a quote, closes it before a short speech tag (a speech verb, at most 8 words) and carries on with text that has no quote marks, then quote-free paragraphs (up to 6), then a paragraph whose only quote mark is a closing one at its very end: one speech. A paragraph that is only `"S," he said.` (comma before the closing quote) followed straight away by such a paragraph counts too. The words after the tag must read as speech (I, you, we, our, it's, are and similar), so narration is never joined. In a book that never writes speech across paragraphs (the same counts as before) the paragraphs are joined and the existing after-tag rule then adds the opening quote after the tag. A book that does write it is left alone by this rule.
- **After-tag rule widened.** A paragraph with 5 or more quote marks (`"I refuse," Garber said. "He's involved," Webster said in reply. That's for sure."`) now qualifies when everything up to the last mark pairs up and the tag holds a speech verb.
- **Single-character slips** (straight-quote books only), each only when the edit leaves the quote marks pairing up: a single quote used as an opener after a tag (`he said, 'about a mile."`, 3 in Die Trying; elisions like 'em are skipped), a lost comma and closing quote before a tag (`"It was her lunch break McGrath said. "What...`, 2), and a stray quote right after a tag before the next opener (`said." "We therefore`, 1).

Not fixed: the chapter 26 and French passage garbage (still in Garbled Text), `"In a truck," down the road here.` (a closer before a lowercase word may be a tag the verb list does not know), and `Teterson called, "Johnson told them.` (shuffled quote marks). A first version removed the closer in the lowercase case and wrongly changed one paragraph in Omnibus-Tarzan, so that rule was dropped.

Checks: Die Trying through the command line `repair`: paragraphs with an odd quote count 37 to 6 (garbled 3, one-offs 3), a whole-book text comparison against the previous output ignoring quote marks, commas and white space was identical, and a second run reports no changes. The module alone on all 28 example EPUBs: only Omnibus-Tarzan (2 extra one-character fixes) differs from before, with identical text.

### Added: Editing Garbled Text on the Review tab (2026-12-01)

Jacob asked to correct the Garbled Text findings (chapter 26 of Die Trying) inside the program, keeping italics and other formatting. `garbled_text.py` still only detects, but each finding now lists its paragraphs as segments: one per run of text (the plain text of the paragraph, and the text inside each italic, bold, link or other inline tag, labeled by kind). The Review tab shows one box per segment, so only the words can change and the tags around them stay. Leave a box as it is to change nothing; empty every box of a paragraph to delete it (the line `"Abered him."` after chapter 26 is one).

- **Saving.** Boxes save with the other Review choices (autosave, `garbled_edits` in `staged_review.json`). The original text of each paragraph is taken from the book when saving, never from the form, and line breaks and control characters in a box become spaces.
- **Applying.** `apply_garbled_edits` runs in Fix This Book next to the name corrections, before the repair modules. A paragraph is found again by the original text of its runs; only the runs that differ are rewritten, and the page is marked modified. An edit that matches nothing (the book changed, or it was already applied) is skipped, so a second run changes nothing. The result page reports how many corrections were applied.
- Only paragraphs the check flagged can be edited. The command line cannot edit; it still lists the findings.

Checks: Die Trying through the Flask test client (upload, Review page with 9 boxes, save two corrections, reload shows them, Fix reports 2 applied, chapter 26 reads `"HIS NAME IS JACK REACHER," WEBSTER SAID.` and `"Good call, General," McGrath said. "I guess they remembered him."`). A made-up paragraph with italic and bold runs: editing the italic run left `<i>` and `<b>` in place, an emptied paragraph was removed, an edit with no match was skipped, and applying twice changed nothing more.

### Added: table of contents missing Chapter One, contents page at the end, converter credit (2026-12-05)

Reported by Jacob on The Enemy (Lee Child, a MOBI conversion that had already been through the Bold Text repair): the dedication shares its page with Chapter ONE, the book's own contents list begins at TWO, the contents page sits at the very end of the book, and the last chapter ends with "This file was created with BookDesigner program" and three more lines. Four causes, four fixes.

- **A chapter page labeled "dedication"** (`frontmatter.py`). Any page containing the word "dedicated" was labeled a dedication, however long. The page holding the dedication line and the whole of Chapter One (about 700 words) was therefore "dedication" instead of story text. The word now counts only on a page of 150 words or fewer (`_DEDICATION_MAX_WORDS`).
- **A table of contents that is missing a few numbered chapters** (`toc_supplement.missing_numbered_chapters`, `modules/toc_generation.py`). A TOC with more than two entries used to be left alone unless it listed under half of the chapters. It is now also rebuilt when it has at least three entries, the book has at least five confirmed chapters, and the only chapters no entry points at are numbered ones making up at most 15 percent of the confirmed chapters. The rebuild is the same one the sparse case uses (detected chapters, original entries without a counterpart kept), for the NCX and the nav document. A TOC that leaves out many chapters, or an unnumbered one (a Prologue), is still the book's own choice. The book's own contents page is corrected too: its links are pointed at the rebuilt places, and a line is added for each chapter it had no line for (`add_missing_contents_links`; the new line copies its neighbour's style and the old first line and the new one swap the "first line" class).
- **A contents page after the last chapter** (`toc_supplement.contents_page_at_back`, same module). When the analysis is highly sure the book has exactly one contents page, in the back zone, it is moved in the reading order to just before the first page of the story. Only the spine order changes (the OPF guide reference, the file and its links stay). New switch `move_contents_to_front` in `[toc_generation]`, on by default. A book with a contents page in front, or none, is untouched.
- **A converter credit at the end of the last chapter** (`extra_partial.find_converter_credit`, `modules/extra_content_removal.py`). A short block opening "This file/book/ebook was created/generated/converted with/by ..." (short, no commas or quotes) among the last 8 blocks of the last chapter or a back matter page is taken out together with the short lines under it (address, date, parser name). Blocks that hold no text (page-break markers) stay. Nothing is removed when a long block follows the opening line. New switch `remove_converter_credits` in `[extra_content_removal]`, on by default (it is also listed with the other kinds on the Overview Extra content box and the Fix result page); `remove_ad_lines` still covers lines that carry an address.

Not changed: the dedication is still on the same page as Chapter ONE (a page break after the dedication line keeps them on separate screens); the book has no TWENTY-TWO heading at all (the old contents list skips it too), so there is nothing to add.

Checks: the repaired Enemy file run through `repair`: NCX and nav list ONE to TWENTY-FIVE (24 entries), the contents page is third in the reading order with a ONE line first and chapter links, the last chapter ends at "...where someone else told me to be", and a second run changes nothing.

### Changed: Review tab uses collapsible category boxes (2026-12-05)

Requested by Jacob to cut clutter. Each kind of review item is now a box like the ones on the Overview tab (`templates/review.html`). A category with items has a red dot, a red title, a count, and opens on click (closed to start). A category with none is a grey line that does not open. The choices, saving and Select All buttons are unchanged. A book with nothing at all to review still shows the single "Nothing here needs review" line.

Checks: Review page opened in headless Chromium for 12 sample books with no script errors; box counts matched which categories had items.

### Added: book summary HTML cut down to simple tags (2026-12-05)

Requested by Jacob. Fix This Book now keeps only `p`, `br`, `b`/`strong` and `i`/`em` in the summary (`metadata/description_html.py`, run by Title Cleanup). Other tags are removed and their text kept; block tags such as `div` become paragraphs; attributes are dropped. A summary with no HTML is unchanged. New switch `simplify_summary_html` in `[title_cleanup]`, on by default.

Checks: a made-up messy summary through the cleaner, then repair and a second repair on a sample book with that summary written into it.

### Added: Lost Letter Repair and an English word list (2026-12-05)

Requested by Jacob to raise confidence with a word list. `data/words_en.txt.gz` is SCOWL up to level 70, American and British (about 115,000 words, 320 KB, notice beside it), read once on first use by `wordlist.py`. `lost_letters.py` records, per page, pieces like "hil" in "hil s" that end in "l", are not words, and become a word with the lost "l" restored. `modules/lost_letter_repair.py` fixes them in English books ("the" 100 times or more), leaving names (mid-sentence capital 3 or more times), headings and text split across tags alone. Switch: `lost_letter_repair`, on by default.

Checks: made-up cases including ones that must not change; all example EPUBs through the module alone (only BrokenSentences changes, 65 fixes, nothing but spaces and "l" differ, second run finds nothing). "pol s" (2) and "bil s" (1) are left because "pol" and "bil" are in the word list.

Open: the same books also lose an "l" in other places ("al owed", "smal  holes", "col iding"), not yet surveyed.

### Changed: Lost Letter Repair handles a badly damaged book (2026-12-05)

Requested by Jacob. BrokenSentences has no "ll" at all: every one became "l " ("fol owed", "smal  smile", "I'l  be"). A book counts as damaged when it has at least 1,000 words, at most 0.2% of them hold "ll" and at least 20 non-words would become words with an "l" put back. In such a book `lost_letters.damaged_fix` repairs: a piece followed by two or more spaces, "'l" contractions, a piece joined to the lowercase letters after it, a stray space before punctuation, and a non-word followed by one space. Other books keep the narrow "word s" rule.

Checks: made-up cases; all example EPUBs through the module (only BrokenSentences is damaged or changed; only spaces and "l" differ); full repair twice, 2,087 "ll" present afterwards and unchanged by the second run.

Left alone: names not in the word list ("Lowel", "Mackal") and a few dozen cases with a single space and nothing to prove them ("al right").

### Changed: Lost Letter Repair made safer for damaged books (2026-12-05)

Jacob asked whether it could break correct words. Test: every "ll" in 20 healthy example books was turned into "l ", repaired, and compared with the original. The first damaged-book rules left over 2,000 new faults. Removed the rule for a non-word followed by one space, and added guards for capitalized pieces, dialect ("li'l") and French "il". With the final rules, of 106,342 damaged places 97,749 were restored, 8,593 were left damaged and about 24 new faults appeared (mostly the names "Cal" and "Del", "pil . . .", French, and spacing before an ellipsis). No healthy book was flagged as damaged. This replaces the "non-word followed by one space" rule described above.
