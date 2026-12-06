import tempfile
import urllib.error
import urllib.request
import posixpath
from pathlib import Path, PurePosixPath

from rich.console import Console

from ebook_fix.parser import EPUBParser
from ebook_fix.writer import EPUBWriter
from ebook_fix.config import Config
from ebook_fix.report import print_header
from ebook_fix.validation import validate_epub
from ebook_fix.container_repair import attempt_repair
from ebook_fix.analyzer import EPUBAnalyzer
from ebook_fix.analysis_store import AnalysisStore
from ebook_fix.garbled_text import garbled_text_for
from ebook_fix.dirty_check import DirtyTracker
from metadata import review
from metadata import calibre_write
from metadata import calibredb_write
from ebook_fix.serialize import save_report
from ebook_fix.class_map import (
    build_class_profiles,
    class_profiles_for,
    format_class_map,
    write_mapping_file,
    MAPPABLE_ROLES,
    DEFAULT_ROLE_NAMES,
)
from ebook_fix.structure import (
    analyze_structure, analyze_case3_structure, format_structure_report,
    iter_chapter_nodes, SplitConfidence,
)
from ebook_fix.split_fragments import merge_leading_fragments
from ebook_fix.splitter import apply_split, SplitMarker, SplitError, marker_number
from ebook_fix.crossref import find_links_into, rewrite_links, find_ncx_links_into, rewrite_ncx_links, generate_missing_ncx_entries, add_absorbed_chapter_entries, ANCHOR_TAG
from ebook_fix.case3_map import write_case3_boundaries_file, load_case3_boundaries_file, Case3MappingError
from ebook_fix.modules.epub3_upgrade import EPUB3UpgradeRepair
from ebook_fix.modules.paragraph import ParagraphRepair
from ebook_fix.modules.linebreak_repair import LineBreakRepair
from ebook_fix.modules.chapter_markup import ChapterMarkupRepair
from ebook_fix.modules.chapter_title_cleanup import ChapterTitleCleanupRepair
from ebook_fix.modules.dead_link_repair import DeadLinkRepair
from ebook_fix.modules.toc_cleanup import TocCleanupRepair
from ebook_fix.toc_refresh import refresh_book_toc
from ebook_fix.modules.toc_generation import TocGenerationRepair
from ebook_fix.modules.images import ImageRepair
from ebook_fix.modules.cover_repair import CoverRepair
from ebook_fix.modules.running_title_repair import RunningTitleRepair
from ebook_fix.modules.metadata_repair import MetadataSyncRepair
from ebook_fix.modules.identifier_repair import IdentifierStandardizeRepair
from ebook_fix.modules.author_initials_repair import AuthorInitialsRepair
from ebook_fix.modules.title_cleanup_repair import TitleCleanupRepair
from ebook_fix.modules.whitespace import WhitespaceRepair
from ebook_fix.modules.class_standardize import ClassStandardizeRepair, ClassMappingEntry, load_mapping_file, MappingError
from ebook_fix.modules.color_strip import ColorStripRepair
from ebook_fix.modules.font_strip import FontStripRepair
from ebook_fix.modules.gutenberg_repair import GutenbergRepair
from ebook_fix.modules.extra_content_removal import ExtraContentRemoval, survey as extra_content_survey
from ebook_fix.modules.ellipsis_repair import EllipsisRepair
from ebook_fix.ellipsis import normalize_ellipsis_text
from ebook_fix.modules.scene_break_repair import SceneBreakRepair
from ebook_fix.modules.scene_opener_repair import SceneOpenerRepair
from ebook_fix.modules.scene_marker_repair import SceneMarkerRepair
from ebook_fix.modules.body_variant_repair import BodyVariantRepair
from ebook_fix.modules.line_height_repair import LineHeightRepair
from ebook_fix.modules.reader_settings_repair import ReaderSettingsRepair
from ebook_fix.modules.span_cleanup_repair import SpanCleanupRepair
from ebook_fix.modules.bold_text_repair import BoldTextRepair
from ebook_fix.modules.class_cleanup_repair import ClassCleanupRepair
from ebook_fix.modules.unused_css_repair import UnusedCssRepair
from ebook_fix.modules.div_paragraph_repair import DivParagraphRepair
from ebook_fix.modules.blockquote_paragraph_repair import BlockquoteParagraphRepair
from ebook_fix.modules.opening_quote_repair import OpeningQuoteRepair
from ebook_fix.modules.contents_page_expand import ContentsPageExpand
from ebook_fix.modules.quote_style_repair import QuoteStyleRepair
from ebook_fix.modules.page_title_repair import PageTitleRepair
from ebook_fix.modules.stylesheet_dedupe_repair import EmbeddedStylesheetRepair
from ebook_fix.modules.junk_file_repair import JunkFileRepair
from ebook_fix.modules.hyphen_leftover_repair import HyphenLeftoverRepair
from ebook_fix.modules.lost_letter_repair import LostLetterRepair
from ebook_fix.modules.recurring_name_repair import RecurringNameRepair
from ebook_fix.modules.glued_word_repair import GluedWordRepair
from ebook_fix.modules.paragraph_spacing_repair import ParagraphSpacingRepair
from ebook_fix.modules.paragraph_indent_repair import ParagraphIndentRepair
from ebook_fix.modules.header_spacing_repair import HeaderSpacingRepair
from ebook_fix.modules.text_size_repair import TextSizeRepair
from ebook_fix.modules.extra_page_break_repair import ExtraPageBreakRepair
from ebook_fix.modules.apostrophe_repair import ApostropheRepair, resolve_target_apostrophe_char
from ebook_fix.apostrophes import normalize_apostrophes_text
from ebook_fix import series as series_metadata
from ebook_fix import cover as cover_module

# Repair modules that assume ordinary reflowable prose -- chapters,
# paragraphs, running titles, scene breaks, hardcoded color,
# embedded body-text fonts. All of those are either meaningless or
# actively dangerous against a fixed-layout (pre-paginated) page:
# there's no "chapter" for Chapter Markup/TOC Generation to find,
# Paragraph Repair's span cleanup is exactly how you'd break a page
# where every span is a deliberately, absolutely positioned text box,
# and a comic/picture-book's exact color and embedded font are almost
# always the deliberate point rather than a conversion-tool artifact.
# See ebook_fix.layout's module docstring and
# Engine._apply_fixed_layout_guard() below for where this is used --
# only ever on a confirmed (spec-declared), never a heuristic-only,
# finding.
FIXED_LAYOUT_RISKY_MODULE_TYPES = (
    ColorStripRepair,
    FontStripRepair,
    ParagraphRepair,
    LineBreakRepair,
    ChapterMarkupRepair,
    ChapterTitleCleanupRepair,
    TocCleanupRepair,
    DeadLinkRepair,
    TocGenerationRepair,
    HeaderSpacingRepair,
    SceneBreakRepair,
    SceneOpenerRepair,
    SceneMarkerRepair,
    BodyVariantRepair,
    LineHeightRepair,
    ReaderSettingsRepair,
    ClassCleanupRepair,
    SpanCleanupRepair,
    BoldTextRepair,
    UnusedCssRepair,
    DivParagraphRepair,
    BlockquoteParagraphRepair,
    OpeningQuoteRepair,
    ContentsPageExpand,
    ParagraphSpacingRepair,
    ParagraphIndentRepair,
    TextSizeRepair,
    ExtraPageBreakRepair,
    RunningTitleRepair,
    EmbeddedStylesheetRepair,
    LostLetterRepair,
    HyphenLeftoverRepair,
    RecurringNameRepair,
    GluedWordRepair,
    # A comic or picture book can repeat the same page picture on purpose,
    # so identical pictures are never merged on a fixed-layout book.
    JunkFileRepair,
)

console = Console()


class _AutoClassStandardize:
    """Auto-fix's class mapping, rebuilt from each pass's own fresh analysis
    (see RepairEngine.auto_fix). Reports under the same name as
    ClassStandardizeRepair so its results merge into one report."""

    name = ClassStandardizeRepair.name

    def __init__(self, engine):
        self._engine = engine

    def repair(self, book, analysis=None):
        if analysis is None:
            return None
        profiles = class_profiles_for(book, analysis)
        entries = self._engine._build_auto_class_mapping(profiles)
        if not entries:
            return None
        return ClassStandardizeRepair(entries).repair(book, analysis)



# Fresh findings inside one pass (see Engine._run_repair_passes).
#
# A repair reads the analysis made before the pass began, so work that an
# earlier repair in the same pass created waits for the next pass. These
# three read per-text findings. When something has already changed the book
# this pass, their own findings are worked out again from the current text
# just before they run (one check, not the whole analysis). The next pass
# runs only the repairs the dirty check cannot skip (see ebook_fix.dirty_check).
_REFRESH_BEFORE = {
    "Ellipsis Normalizer": "ellipsis",
    "Apostrophe Repair": "apostrophes",
    "Whitespace Normalizer": "whitespace",
}


class Engine:
    def __init__(self, verbose=False, config=None, auto_repair_container=True):
        self.verbose = verbose
        self.config = config or Config()
        self.auto_repair_container = auto_repair_container
        # Optional function that receives a short plain-English line as each
        # repair starts (the GUI shows it so a long run does not look frozen).
        self.progress = None
        self.modules = self._build_modules()

    def _build_modules(self):
        modules = []
        # Runs early, before every content-editing module below, so
        # those don't waste effort processing text that's about to be
        # deleted anyway.
        if getattr(self.config, "gutenberg_repair", None) and getattr(self.config.gutenberg_repair, "enabled", True):
            modules.append(GutenbergRepair(self.config.gutenberg_repair))
        # Whole pages that are not part of the book (ads and, if switched
        # on, newsletter, teaser and similar pages). Right after Gutenberg
        # for the same reason: the content-editing modules below should
        # not spend effort on pages that are about to be removed. Acts on
        # the first pass only; see modules/extra_content_removal.py.
        if getattr(self.config, "extra_content_removal", None) and getattr(self.config.extra_content_removal, "enabled", True):
            modules.append(ExtraContentRemoval(self.config.extra_content_removal))
        # Runs right after Gutenberg Boilerplate Removal, for the same
        # reason that one runs first: this deletes a chapter's leading
        # running-title heading, so it should happen before anything
        # text-level below wastes effort on content that's about to be
        # removed. Reads chapters.py's already-confirmed chapter
        # markers (via analysis.chapters), so it needs nothing from any
        # module before it in this list.
        if getattr(self.config, "running_title_repair", None) and getattr(self.config.running_title_repair, "enabled", True):
            modules.append(RunningTitleRepair(self.config.running_title_repair))
        # Div Paragraphs goes first among the paragraph repairs: a book that
        # writes its paragraphs as div tags becomes a book of p tags, so
        # Stray Line Break Removal, Paragraph Repair and every style repair
        # after it can see the paragraphs.
        if getattr(self.config, "div_paragraph_repair", None) and getattr(self.config.div_paragraph_repair, "enabled", True):
            modules.append(DivParagraphRepair(self.config.div_paragraph_repair))
        # Right after Div Paragraphs, for the same reason: the last paragraph
        # of a chapter that a conversion wrote as a blockquote becomes a normal
        # paragraph before Paragraph Repair and the style repairs look at it.
        if getattr(self.config, "blockquote_paragraph_repair", None) and getattr(self.config.blockquote_paragraph_repair, "enabled", True):
            modules.append(BlockquoteParagraphRepair(self.config.blockquote_paragraph_repair))
        # Stray Line Break Removal goes right before Paragraph Repair:
        # a paragraph that starts with a stray <br/> would otherwise get
        # merged into the one before it and strand the break mid-sentence.
        if getattr(self.config, "linebreak_repair", None) and getattr(self.config.linebreak_repair, "enabled", True):
            modules.append(LineBreakRepair(self.config.linebreak_repair))
        if getattr(self.config, "paragraph_repair", None) and getattr(self.config.paragraph_repair, "enabled", True):
            modules.append(ParagraphRepair(self.config.paragraph_repair))
        if getattr(self.config, "chapter_markup", None) and getattr(self.config.chapter_markup, "enabled", True):
            modules.append(ChapterMarkupRepair(self.config.chapter_markup))
        # Runs right after Chapter Markup and before EPUB 3 Upgrade: the
        # nav document that module generates is built from the contents
        # list this one corrects (false chapters removed, title hyphen
        # spacing made consistent).
        if getattr(self.config, "chapter_title_cleanup", None) and getattr(self.config.chapter_title_cleanup, "enabled", True):
            modules.append(ChapterTitleCleanupRepair(self.config.chapter_title_cleanup))
        # Runs right after Chapter Title Cleanup and before EPUB 3
        # Upgrade, for the same reason: the nav document that module
        # generates is built from the contents list, so empty pages and
        # blank or duplicate entries need to be dealt with first.
        if getattr(self.config, "toc_cleanup", None) and getattr(self.config.toc_cleanup, "enabled", True):
            modules.append(TocCleanupRepair(self.config.toc_cleanup))
        # Right after TOC Cleanup, so the contents list it matches link
        # text against is already tidy. Only touches <a> tags in the
        # chapter text, so it is skipped on fixed-layout books with the
        # other markup repairs (an empty link can be a clickable region).
        if getattr(self.config, "dead_link_repair", None) and getattr(self.config.dead_link_repair, "enabled", True):
            modules.append(DeadLinkRepair(self.config.dead_link_repair))
        # Runs after Gutenberg/Paragraph/Chapter Markup rather than
        # first, even though it used to run first: this module's own
        # nav-document generation (see modules/epub3_upgrade.py) reuses
        # the same ebook_fix.toc_generate builder Chapter Markup's
        # wrapper ids feed into, and needs those ids to already exist
        # to reuse them instead of assigning a second, redundant id
        # right next to them. Nothing else in the pipeline reads
        # book.version or depends on the manifest/OPF already being at
        # EPUB3 before this point, so nothing else is affected by the
        # later position.
        if getattr(self.config, "epub3_upgrade", None) and getattr(self.config.epub3_upgrade, "enabled", True):
            modules.append(EPUB3UpgradeRepair(self.config.epub3_upgrade))
        # Runs right after Chapter Markup so it can reuse the id
        # Chapter Markup already assigned to each confirmed chapter's
        # wrapper div, and after EPUB3 Upgrade so book.version/
        # book.nav_item already reflect whatever that module did this
        # pass -- see modules/toc_generation.py's module docstring.
        if getattr(self.config, "toc_generation", None) and getattr(self.config.toc_generation, "enabled", True):
            modules.append(TocGenerationRepair(self.config.toc_generation))
        # After TOC Generation, so the table of contents is final: adds the
        # entries the book's own contents page is missing.
        if getattr(self.config, "contents_page_expand", None) and getattr(self.config.contents_page_expand, "enabled", True):
            modules.append(ContentsPageExpand(self.config.contents_page_expand))
        # Right after Chapter Markup (it relies on the chapter headers
        # that module marks): keeps 2 to 5 visible blank lines between
        # each chapter header and its first paragraph. Skipped on
        # fixed-layout books like the other markup repairs.
        if getattr(self.config, "header_spacing_repair", None) and getattr(self.config.header_spacing_repair, "enabled", True):
            modules.append(HeaderSpacingRepair(self.config.header_spacing_repair))
        # Runs right after Chapter Markup, before anything text-level:
        # this only ever touches <hr> elements (never text/tail nodes),
        # and its classification depends on chapter boundary awareness
        # the same way Chapter Markup's own placement does.
        if getattr(self.config, "scene_break_repair", None) and getattr(self.config.scene_break_repair, "enabled", True):
            modules.append(SceneBreakRepair(self.config.scene_break_repair))
        # Right after Scene Break Normalizer: it adds a "* * *" before a
        # scene change that has no marker (an opening in capitals), so
        # it needs any existing marker or rule already normalized, and
        # any chapter boundary already marked, to know what counts as
        # unmarked. Skipped on fixed-layout books like the other markup
        # repairs.
        if getattr(self.config, "scene_opener_repair", None) and getattr(self.config.scene_opener_repair, "enabled", True):
            modules.append(SceneOpenerRepair(self.config.scene_opener_repair))
        # After every module that makes or converts a scene break: turns text
        # ornaments ("# # #") into "* * *" and gives all markers space above
        # and below. Skipped on fixed-layout books like the other markup repairs.
        if getattr(self.config, "scene_marker_repair", None) and getattr(self.config.scene_marker_repair, "enabled", True):
            modules.append(SceneMarkerRepair(self.config.scene_marker_repair))
        # Before Paragraph Spacing, so a stray copy of the body class (a
        # different line height) is switched back before gaps are judged.
        if getattr(self.config, "body_variant_repair", None) and getattr(self.config.body_variant_repair, "enabled", True):
            reader_on = bool(getattr(getattr(self.config, "reader_settings_repair", None), "enabled", True))
            modules.append(BodyVariantRepair(self.config.body_variant_repair, reader_settings=reader_on))
        # Stylesheet-only: removes the gap between body paragraphs that are
        # also indented. Skipped on fixed-layout books like the other
        # markup and style repairs.
        if getattr(self.config, "paragraph_spacing_repair", None) and getattr(self.config.paragraph_spacing_repair, "enabled", True):
            modules.append(ParagraphSpacingRepair(self.config.paragraph_spacing_repair))
        # Style-only: drops a tight fixed line height from body text so the
        # reader's own spacing applies. After the repairs that compare or move
        # paragraph classes, so they still see the original line heights.
        if getattr(self.config, "line_height_repair", None) and getattr(self.config.line_height_repair, "enabled", True):
            modules.append(LineHeightRepair(self.config.line_height_repair))
        # Last of the style repairs: removes what the reading app has a
        # setting for (indent, paragraph gap, justification, page margins,
        # hyphenation) from the body text and the page. Skipped on
        # fixed-layout books, where those values are the layout.
        if getattr(self.config, "reader_settings_repair", None) and getattr(self.config.reader_settings_repair, "enabled", True):
            modules.append(ReaderSettingsRepair(self.config.reader_settings_repair))
        # Stylesheet-only, the other half of Paragraph Spacing: adds an indent
        # when a book has neither an indent nor a gap. The two never act on
        # the same book (one needs an indent present, the other absent).
        # Skipped on fixed-layout books like the other style repairs.
        if getattr(self.config, "paragraph_indent_repair", None) and getattr(self.config.paragraph_indent_repair, "enabled", True):
            modules.append(ParagraphIndentRepair(self.config.paragraph_indent_repair))
        # Stylesheet-only: makes the text size independent of the page body
        # size (reading apps that ignore it otherwise show huge text).
        # Skipped on fixed-layout books like the other style repairs.
        if getattr(self.config, "text_size_repair", None) and getattr(self.config.text_size_repair, "enabled", True):
            modules.append(TextSizeRepair(self.config.text_size_repair))
        # After Chapter Markup, Header Spacing and the paragraph repairs: drops
        # a forced page break that only adds an empty page before a chapter.
        # Skipped on fixed-layout books like the other markup repairs.
        if getattr(self.config, "extra_page_break_repair", None) and getattr(self.config.extra_page_break_repair, "enabled", True):
            modules.append(ExtraPageBreakRepair(self.config.extra_page_break_repair))
        if getattr(self.config, "image_repair", None) and getattr(self.config.image_repair, "enabled", True):
            modules.append(ImageRepair(self.config.image_repair))
        # Runs right after Image Repair, the other module that deals
        # with images -- but is otherwise independent of ordering
        # relative to everything else here; it only ever touches the
        # OPF's cover declarations/manifest href and, when renaming,
        # the specific <img>/<image> element(s) that display the old
        # filename, never general chapter text.
        if getattr(self.config, "cover_repair", None) and getattr(self.config.cover_repair, "enabled", True):
            modules.append(CoverRepair(self.config.cover_repair))
        # Runs alongside Cover Repair in this "independent of ordering"
        # cluster -- only ever touches a `color` declaration/attribute,
        # never general chapter text, and only the confident bucket
        # ebook_fix.color's analysis identifies (confirmed body-text
        # class, <body> itself, or inline color directly on a
        # main-narrative paragraph); everything else is reported, not
        # touched -- see ebook_fix.color's module docstring. Used to be
        # auto-fix-only, back when it stripped color unconditionally
        # and was too broad to run unattended in the regular repair
        # path; now that it's confidence-gated the same way every
        # other module here is, it belongs in the normal pipeline too.
        if getattr(self.config, "color_repair", None) and getattr(self.config.color_repair, "enabled", True):
            modules.append(ColorStripRepair(self.config.color_repair))
        # Runs right after Color Strip, the other module dealing in
        # confidence-gated CSS-level cosmetics -- only ever touches a
        # `font-family` declaration/@font-face rule/embedded font file,
        # never general chapter text, and only the confident bucket
        # ebook_fix.fonts's analysis identifies (confirmed body-text
        # class, <body> itself, or inline font-family directly on a
        # main-narrative paragraph); everything else is reported, not
        # touched -- see ebook_fix.fonts's module docstring.
        if getattr(self.config, "font_repair", None) and getattr(self.config.font_repair, "enabled", True):
            modules.append(FontStripRepair(self.config.font_repair))
        # Runs after every stylesheet repair above, so each of them has
        # already had its turn on the page-by-page copies of the rules; this
        # then moves the copies that are identical into one shared file.
        # Skipped on fixed-layout books like the other style repairs.
        if getattr(self.config, "stylesheet_dedupe_repair", None) and getattr(self.config.stylesheet_dedupe_repair, "enabled", True):
            modules.append(EmbeddedStylesheetRepair(self.config.stylesheet_dedupe_repair))
        # Takes the bold off a book that a conversion made bold from cover to
        # cover. Runs before Class Cleanup and Span Cleanup so the wrappers
        # it leaves behind are tidied in the same pass.
        # Skipped on fixed-layout books like the other style repairs.
        if getattr(self.config, "bold_text_repair", None) and getattr(self.config.bold_text_repair, "enabled", True):
            modules.append(BoldTextRepair(self.config.bold_text_repair))
        # Class names nothing styles any more, dropped just before Span Cleanup
        # so spans that lose their class are unwrapped in the same pass.
        if getattr(self.config, "class_cleanup_repair", None) and getattr(self.config.class_cleanup_repair, "enabled", True):
            modules.append(ClassCleanupRepair(self.config.class_cleanup_repair))
        # After every style repair (Reader Settings, Color Strip, Font Strip):
        # unwraps spans left with nothing to do once the styles are gone.
        if getattr(self.config, "span_cleanup_repair", None) and getattr(self.config.span_cleanup_repair, "enabled", True):
            modules.append(SpanCleanupRepair(self.config.span_cleanup_repair))
        # After the stylesheet consolidation and the class cleanups, so the
        # list of classes the pages use is final: drops rules nothing uses.
        if getattr(self.config, "unused_css_repair", None) and getattr(self.config.unused_css_repair, "enabled", True):
            modules.append(UnusedCssRepair(self.config.unused_css_repair))
        # Runs after Cover Repair and Image Repair, so the cover is already
        # declared and renamed and the pictures are already checked, before
        # an identical copy of one is removed. Only touches files, never
        # chapter text, so it runs on fixed-layout books too.
        if getattr(self.config, "junk_file_repair", None) and getattr(self.config.junk_file_repair, "enabled", True):
            modules.append(JunkFileRepair(self.config.junk_file_repair))
        # Puts back a lost "l" ("hil s" to "hills"). It goes before the
        # other word repairs so they count the repaired words.
        if getattr(self.config, "lost_letter_repair", None) and getattr(self.config.lost_letter_repair, "enabled", True):
            modules.append(LostLetterRepair(self.config.lost_letter_repair))
        # Joins a leftover line-break hyphen inside a word. It only acts on
        # what the whole book backs up, so it goes before the other
        # text-level repairs and after anything that reshapes paragraphs.
        # Skipped on fixed-layout books like the other prose repairs.
        if getattr(self.config, "hyphen_leftover_repair", None) and getattr(self.config.hyphen_leftover_repair, "enabled", True):
            modules.append(HyphenLeftoverRepair(self.config.hyphen_leftover_repair))
        # Replaces a name a bad scan spelled wrongly in a few places ("Readier"
        # for "Reacher") when the book itself backs up the right spelling. It
        # reads the book's own counts of how each name is written, so it goes
        # right after the other whole-book text repair above. Skipped on
        # fixed-layout books like the other prose repairs.
        if getattr(self.config, "recurring_name_repair", None) and getattr(self.config.recurring_name_repair, "enabled", True):
            modules.append(RecurringNameRepair(self.config.recurring_name_repair))
        # Puts the space back in words a bad scan ran together ("thedoor"),
        # judged from the book's own counts like the name repair above.
        if getattr(self.config, "glued_word_repair", None) and getattr(self.config.glued_word_repair, "enabled", True):
            modules.append(GluedWordRepair(self.config.glued_word_repair))
        # Runs before Whitespace Normalizer: both modules can end up
        # wanting to touch the very same text/tail node (an ellipsis
        # sitting in a paragraph that also has, say, doubled internal
        # whitespace). Each repair module's repair() recomputes fresh
        # against the node's CURRENT text/tail rather than trusting
        # its own analysis-time snapshot once that snapshot goes stale
        # -- see the "source_text = issue.before if current_val ==
        # issue.before else current_val" pattern in ellipsis_repair.py,
        # apostrophe_repair.py, and modules/whitespace.py -- so this
        # order no longer decides which module "wins" an issue both
        # modules already flagged on the same node. Ellipsis still
        # runs first on principle (an unwanted "..." is a content
        # issue, not just formatting), but it's no longer load-bearing
        # for that specific collision.
        #
        # This does NOT make one repair pass fully idempotent, though:
        # Paragraph Repair merging two paragraphs can leave a brand
        # new trailing-space pattern at the join that never existed as
        # its own text/tail slot for the single upfront analysis pass
        # to have found in the first place -- there's no stale issue
        # to recompute against, because there was no issue there yet.
        # Re-running repair on the output still mops those up, same as
        # always.
        if getattr(self.config, "ellipsis_repair", None) and getattr(self.config.ellipsis_repair, "enabled", True):
            modules.append(EllipsisRepair(self.config.ellipsis_repair))
        # Same reasoning as Ellipsis just above -- order between the
        # two isn't load-bearing either, in practice they rarely
        # overlap (a missing apostrophe needs a bare single-space gap
        # between two whitelisted words, an ellipsis artifact needs
        # periods).
        if getattr(self.config, "apostrophe_repair", None) and getattr(self.config.apostrophe_repair, "enabled", True):
            modules.append(ApostropheRepair(self.config.apostrophe_repair))
        # After Apostrophe Repair (which may add a straight apostrophe) and
        # before Whitespace: makes stray straight quotes match a curly book.
        if getattr(self.config, "quote_style_repair", None) and getattr(self.config.quote_style_repair, "enabled", True):
            modules.append(QuoteStyleRepair(self.config.quote_style_repair))
        # After Quote Style (curly quotes settled) and Chapter Markup (the
        # chapter headings are marked): restores a dropped opening quote on a
        # chapter's first paragraph.
        if getattr(self.config, "opening_quote_repair", None) and getattr(self.config.opening_quote_repair, "enabled", True):
            modules.append(OpeningQuoteRepair(self.config.opening_quote_repair))
        # Only the <title> in each page's head; runs after the chapter
        # headings are settled so the first heading is the final one.
        if getattr(self.config, "page_title_repair", None) and getattr(self.config.page_title_repair, "enabled", True):
            modules.append(PageTitleRepair(self.config.page_title_repair))
        if getattr(self.config, "whitespace_repair", None) and getattr(self.config.whitespace_repair, "enabled", True):
            modules.append(WhitespaceRepair(self.config.whitespace_repair))
        # Runs just before Metadata Sync and, like it, touches only OPF
        # metadata (title and author), never chapter text. Needs no
        # second source: the title is only changed when it starts or
        # ends with the book's own author -- see
        # modules/title_cleanup_repair.py.
        if getattr(self.config, "title_cleanup", None) and getattr(self.config.title_cleanup, "enabled", True):
            modules.append(TitleCleanupRepair(self.config.title_cleanup))
        # Runs last: only ever touches OPF metadata fields (title,
        # author, etc.), completely independent of every chapter-text
        # module above. Only acts on a Calibre-managed book, and only
        # writes a value metadata.merge has already confirmed is safe
        # -- see modules/metadata_repair.py.
        if getattr(self.config, "metadata_repair", None) and getattr(self.config.metadata_repair, "enabled", True):
            modules.append(MetadataSyncRepair(self.config.metadata_repair))
        # Runs alongside Metadata Sync, same "OPF metadata only,
        # independent of chapter text" reasoning -- but doesn't need
        # the calibre_managed gate that one does, since a scheme's own
        # regex is the confidence check here, not a second source.
        if getattr(self.config, "identifier_repair", None) and getattr(self.config.identifier_repair, "enabled", True):
            modules.append(IdentifierStandardizeRepair(self.config.identifier_repair))
        # Same "no second source needed" reasoning as Identifier
        # Standardize -- an all-caps initials-shaped token is
        # unambiguous on its own, so this runs on every book too.
        if getattr(self.config, "author_initials", None) and getattr(self.config.author_initials, "enabled", True):
            modules.append(AuthorInitialsRepair(self.config.author_initials))
        return modules

    def _apply_fixed_layout_guard(self, modules, analysis_report, treat_as_fixed_layout=False):
        """Drop the FIXED_LAYOUT_RISKY_MODULE_TYPES modules from
        `modules` if analysis_report.layout confirms this book (or an
        individual page in it) is fixed-layout -- see
        ebook_fix.layout's module docstring. Never mutates `modules`
        in place; returns (filtered_modules, skipped_names).

        Only ever fires on layout.confirmed_fixed_layout (an
        unambiguous, spec-level rendition:layout declaration) unless
        the caller explicitly passes treat_as_fixed_layout=True, which
        also promotes any heuristic-only layout.possible_chapters
        finding to a gating trigger for this run -- the
        --treat-as-fixed-layout CLI flag on repair/auto-fix, for a
        person who's looked at the "[Possible Fixed-Layout]" section
        of analyze output and confirmed by eye that it really is one.

        Returns the original `modules` list, and an empty skip list,
        untouched if fixed_layout_guard.enabled is False, if nothing
        triggered, or if this analysis has no .layout at all (a very
        old cached analysis, for instance)."""
        guard_cfg = getattr(self.config, "fixed_layout_guard", None)
        if guard_cfg is not None and not getattr(guard_cfg, "enabled", True):
            return modules, []

        layout = getattr(analysis_report, "layout", None)
        if layout is None:
            return modules, []

        triggered = bool(getattr(layout, "confirmed_fixed_layout", False))
        if treat_as_fixed_layout and getattr(layout, "possible_chapters", None):
            triggered = True

        if not triggered:
            return modules, []

        kept = []
        skipped = []
        for m in modules:
            if isinstance(m, FIXED_LAYOUT_RISKY_MODULE_TYPES):
                skipped.append(type(m).__name__)
            else:
                kept.append(m)
        return kept, skipped

    def _cover_status_line(self, cover):
        """One-line summary of ebook_fix.cover's findings for the
        [File Contents] overview -- the [Cover Image] findings section
        further down covers the detail when something's actually
        wrong."""
        if not cover.declared:
            return "not declared"
        if not cover.exists_in_archive:
            return f"declared ({cover.resolved_href}) but MISSING from the EPUB"
        if not cover.is_image_media_type:
            return f"declared ({cover.resolved_href}) but media-type isn't an image"
        if cover.mismatched_declarations:
            return f"declared, but meta/properties tags disagree ({cover.resolved_href} used)"
        method = "properties=\"cover-image\"" if cover.properties_item is not None else "<meta name=\"cover\">"
        return f"{cover.resolved_href} (via {method})"

    def log(self, message):
        console.print(message)

    def header(self, text):
        print_header(text)

    def _check_output_path(self, output: Path, overwrite: bool) -> bool:
        """Refuses to write over an existing file unless `overwrite`
        is set -- same posture cli.py's init-config already uses for
        its own -o/--output. Reports and returns False rather than
        raising, matching how the rest of this class communicates
        problems to the person running it."""
        output = Path(output)
        if output.exists() and not overwrite:
            self.log(
                f"ERROR: '{output}' already exists. Pass --overwrite to "
                f"replace it, or choose a different --output path."
            )
            return False
        return True

    def _resolve_source(self, epub):
        """
        Run the integrity check first. If it passes, use the file as-is.
        If it fails, try a conservative automatic repair of the ZIP/EPUB
        container and, if that succeeds, continue using a repaired copy.

        Returns (source_path, temp_path). `source_path` is None if the
        file can't be used at all. `temp_path` is set (and should be
        cleaned up by the caller) only when a repaired temp copy was
        created.
        """
        result = validate_epub(epub)
        if result.valid:
            return Path(epub), None

        result.print()

        if not self.auto_repair_container:
            self.log("\nAborting: file failed the integrity check above.")
            return None, None

        self.log("\nAttempting an automatic repair of the file's structure...")
        repair = attempt_repair(epub)
        repair.print()

        if not repair.repaired:
            self.log("\nAborting: file failed the integrity check and couldn't be repaired.")
            return None, None

        tmp = tempfile.NamedTemporaryFile(suffix=".epub", delete=False)
        try:
            tmp.write(repair.data)
        finally:
            tmp.close()
        temp_path = Path(tmp.name)
        self.log("")
        return temp_path, temp_path

    def analyze(self, epub, details=False):
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            # Integrated EPUBAnalyzer structural scan
            self.log("Analyzing book structure...")
            analyzer = EPUBAnalyzer()
            analysis_report = analyzer.analyze(book)

            cache_file = save_report(analysis_report, epub)
            self.log(f"Saved analysis cache: {cache_file}")
            self.log("")

            s = analysis_report.summary
            ch_summary = analysis_report.chapters
            t = analysis_report.typography
            css = analysis_report.css
            fm = analysis_report.frontmatter

            # ==========================================
            # 1. ANALYSIS & OVERVIEW (Top Section)
            # ==========================================

            self.header("[Book Metadata]")
            calibre_ctx = analysis_report.calibre_context
            if calibre_ctx.is_calibre_managed:
                id_part = f"id {calibre_ctx.book_id}, " if calibre_ctx.book_id is not None else ""
                self.log(f"Library: Calibre-managed ({id_part}root: {calibre_ctx.library_root})")
            else:
                self.log("Library: standalone EPUB (no Calibre library detected)")

            merged = analysis_report.merged_core_fields

            def _field_line(label, mf):
                if mf.mismatch:
                    line = f"{label}: {mf.epub_value} (EPUB) / {mf.calibre_value} (metadata.opf) -- MISMATCH"
                    if mf.note:
                        line += f"  [{mf.note}]"
                    return line
                line = f"{label}: {mf.display_value or '(none found)'}"
                # A resolved/equivalent field's note (why "eng" and "en"
                # aren't a real mismatch, why a reversed author name was
                # standardized, why a title only differed cosmetically)
                # is only useful the first time or two, not on every
                # single run against a library that's already mostly
                # clean -- so it's held back behind --details, the same
                # convention used everywhere else in this project for
                # "more than the headline number." A genuine MISMATCH's
                # note (e.g. a likely subtitle) stays visible either way,
                # since that's the one still asking for a decision.
                if mf.note and details:
                    line += f"  [{mf.note}]"
                return line

            self.log(_field_line("Title", merged.title))
            self.log(_field_line("Author", merged.author))
            self.log(_field_line("Language", merged.language))
            self.log(_field_line("Publisher", merged.publisher))

            self.log(_field_line("Date", merged.date))
            self.log(_field_line("Rights", merged.rights))
            self.log(
                f"EPUB Version: {s.epub_version or 'unknown'}"
                + (
                    f" (will be upgraded to EPUB {s.epub_target_version})"
                    if s.epub_needs_upgrade else ""
                )
            )

            merged_ids = analysis_report.merged_identifiers
            if merged_ids.identifiers:
                # One flat "Identifiers:" section rather than a single
                # "Identifier:" headline plus a separate "Other
                # identifiers found:" list -- see the old metadata plan in git history,
                # "Identifiers display". UUID-scheme entries never get
                # grouped as conflicts (see merge.py's
                # _NEVER_CONFLICTING_SCHEMES) and print without a label,
                # just the value and which source it came from, since a
                # book routinely carries several genuinely different
                # UUIDs and that's normal, not something to resolve.
                id_conflicts = merged_ids.conflicts()
                conflict_ids = {id(i) for g in id_conflicts for i in g}
                printed_groups: set[int] = set()

                self.log("Identifiers:")
                for ident in merged_ids.identifiers:
                    if id(ident) in conflict_ids:
                        group = next(g for g in id_conflicts if ident in g)
                        group_key = id(group[0])
                        if group_key in printed_groups:
                            continue
                        printed_groups.add(group_key)
                        values = " / ".join(f"{i.normalized_value} ({'+'.join(i.sources)})" for i in group)
                        label = group[0].matched_scheme or "unrecognized"
                        self.log(f"  {label}: {values} -- MISMATCH")
                        continue

                    source_tag = "+".join(ident.sources)
                    if ident.matched_scheme == "uuid":
                        self.log(f"  {ident.normalized_value} ({source_tag})")
                    else:
                        label = ident.matched_scheme or "unrecognized"
                        self.log(f"  {label}: {ident.normalized_value}")
            else:
                self.log("Identifiers: (none found)")

            if merged.subjects_mismatch:
                self.log(f"Subjects/Genre (EPUB): {', '.join(merged.subjects_epub)}")
                self.log(f"Subjects/Genre (metadata.opf): {', '.join(merged.subjects_calibre)} -- MISMATCH")
            else:
                subjects = merged.subjects_calibre or merged.subjects_epub
                if subjects:
                    self.log(f"Subjects/Genre: {', '.join(subjects)}")

            if merged.description.mismatch:
                self.log(_field_line("Description", merged.description))
            elif merged.description.display_value:
                self.log(f"Description: {merged.description.display_value}")

            if merged.series.mismatch or merged.series_index.mismatch:
                epub_disp = merged.series.epub_value + (f" (Book {merged.series_index.epub_value})" if merged.series_index.epub_value else "")
                cal_disp = merged.series.calibre_value + (f" (Book {merged.series_index.calibre_value})" if merged.series_index.calibre_value else "")
                self.log(f"Series: {epub_disp or '(none)'} (EPUB) / {cal_disp or '(none)'} (metadata.opf) -- MISMATCH")
            elif merged.series.display_value:
                idx_display = merged.series_index.display_value
                if idx_display:
                    self.log(f"Series: {merged.series.display_value} (Book {idx_display})")
                else:
                    self.log(f"Series: {merged.series.display_value}")

            self.log("")
            self.header("[File Contents]")
            self.log(
                f"HTML/XHTML pages: {s.html_page_count}"
                f"\nSpine entries: {s.spine_entry_count}"
                f"\nTOC entries: {s.toc_entry_count}"
                + (f" (from {s.toc_source})" if s.toc_source else " (no NCX or nav document found)")
                + f"\nCSS files: {s.css_file_count}"
                f"\nImage files: {s.image_file_count}"
                f"\nFont files: {s.font_file_count}"
                f"\nAudio files: {s.audio_file_count}"
                f"\nVideo files: {s.video_file_count}"
                f"\nOther files: {s.other_file_count}"
                f"\nTotal word count: {s.total_word_count:,}"
                f"\nCover image: {self._cover_status_line(analysis_report.cover)}"
            )

            self.log("")
            self.header("[Book Structure Overview]")
            self.log(
                f"Total Paragraphs: {analysis_report.total_paragraphs}"
                f"\nTotal Images: {analysis_report.total_images}"
                f"\nTotal Links: {analysis_report.total_links}"
            )

            if ch_summary.parts:
                self.log(f"Divisions/Parts: {len(ch_summary.parts)}")
                if details:
                    for p in ch_summary.parts:
                        self.log(f"  • {p.text!r} - {p.href}")

            if ch_summary.best_sequence:
                seq = ch_summary.best_sequence
                files_spanned = len({c.href for c in seq.candidates})
                self.log(
                    f"Chapters Detected: {seq.length} ({seq.style.value}) "
                    f"across {files_spanned} file(s)"
                )
            elif any(getattr(c, "label_kind", "") == "titled" for c in ch_summary.confirmed_boundaries):
                titled = [c for c in ch_summary.confirmed_boundaries if getattr(c, "label_kind", "") == "titled"]
                self.log(
                    f"Chapters Detected: {len(titled)} (titled sections confirmed by the contents page) "
                    f"across {len({c.href for c in titled})} file(s)"
                )
            else:
                self.log("Chapters Detected: None (run `map-structure` to check for weaker, unlabeled candidates)")

            if fm.boundaries_confirmed:
                self.log(
                    f"Front Matter: {fm.front_matter_count} page(s) | "
                    f"Back Matter: {fm.back_matter_count} page(s) | "
                    f"Main Content: {fm.main_content_count} page(s)"
                )
                if details:
                    for entry in fm.chapters:
                        if entry.zone in ("front", "back"):
                            self.log(f"  • [{entry.zone}] {entry.href} - {entry.label} ({entry.confidence} confidence)")
            else:
                self.log("Front/Back Matter: not classified (no confirmed chapter sequence to anchor on)")

            self._log_extra_content(book, analysis_report, details)

            self.log("")
            self.header("[Typography Overview]")
            self.log(
                f"Quotes: {t.total_straight_double_quotes} straight double, {t.total_curly_double_quotes} curly double"
                f"\nApostrophes: {t.total_straight_apostrophes} straight apostrophe, {t.total_curly_apostrophes} curly apostrophe"
                f"\nDashes: {t.total_hyphen} hyphen, {t.total_en_dash} en dash, {t.total_em_dash} em dash, {t.total_double_hyphen} double-hyphen (--)"
                f"\nEllipsis: {t.total_unicode_ellipsis} unicode (…), {t.total_ascii_ellipsis} ascii (...)"
                f"\nSentence spacing: {t.total_single_space_after_sentence} single-space, {t.total_double_space_after_sentence} double-space"
                f"\nMissing apostrophes (contraction split by a space): {analysis_report.apostrophes.total_match_count}"
            )

            self.log("")
            self.header("[CSS Overview]")
            self.log(
                f"Stylesheets: {css.css_file_count} | Rules: {css.total_rules} | !important uses: {css.total_important}"
                f"\nDeclared classes: {css.declared_class_count} | Declared ids: {css.declared_id_count}"
                f"\nInline style attributes used in HTML: {css.inline_style_element_count}"
            )

            # Optional detailed structural breakdown output
            if details:
                self.log("")
                self.header("[Detailed Chapter Structure]")
                if ch_summary.best_sequence:
                    for c in ch_summary.best_sequence.candidates:
                        repeat_note = (
                            f" [repeated on {c.occurrence_count} pages]"
                            if c.occurrence_count > 1 else ""
                        )
                        self.log(f"  • #{c.number} - {c.href} <{c.tag}> {c.text!r} (score {c.score}){repeat_note}")

                for ch in analysis_report.chapter_reports:
                    title = ch.title or "Untitled Chapter"
                    thin_marker = " [THIN/EMPTY]" if ch.is_thin else ""
                    matter_marker = f" [{ch.matter_label}]" if ch.matter_zone in ("front", "back") else ""
                    self.log(f"\n[Chapter: {ch.href} - {title}]{thin_marker}{matter_marker}")
                    self.log(f"  • Paragraphs: {ch.paragraphs} | Images: {ch.images} | Links: {ch.links} | Words: {ch.word_count}")
                    self.log(f"  • Tables: {ch.tables} | Lists: {ch.lists}")
                    if ch.headings:
                        self.log(f"  • Headings: " + ", ".join(f"{h.upper()}: {cnt}" for h, cnt in ch.headings.items()))
                    if ch.css_classes:
                        top_classes = ", ".join(f".{cls} ({cnt})" for cls, cnt in ch.css_classes.most_common(5))
                        self.log(f"  • Top Classes: {top_classes}")

            # ==========================================
            # 2. ISSUES & FINDINGS (Bottom Section)
            # ==========================================

            self.log("")
            self.header("[Issues & Findings Summary]")

            # Structure Issues
            structural_issues = []
            if analysis_report.unexplained_thin_chapters:
                explained_count = len(analysis_report.thin_chapters) - len(analysis_report.unexplained_thin_chapters)
                explained_note = (
                    f" ({explained_count} more thin page(s) explained by front/back matter, not counted here)"
                    if explained_count else ""
                )
                structural_issues.append(
                    f"Thin/Empty Chapters: {len(analysis_report.unexplained_thin_chapters)}{explained_note}"
                )
            elif analysis_report.thin_chapters:
                structural_issues.append(
                    f"Thin/Empty Chapters: 0 unexplained "
                    f"({len(analysis_report.thin_chapters)} explained by front/back matter)"
                )

            heading_issue_count = sum(len(ch.heading_issues) for ch in analysis_report.chapters_with_heading_issues)
            if heading_issue_count:
                structural_issues.append(
                    f"Heading Hierarchy Issues: {heading_issue_count} across {len(analysis_report.chapters_with_heading_issues)} chapter(s)"
                )

            if structural_issues:
                self.log("\n[Structure]")
                for issue in structural_issues:
                    self.log(f"  • {issue}")
                
                if details:
                    if analysis_report.unexplained_thin_chapters:
                        self.log("    Thin chapters detail (unexplained):")
                        for ch in analysis_report.unexplained_thin_chapters:
                            self.log(f"      - {ch.href} ({ch.word_count} words)")
                    unexplained_hrefs = {ch.href for ch in analysis_report.unexplained_thin_chapters}
                    explained = [
                        ch for ch in analysis_report.thin_chapters
                        if ch.href not in unexplained_hrefs
                    ]
                    if explained:
                        self.log("    Thin chapters detail (explained by front/back matter):")
                        for ch in explained:
                            self.log(f"      - {ch.href} ({ch.word_count} words) - {ch.matter_label}")
                    if analysis_report.chapters_with_heading_issues:
                        self.log("    Heading issues detail:")
                        for ch in analysis_report.chapters_with_heading_issues:
                            for issue in ch.heading_issues:
                                self.log(f"      - {ch.href}: {issue}")

            # Table of Contents Issues
            toc = analysis_report.toc
            toc_issues = []
            if not toc.source:
                toc_issues.append("No table of contents (NCX or nav document) found in this book")
            if toc.broken_link_count:
                toc_issues.append(f"Broken TOC links: {toc.broken_link_count}")
            if toc.chapters_missing_from_toc:
                toc_issues.append(
                    f"Main-content chapters not referenced in TOC: {len(toc.chapters_missing_from_toc)}"
                )

            if toc_issues:
                self.log("\n[Table of Contents]")
                for issue in toc_issues:
                    self.log(f"  • {issue}")

                if details:
                    if toc.broken_links:
                        self.log("    Broken links detail:")
                        for link in toc.broken_links:
                            self.log(f"      - {link.label!r} -> {link.href} ({link.reason})")
                    if toc.chapters_missing_from_toc:
                        self.log("    Chapters missing from TOC:")
                        for href in toc.chapters_missing_from_toc:
                            self.log(f"      - {href}")

            # Project Gutenberg Boilerplate
            gb = analysis_report.gutenberg
            if gb.detected:
                self.log("\n[Project Gutenberg Boilerplate]")
                if gb.front_found:
                    self.log(f"  • Front disclaimer found in {gb.front.href} (via {gb.front.method})")
                else:
                    self.log("  • Front disclaimer: not found")
                if gb.back_found:
                    trailing_note = (
                        f", plus {len(gb.trailing_back_matter_hrefs)} trailing file(s)"
                        if gb.trailing_back_matter_hrefs else ""
                    )
                    self.log(f"  • Back license found in {gb.back.href} (via {gb.back.method}){trailing_note}")
                else:
                    self.log("  • Back license: not found")

                if details:
                    if gb.front_found and gb.front.marker_text:
                        self.log(f"    Front marker text: {gb.front.marker_text!r}")
                    if gb.back_found and gb.back.marker_text:
                        self.log(f"    Back marker text: {gb.back.marker_text!r}")
                    if gb.trailing_back_matter_hrefs:
                        self.log("    Trailing back-matter files:")
                        for href in gb.trailing_back_matter_hrefs:
                            self.log(f"      - {href}")

            # Cover Image
            cover = analysis_report.cover
            cover_issues = []
            if not cover.declared:
                cover_issues.append("No cover image declared (no <meta name=\"cover\"> and no properties=\"cover-image\")")
            if cover.meta_id_dangling:
                cover_issues.append(
                    f"<meta name=\"cover\"> points at id {cover.meta_content_id!r}, which isn't in the manifest"
                )
            if cover.declared and not cover.exists_in_archive:
                cover_issues.append(f"Declared cover file is missing from the EPUB: {cover.resolved_href}")
            if cover.declared and not cover.is_image_media_type:
                cover_issues.append(
                    f"Declared cover's media-type isn't an image: {cover.cover_item.media_type!r}"
                )
            if cover.mismatched_declarations:
                cover_issues.append(
                    f"<meta name=\"cover\"> and properties=\"cover-image\" disagree "
                    f"({cover.meta_item.href!r} vs {cover.properties_item.href!r})"
                )

            if cover_issues:
                self.log("\n[Cover Image]")
                for issue in cover_issues:
                    self.log(f"  • {issue}")

            # Span Soup
            span_soup = analysis_report.span_soup
            if span_soup.chain_count or span_soup.empty_span_count:
                self.log("\n[Span Soup]")
                if span_soup.chain_count:
                    self.log(
                        f"  • Nested span wrapper chains: {span_soup.chain_count} "
                        f"({span_soup.fully_purposeless_chain_count} fully purposeless, "
                        f"deepest {span_soup.max_depth} levels)"
                    )
                if span_soup.empty_span_count:
                    self.log(f"  • Empty spans with no content at all: {span_soup.empty_span_count}")
                if span_soup.no_op_classes:
                    sample = ", ".join(sorted(span_soup.no_op_classes)[:8])
                    more = len(span_soup.no_op_classes) - 8
                    suffix = f" (+{more} more)" if more > 0 else ""
                    self.log(f"  • CSS classes confirmed to have no visual effect: {sample}{suffix}")
                self.log(f"  • Chapters affected: {len(span_soup.chapters_affected)}")

                if details:
                    if span_soup.chains:
                        self.log("    Nested chain detail:")
                        for c in span_soup.chains:
                            class_path = " > ".join(
                                ".".join(lv.classes) if lv.classes else "(bare)" for lv in c.levels
                            )
                            flag = "purposeless" if c.fully_purposeless else f"{c.purposeless_level_count}/{c.depth} purposeless"
                            self.log(f"      - {c.href}: {class_path} ({flag}) -> {c.text[:50]!r}")
                    if span_soup.empty_spans:
                        self.log("    Empty span detail:")
                        for e in span_soup.empty_spans:
                            cls = e.element.get("class") if e.element is not None else None
                            self.log(f"      - {e.href}: <span class={cls!r}></span>")

            # Typography Issues
            typo_issues = []
            if t.quote_style_inconsistent:
                typo_issues.append("Inconsistent dialogue quote styles across chapters")
            if t.mixed_quote_chapters:
                typo_issues.append(f"Mixed quote styles within same file ({len(t.mixed_quote_chapters)} chapters)")
            if t.apostrophe_style_inconsistent:
                typo_issues.append("Inconsistent apostrophe styles across chapters")
            if t.mixed_apostrophe_chapters:
                typo_issues.append(f"Mixed apostrophe styles within same file ({len(t.mixed_apostrophe_chapters)} chapters)")
            if t.chapters_with_mojibake:
                typo_issues.append(f"Possible Encoding Corruption (mojibake): {t.total_mojibake} instance(s) in {len(t.chapters_with_mojibake)} chapter(s)")
            # t.chapters_with_bom and t.total_zero_width_space
            # deliberately excluded here -- whitespace_repair's own
            # Unicode cleanup (see the [Whitespace] section below) now
            # actually fixes overlapping characters (BOM/zero-width
            # space are both part of its zero_width_whitespace count),
            # so this is reported once, under Whitespace, rather than
            # duplicated here. Typography's own counts aren't
            # identical -- it also separately tracks zero-width
            # NON-joiner, U+200C, which whitespace_repair doesn't
            # touch -- but the overlap on the common case was worth
            # resolving in favor of one place to look.
            if t.total_soft_hyphen:
                typo_issues.append(f"Soft hyphens: {t.total_soft_hyphen}")
            if t.total_control_chars:
                typo_issues.append(f"Stray control characters: {t.total_control_chars}")
            if t.chapters_with_all_caps_runs:
                typo_issues.append(f"ALL-CAPS text runs: {t.total_all_caps_runs} across {len(t.chapters_with_all_caps_runs)} chapter(s)")
            if t.chapters_with_repeated_punctuation:
                typo_issues.append(f"Repeated punctuation runs: {t.total_repeated_punctuation} across {len(t.chapters_with_repeated_punctuation)} chapter(s)")

            if typo_issues:
                self.log("\n[Typography]")
                for issue in typo_issues:
                    self.log(f"  • {issue}")

            # CSS Issues
            css_issues = []
            if css.unused_class_total:
                css_issues.append(f"Unused CSS classes declared: {css.unused_class_total}")
            if css.undeclared_class_total:
                css_issues.append(f"Undeclared classes used in HTML: {css.undeclared_class_total}")
            if css.duplicate_selectors_by_file:
                total_dupes = sum(len(v) for v in css.duplicate_selectors_by_file.values())
                css_issues.append(f"Duplicate selectors: {total_dupes} across {len(css.duplicate_selectors_by_file)} file(s)")
            if css.unbalanced_brace_files:
                css_issues.append(f"Stylesheets with unbalanced braces: {len(css.unbalanced_brace_files)}")
            if css.unreadable_files:
                css_issues.append(f"Unreadable stylesheets: {len(css.unreadable_files)}")
            if css.missing_embedded_fonts:
                css_issues.append(f"Missing font file references (@font-face): {len(css.missing_embedded_fonts)}")
            if css.unused_embedded_fonts:
                css_issues.append(f"Embedded fonts never referenced by any stylesheet: {len(css.unused_embedded_fonts)}")
            if css.page_break_rule_count:
                css_issues.append(f"Page-break rules declared: {css.page_break_rule_count}")
            if css.forced_height_count:
                css_issues.append(f"Forced height/max-height rules: {css.forced_height_count}")
            if css.calibre_class_count:
                css_issues.append(f"Leftover Calibre-conversion classes: {css.calibre_class_count}")
            if css.embedded_style_block_count:
                injected_note = (
                    f" ({css.injected_style_block_count} added by ebook_fix)"
                    if css.injected_style_block_count else ""
                )
                css_issues.append(f"Inline <style> blocks in chapter HTML: {css.embedded_style_block_count}{injected_note}")
            if css.embedded_page_break_rule_count:
                css_issues.append(f"Page-break rules in embedded <style> blocks: {css.embedded_page_break_rule_count}")
            if css.embedded_forced_height_count:
                css_issues.append(f"Forced height/max-height in embedded <style> blocks: {css.embedded_forced_height_count}")
            if css.inline_style_attr_page_break_count:
                css_issues.append(f"Page-break declarations on style= attributes: {css.inline_style_attr_page_break_count}")
            if css.inline_style_attr_forced_height_count:
                css_issues.append(f"Forced height/max-height on style= attributes: {css.inline_style_attr_forced_height_count}")

            if css_issues:
                self.log("\n[CSS]")
                for issue in css_issues:
                    self.log(f"  • {issue}")
                
                if details:
                    if css.unused_classes:
                        self.log(f"    Unused classes: {', '.join(css.unused_classes)}")
                    if css.undeclared_classes:
                        shown = ", ".join(f"{cls} ({cnt}x)" for cls, cnt in css.undeclared_classes)
                        self.log(f"    Undeclared classes: {shown}")
                    if css.calibre_classes:
                        self.log(f"    Calibre classes: {', '.join(css.calibre_classes)}")
                    if css.missing_embedded_fonts:
                        self.log(f"    Missing font files: {', '.join(css.missing_embedded_fonts)}")
                    if css.unused_embedded_fonts:
                        self.log(f"    Unused embedded fonts: {', '.join(css.unused_embedded_fonts)}")
                    if css.chapters_with_page_break_styling:
                        self.log(f"    Chapters with page-break styling: {', '.join(css.chapters_with_page_break_styling)}")

            # Paragraph Issues
            para = analysis_report.paragraphs
            paragraph_issues = []
            if para.junk_element_count:
                paragraph_issues.append(f"Watermark / junk paragraphs: {para.junk_element_count}")
            if para.empty_paragraph_count:
                paragraph_issues.append(f"Empty paragraphs: {para.empty_paragraph_count}")
            if para.mid_sentence_split_count:
                paragraph_issues.append(f"Mid-sentence paragraph splits: {para.mid_sentence_split_count}")
            stray_breaks = getattr(analysis_report, "linebreaks", None)
            if stray_breaks is not None and stray_breaks.stray_break_count:
                paragraph_issues.append(
                    f"Stray line breaks at paragraph edges: {stray_breaks.stray_break_count} "
                    f"across {len(stray_breaks.chapters_with_stray_breaks)} chapter(s)"
                )

            if paragraph_issues:
                self.log("\n[Paragraphs]")
                for issue in paragraph_issues:
                    self.log(f"  • {issue}")

                if details:
                    for chapter_summary in para.chapters:
                        if not (chapter_summary.junk_elements or chapter_summary.empty_paragraphs or chapter_summary.mid_sentence_splits):
                            continue
                        self.log(f"    {chapter_summary.href}:")
                        for el in chapter_summary.junk_elements:
                            self.log(f"      - junk: {el.preview!r}")
                        for split in chapter_summary.mid_sentence_splits:
                            self.log(f"      - split: ...{split.first_preview!r} | {split.second_preview!r}...")

            # Image Issues
            img = analysis_report.images
            image_issues = []
            if img.broken_image_count:
                image_issues.append(
                    f"Broken image references: {img.broken_image_count} across "
                    f"{len(img.chapters_with_broken_images)} chapter(s)"
                )
            if img.missing_manifest_image_count:
                image_issues.append(f"Manifest entries pointing at missing images: {img.missing_manifest_image_count}")

            if image_issues:
                self.log("\n[Images]")
                for issue in image_issues:
                    self.log(f"  • {issue}")

                if details:
                    if img.broken_image_refs:
                        self.log("    Broken image references:")
                        for ref in img.broken_image_refs:
                            self.log(f"      - {ref.href}: {ref.src}")
                    if img.missing_manifest_images:
                        self.log("    Missing manifest images:")
                        for entry in img.missing_manifest_images:
                            self.log(f"      - {entry.href}")

            # Packaging Issues
            pkg = analysis_report.packaging
            if pkg.orphaned_file_count:
                self.log("\n[Files & Packaging]")
                kb_total = pkg.orphaned_bytes_total / 1024
                self.log(
                    f"  • Files in the archive with no manifest entry: "
                    f"{pkg.orphaned_file_count} ({kb_total:.1f} KB)"
                )
                if details:
                    self.log("    Orphaned files:")
                    for entry in pkg.orphaned_files:
                        self.log(f"      - {entry.path} ({entry.size:,} bytes)")

            # Whitespace Issues
            ws = analysis_report.whitespace
            whitespace_issues = []
            if ws.leading_indent_count:
                whitespace_issues.append(f"Leading indentation: {ws.leading_indent_count}")
            if ws.trailing_indent_count:
                whitespace_issues.append(f"Trailing indentation: {ws.trailing_indent_count}")
            if ws.repeated_whitespace_count:
                whitespace_issues.append(f"Repeated whitespace: {ws.repeated_whitespace_count}")
            if ws.tabs_converted_count:
                whitespace_issues.append(f"Tabs found (should be spaces): {ws.tabs_converted_count}")
            if ws.space_before_punct_count:
                whitespace_issues.append(f"Space before punctuation: {ws.space_before_punct_count}")
            if ws.missing_sentence_space_count:
                whitespace_issues.append(f"Missing space after punctuation: {ws.missing_sentence_space_count}")
            if ws.nonbreaking_space_count:
                whitespace_issues.append(f"Non-breaking spaces: {ws.nonbreaking_space_count}")
            if ws.unicode_whitespace_count:
                whitespace_issues.append(f"Other Unicode whitespace characters: {ws.unicode_whitespace_count}")
            if ws.zero_width_whitespace_count:
                whitespace_issues.append(f"Zero-width/invisible characters (zero-width space, word joiner, stray BOM): {ws.zero_width_whitespace_count}")
            if ws.whitespace_only_node_count:
                whitespace_issues.append(f"Whitespace-only text nodes: {ws.whitespace_only_node_count}")
            if ws.protected_nodes_skipped_count:
                whitespace_issues.append(f"Protected nodes skipped (pre/code/script/style/svg/math): {ws.protected_nodes_skipped_count}")

            if whitespace_issues:
                self.log("\n[Whitespace]")
                for issue in whitespace_issues:
                    self.log(f"  • {issue}")

                if details:
                    for chapter_summary in ws.chapters:
                        if not chapter_summary.issues:
                            continue
                        self.log(f"    {chapter_summary.href}:")
                        for issue in chapter_summary.issues:
                            self.log(f"      - {issue.category}: {issue.before!r} -> {issue.after!r}")

            # Ellipsis Issues
            ell = analysis_report.ellipsis
            ellipsis_issues = []
            if ell.total_ascii_count:
                ellipsis_issues.append(f"ASCII ellipsis (...) found: {ell.total_ascii_count}")
            if ell.total_spaced_count:
                ellipsis_issues.append(f"Spaced-dot ellipsis found: {ell.total_spaced_count}")

            if ellipsis_issues:
                self.log("\n[Ellipsis]")
                for issue in ellipsis_issues:
                    self.log(f"  • {issue}")

                if details:
                    # Shown using the config's actual target style
                    # rather than the analysis-default "unicode" --
                    # see ebook_fix.modules.ellipsis_repair.
                    target_style = getattr(
                        getattr(self.config, "ellipsis_repair", None), "target_style", "unicode"
                    )
                    for chapter_summary in ell.chapters:
                        if not chapter_summary.issues:
                            continue
                        self.log(f"    {chapter_summary.href}:")
                        for issue in chapter_summary.issues:
                            result = normalize_ellipsis_text(issue.before, target_style=target_style)
                            self.log(f"      - {issue.category}: {issue.before!r} -> {result.text!r}")

            # Apostrophe Issues
            apo = analysis_report.apostrophes
            if apo.total_match_count:
                self.log("\n[Apostrophes]")
                self.log(f"  • Missing apostrophe (contraction) found: {apo.total_match_count}")

                if details:
                    # Shown using the config's actual resolved target
                    # character rather than the analysis-default
                    # straight apostrophe -- see
                    # ebook_fix.modules.apostrophe_repair.
                    target_char = resolve_target_apostrophe_char(
                        getattr(self.config, "apostrophe_repair", None), analysis_report
                    )
                    for chapter_summary in apo.chapters:
                        if not chapter_summary.issues:
                            continue
                        self.log(f"    {chapter_summary.href}:")
                        for issue in chapter_summary.issues:
                            result = normalize_apostrophes_text(issue.before, apostrophe_char=target_char)
                            self.log(f"      - {issue.category}: {issue.before!r} -> {result.text!r}")

            # Scene Break Issues
            sb = analysis_report.scene_breaks
            if sb.total_issue_count:
                self.log("\n[Scene Breaks]")
                if sb.total_mid_chapter_count:
                    self.log(f"  • Mid-chapter <hr> found (would become \"* * *\"): {sb.total_mid_chapter_count}")
                if sb.total_chapter_edge_count:
                    self.log(f"  • Chapter-edge <hr> found (redundant, would be removed): {sb.total_chapter_edge_count}")

                if details:
                    for chapter_summary in sb.chapters:
                        if not chapter_summary.issues:
                            continue
                        self.log(f"    {chapter_summary.href}:")
                        for issue in chapter_summary.issues:
                            if issue.classification == "mid-chapter":
                                self.log("      - Mid-chapter <hr> -> \"* * *\"")
                            else:
                                self.log("      - Chapter-edge <hr> -> removed")

            # Possessive Candidates -- FLAG ONLY, never auto-repaired.
            # See ebook_fix.apostrophes module docstring for why: a
            # bare "word s" split could mean a possessive (add an
            # apostrophe) or a plain plural that lost its space (just
            # join them), and only a person reading the sentence can
            # tell which. This section exists purely so a person can
            # review and fix these by hand -- no config option turns
            # this into an auto-repair, on purpose.
            poss = analysis_report.possessives
            if poss.total_candidate_count:
                self.log("\n[Possessive Candidates -- Manual Review]")
                self.log(
                    f"  • Possible missing apostrophe (possessive or plural, ambiguous): "
                    f"{poss.total_candidate_count} -- not auto-repaired, review and fix by hand"
                )

                if details:
                    for chapter_summary in poss.chapters:
                        if not chapter_summary.candidates:
                            continue
                        self.log(f"    {chapter_summary.href}:")
                        for c in chapter_summary.candidates:
                            self.log(
                                f"      - {c.context!r} "
                                f"(possessive: {c.possessive_reading!r} / plural: {c.plural_reading!r})"
                            )

            # Dangling Paragraph Endings -- FLAG ONLY, never auto-repaired.
            # See ebook_fix.paragraphs' "Dangling paragraph endings"
            # section for why: the words are just gone, so there's
            # nothing a repair module could safely reconstruct. This
            # exists purely so a person can notice and go find a clean
            # copy of the source if it turns out to be real content
            # loss -- no config option turns this into an auto-repair.
            para = analysis_report.paragraphs
            if para.dangling_ending_count:
                self.log("\n[Possible Truncation -- Manual Review]")
                self.log(
                    f"  • Paragraph ends on a dangling word with no closing punctuation "
                    f"(possible missing content): {para.dangling_ending_count} -- "
                    f"not auto-repaired, verify against another copy if unsure"
                )

                if details:
                    for chapter_summary in para.chapters:
                        if not chapter_summary.dangling_endings:
                            continue
                        self.log(f"    {chapter_summary.href}:")
                        for d in chapter_summary.dangling_endings:
                            self.log(f"      - {d.preview!r}")

            # Possible Decorative Color -- FLAG ONLY, never auto-repaired.
            # See ebook_fix.color module docstring for why: a color on
            # a narrowly-used class, a nested <em>/<span>, or a class
            # without a confirmed body-text role could be a pull-quote
            # or a deliberate "this character speaks in blue" choice,
            # and only a person looking at the book can tell. Color
            # Strip (see ebook_fix.modules.color_strip) only ever acts
            # on the confident bucket -- this section exists purely so
            # a person can review the rest and decide by hand.
            color = analysis_report.color
            if color.review_count:
                self.log("\n[Possible Decorative Color -- Manual Review]")
                self.log(
                    f"  • Hardcoded text color kept for review (a very small colored "
                    f"section, a color paired with a background, or a rule too complex "
                    f"to measure): {color.review_count} -- "
                    f"not auto-repaired, remove by hand if unwanted"
                )

                if details:
                    for finding in color.review:
                        self.log(f"    {finding.href}: {finding.context!r} ({finding.reason})")

            # Possible Decorative Font -- FLAG ONLY, never auto-repaired.
            # See ebook_fix.fonts module docstring for why: an embedded
            # font on a heading, a narrowly-used class, a nested
            # <em>/<span>, or a class without a confirmed body-text
            # role could be a deliberate design choice, and only a
            # person looking at the book can tell. Font Strip (see
            # ebook_fix.modules.font_strip) only ever acts on the
            # confident bucket -- this section exists purely so a
            # person can review the rest and decide by hand.
            fonts = analysis_report.fonts
            if fonts.review_count:
                self.log("\n[Possible Decorative Font -- Manual Review]")
                self.log(
                    f"  • Embedded font outside the confirmed body text "
                    f"(possibly intentional): {fonts.review_count} -- "
                    f"not auto-repaired, review and remove by hand if unwanted"
                )

                if details:
                    for finding in fonts.review:
                        self.log(f"    {finding.href}: {finding.context!r} ({finding.reason})")

            # Fixed-Layout (pre-paginated) detection. Confirmed is an
            # outright spec-level declaration (rendition:layout
            # metadata, book-level or per spine item) -- unambiguous,
            # and this is exactly what _apply_fixed_layout_guard()
            # uses to actually gate the repair pipeline in
            # repair()/auto_fix() below. Possible is a heuristic-only
            # guess (viewport meta + absolutely-positioned elements,
            # with no metadata declaring it either way) -- flagged for
            # a person to look at, never auto-gated on its own, since
            # a heuristic can be wrong (verified against a real,
            # genuinely reflowable but image-heavy cookbook that
            # correctly doesn't trip this -- see
            # docs/analysis_roadmap.md's dated entry). See
            # ebook_fix.layout's module docstring for the full
            # reasoning.
            layout = analysis_report.layout
            if layout.confirmed_fixed_layout:
                self.log("\n[Fixed-Layout EPUB Detected]")
                self.log(
                    f"  • This book declares itself pre-paginated (fixed-layout) on "
                    f"{len(layout.confirmed_chapters)} of {len(book.chapters)} page(s) -- "
                    f"repairs that assume reflowable prose (Color Strip, Font Strip, "
                    f"Paragraph Repair, Chapter Markup, TOC Generation, Scene Break "
                    f"Repair, Running Title Repair) are skipped automatically for this "
                    f"book; see [Module Checks] below"
                )
                if details:
                    for href in layout.confirmed_chapters:
                        self.log(f"    {href}")

            if layout.possible_chapters:
                self.log("\n[Possible Fixed-Layout -- Manual Review]")
                self.log(
                    f"  • Page(s) with a fixed-size viewport and absolutely-positioned "
                    f"content, but no rendition:layout metadata declaring it either way: "
                    f"{len(layout.possible_chapters)} -- not auto-detected as fixed-layout, "
                    f"review and pass --treat-as-fixed-layout on repair/auto-fix if this "
                    f"really is a comic/picture-book page"
                )
                if details:
                    for finding in layout.possible_chapters:
                        dims = (
                            f"{finding.viewport_width}x{finding.viewport_height}"
                            if finding.viewport_width and finding.viewport_height
                            else "no viewport meta"
                        )
                        self.log(
                            f"    {finding.href}: {dims}, "
                            f"{finding.positioned_element_count} positioned element(s), "
                            f"{finding.word_count} word(s)"
                        )

            # Module Diagnostics Execution
            self.log("\n[Module Checks]")
            if not self.modules:
                self.log("  No repair modules enabled.")
            else:
                total_module_issues = 0
                for module in self.modules:
                    report = module.analyze(book, analysis_report)
                    total_module_issues += report.count
                    self.log(f"  • {module.name}: {report.count} issue(s) found")
                    #if details and report.count > 0:
                        #report.print(details=True)

                    # Words a repair thinks may be wrong but will never change
                    # on its own (Recurring Name Repair's "Clock" for "Glock").
                    # Listed so a person can check them by hand; they are not
                    # counted as issues, and no repair acts on them.
                    review_candidates = getattr(module, "review_candidates", None)
                    if review_candidates is not None:
                        candidates = review_candidates(book, analysis_report)
                        if candidates:
                            self.log(
                                f"    Possible misspelled names: {len(candidates)} -- "
                                f"not changed, check by hand"
                            )
                            if details:
                                for c in candidates:
                                    self.log(
                                        f"      - {c['href']}: {c['wrong']!r} may be {c['name']!r} "
                                        f"({c['why']}): ...{c['context']}..."
                                    )

            # Text a bad scan turned into nonsense. Listed so a person can
            # fix it by hand; nothing is counted as an issue or changed.
            garbled = garbled_text_for(book)
            self.log("\n[Possible Garbled Text -- Manual Review]")
            if not garbled:
                self.log("  None found.")
            else:
                self.log(
                    f"  • Stretches of text that look like scan nonsense: {len(garbled)} "
                    f"-- not changed, check by hand"
                )
                if details:
                    for g in garbled:
                        where = f"{g['label']} ({g['href']})" if g["label"] else g["href"]
                        self.log(f"    - {where}: {'; '.join(g['reasons'])}")
                        self.log(f"        \"{g['text']}\"")

            self.log("")

            # The cache exists purely to hand this run's findings from
            # the analysis pass to whatever reads analysis_report next
            # -- the [Module Checks] loop just above, in this case.
            # Nothing reads it back in from disk (see serialize.py's
            # module docstring for why: the JSON is a plain dict, not
            # something reconstructed back into these dataclasses), so
            # once this report is fully printed it's just a leftover
            # file next to the book. Same cleanup `repair` already
            # does once its modules have had their turn.
            cache_file.unlink(missing_ok=True)

        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def set_series(self, epub, output, name, index=None, overwrite=False):
        """Writes (or updates) series metadata on a book -- a
        hand-supplied fact, not something analysis detects, so this
        always runs from an explicit name/index rather than reading
        the analysis cache. See ebook_fix.series for how both the
        calibre and EPUB3 conventions get written, and
        the old series metadata plan in git history for the background.
        """
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            existing = series_metadata.read(book)

            if not self._check_output_path(output, overwrite):
                return

            series_metadata.write(book, name=name, index=index)

            self.header("[Series Metadata]")
            old_name = existing.name or "(none)"
            old_index = (
                series_metadata.format_index(existing.index)
                if existing.index is not None else "(none)"
            )
            new_index = (
                series_metadata.format_index(index)
                if index is not None else "(none)"
            )
            self.log(f"Name:  {old_name} -> {name}")
            self.log(f"Index: {old_index} -> {new_index}")
            self.log("")

            writer = EPUBWriter()
            writer.save(book, output)
            self.log(f"Saved: {output}")
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    MAX_COVER_DOWNLOAD_BYTES = 25 * 1024 * 1024  # 25 MB -- generous for a
    # cover image, small enough to fail fast on something that isn't one.

    def _fetch_cover_bytes(self, source: str) -> bytes:
        """Reads image bytes from `source`, a local file path or an
        http(s) URL. Raises ValueError with a clear, person-facing
        message on anything that goes wrong -- a missing file, an
        unreachable URL, a download too large to plausibly be a cover
        -- rather than letting a raw exception surface."""
        if source.startswith("http://") or source.startswith("https://"):
            request = urllib.request.Request(source, headers={"User-Agent": "ebook_fix/0.1"})
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    data = response.read(self.MAX_COVER_DOWNLOAD_BYTES + 1)
            except urllib.error.HTTPError as exc:
                raise ValueError(f"couldn't download \"{source}\": server returned {exc.code} {exc.reason}") from exc
            except urllib.error.URLError as exc:
                raise ValueError(f"couldn't download \"{source}\": {exc.reason}") from exc
            except TimeoutError as exc:
                raise ValueError(f"couldn't download \"{source}\": timed out") from exc

            if len(data) > self.MAX_COVER_DOWNLOAD_BYTES:
                limit_mb = self.MAX_COVER_DOWNLOAD_BYTES // (1024 * 1024)
                raise ValueError(f"\"{source}\" is larger than the {limit_mb} MB limit for a cover image")
            return data

        path = Path(source)
        if not path.is_file():
            raise ValueError(f"can't find a file at \"{source}\"")
        return path.read_bytes()

    def replace_cover(self, epub, output, source, overwrite=False):
        """Installs a person-supplied image (a local file path or a
        URL) as the book's cover, in place if there's already a
        usable one, or as a brand-new manifest entry otherwise. Uses
        the same shared OPF-editing helpers, and the same
        standardized "cover.<ext>" filename, as
        modules/cover_repair.py -- but unlike repair, this never needs
        to guess: the image is supplied explicitly, so it runs even
        on a book with no cover at all, or with genuinely
        ambiguous/conflicting cover declarations that repair would
        otherwise just report rather than touch.
        """
        try:
            data = self._fetch_cover_bytes(source)
        except ValueError as exc:
            self.log(f"ERROR: {exc}")
            return

        media_type = cover_module.sniff_image_media_type(data)
        if media_type is None:
            self.log(
                f"ERROR: \"{source}\" doesn't look like an image ebook_fix "
                "recognizes (JPEG, PNG, GIF, WEBP, or SVG)."
            )
            return

        source_epub, temp_path = self._resolve_source(epub)
        if source_epub is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source_epub)
            self.log("")

            if not self._check_output_path(output, overwrite):
                return

            try:
                result = cover_module.apply_cover_replacement(book, data, media_type)
            except ValueError as exc:
                self.log(f"ERROR: {exc}")
                return

            self.header("[Cover Replaced]")
            self.log(f"Old: {result['old_path']}")
            self.log(f"New: {result['new_path']}")
            self.log("")

            writer = EPUBWriter()
            writer.save(book, output)
            self.log(f"Saved: {output}")
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def _log_extra_content(self, book, analysis_report, details: bool = False) -> None:
        """The "Extra content" lines of the analyze report: each kind of
        page that is not part of the book (advertisements, newsletter
        sign-ups, teaser chapters, "Also by" lists, About the Author and
        publisher pages), how many there are, and whether the current
        settings remove them. Prints nothing when the book has none."""
        try:
            kinds = extra_content_survey(book, analysis_report, getattr(self.config, "extra_content_removal", None))
        except Exception:
            return  # a convenience report; never let it stop the analysis
        if not kinds:
            return
        self.log("")
        self.header("[Extra Content]")
        for kind in kinds:
            pages = kind["pages"]
            word = kind["one"] if len(pages) == 1 else kind["many"]
            going = sum(1 for page in pages if page["removed"])
            if going == len(pages):
                status = "will be removed"
            elif going:
                status = f"{going} will be removed, the rest kept (not sure enough yet)"
            elif kind["on"]:
                status = "kept (not sure enough yet; check the Review tab)"
            else:
                status = f"kept (turn on {kind['switch']} in the config file to remove)"
            self.log(f"{len(pages)} {word}: {status}")
            if details:
                for page in pages:
                    self.log(
                        f"  \u2022 {page['href']} - {page['words']} words, {page['confidence']} confidence"
                        f" - \"{page['first_words']}\""
                    )
        if not details:
            self.log("  (run with --details to see each page)")

    def analyze_css(self, epub, output=None):
        """Analyze CSS for redundancy patterns, color usage, and unused classes.
        
        Reports identical classes, near-identical classes, color patterns,
        and unused classes to help identify safe consolidation opportunities.
        """
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            self.header("[CSS Analysis]")
            
            from ebook_fix.modules.css_analyzer import analyze_epub_css
            
            report_data = analyze_epub_css(book)
            report_text = report_data.to_text()
            self.log(report_text)
            
            if output:
                from pathlib import Path
                Path(output).write_text(report_text)
                self.log(f"\nReport written to: {output}")
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def consolidate_css(self, epub, output=None):
        """Generate consolidation suggestions and TOML mapping file.
        
        Uses CSS analyzer to suggest safe class consolidations.
        Generates a TOML file with high/medium confidence suggestions.
        """
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            self.header("[CSS Consolidation Suggestions]")
            
            from ebook_fix.modules.css_analyzer import analyze_epub_css
            from ebook_fix.modules.css_consolidator import CSSConsolidator
            
            report_data = analyze_epub_css(book)
            consolidator = CSSConsolidator(report_data)
            suggestions = consolidator.generate_suggestions()
            
            consolidator.print_summary()
            
            if output:
                from pathlib import Path
                toml_content = consolidator.to_toml()
                Path(output).write_text(toml_content)
                self.log(f"\nTOML mapping written to: {output}")
                self.log("Review the mapping, uncomment high-confidence suggestions,")
                self.log("and use with: ebook-fix repair --apply-mapping <mapping-file>")
            else:
                self.log("\nUse -o flag to write TOML mapping file:")
                self.log("  ebook-fix consolidate-css book.epub -o mapping.toml")
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def map_css(self, epub, write_mapping=None):
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            self.header("[CSS Class Map]")
            self.log(
                "Best-guess role per class, for review before renaming --\n"
                "not something to apply unattended, especially on \"low\" confidence guesses.\n"
            )
            profiles = build_class_profiles(book)
            if not profiles:
                self.log("No classed elements found in this book.")
                return
            self.log(format_class_map(profiles))
            self.log("")

            if write_mapping:
                write_mapping_file(profiles, write_mapping)
                self.log(f"Wrote editable mapping to: {write_mapping}")
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def map_structure(self, epub):
        """Phase 0h of the XHTML Recoder plan (see
        the old XHTML recoder plan in git history): a dry-run view of the detected
        chapter structure and each boundary's split-confidence, for
        review ahead of any future splitting -- nothing here writes or
        modifies the book. Same manual-review posture as map_css
        above.
        """
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            self.header("[Chapter Structure]")
            self.log(
                "Detected chapter boundaries and how confident the analysis is in each --\n"
                "for review, not something the eventual splitter should trust unattended\n"
                "below \"corroborated\".\n"
            )
            tree = analyze_structure(book)
            self.log(format_structure_report(tree))

            if not tree.nodes:
                # Nothing detected the normal way -- see if case 3
                # (no label word, no TOC) turns up anything weaker.
                # Always shown as its own clearly-separate section, on
                # its own review-only footing; see
                # the old XHTML recoder plan in git history, Jacob's three-case
                # framework.
                case3_tree = analyze_case3_structure(book)
                if case3_tree.nodes:
                    self.log("")
                    self.header("[Case 3: Unlabeled Numbered Breaks]")
                    self.log(
                        "No labeled chapter markers or table of contents exist in this book,\n"
                        "so this looks for a weaker signal instead: a bare number immediately\n"
                        "followed by a title, with nothing else backing it up. These can never\n"
                        "reach \"corroborated\" and are never split automatically -- always for\n"
                        "review, regardless of how confident the sequence looks.\n"
                    )
                    self.log(format_structure_report(case3_tree))
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def _split_and_rewire(self, book, markers_by_href, details=False, log_each_split=True):
        """Physically splits every href in markers_by_href using its
        own SplitMarker list (ebook_fix.splitter), then rewires
        everything that touches: in-body cross-reference links, NCX
        entries pointing into the old file, and a fresh NCX entry for
        any resulting chapter that didn't have one already -- even
        when the whole split had no existing NCX coverage to extend
        (anchored by the book's own reading order in that case).

        Shared by split_chapters (Phase 1's mechanics-test command,
        sourcing markers from every SEQUENCE_ONLY+ boundary the normal
        detection found) and repair's --case3-boundaries path
        (sourcing markers from a person-reviewed boundaries file
        instead) -- the splitting and rewiring mechanics themselves
        don't care which detection path a marker came from.

        An href whose markers raise SplitError (see splitter.py) is
        logged and skipped rather than failing the whole run -- one
        bad boundary in one file shouldn't block every other file that
        split cleanly.

        Returns (split_count, [crossref_report, ncx_report,
        entry_report], new_hrefs_by_origin) -- an empty list for the
        reports if split_count is 0, since there's nothing to rewire.
        new_hrefs_by_origin (original href -> list of new hrefs it
        produced) is returned even when split_count is 0 (empty dict
        in that case) so every caller can unpack the same 3-tuple
        unconditionally -- added for the GUI's Before/After tab (Phase
        7b, the old GUI plan in git history), which needs this exact mapping to know
        which post-repair file(s) a given original chapter became; no
        other caller had a use for it before, so it was never returned
        until now.
        """
        split_count = 0
        split_hrefs = set()
        current_href_origin = {}
        href_by_id_by_origin = {}
        new_hrefs_by_origin = {}
        leading_fragment_hrefs = []
        for number, marker in enumerate(
            (m for markers in markers_by_href.values() for m in markers
             if getattr(m, "anchor_element", None) is not None and hasattr(m.anchor_element, "set")),
            start=1,
        ):
            marker.anchor_tag = str(number)
            marker.anchor_element.set(ANCHOR_TAG, marker.anchor_tag)
        for href, markers in markers_by_href.items():
            chapter = next((c for c in book.chapters if c.href == href), None)
            if chapter is None:
                continue
            try:
                result = apply_split(book, chapter, markers)
            except SplitError as exc:
                self.log(f"Skipped {href}: {exc}")
                continue
            split_count += 1
            split_hrefs.add(href)
            current_href_origin[href] = href
            for new_href in result.new_hrefs:
                current_href_origin[new_href] = href
            href_by_id_by_origin[href] = result.href_by_id
            new_hrefs_by_origin[href] = result.new_hrefs
            if result.has_leading_segment:
                leading_fragment_hrefs.append(href)
            all_hrefs = [href] + result.new_hrefs
            if log_each_split:
                self.log(
                    f"Split {href}: {len(markers)} chapters -> "
                    f"{len(all_hrefs)} files "
                    f"({result.original_word_count} words, integrity check "
                    f"{'passed' if result.word_counts_match else 'FAILED'})"
                )

        if split_count == 0:
            return 0, [], {}

        refs = find_links_into(book, split_hrefs, current_href_origin)
        crossref_report = rewrite_links(refs, href_by_id_by_origin)

        ncx_refs = find_ncx_links_into(book, split_hrefs)
        ncx_report = rewrite_ncx_links(book, ncx_refs, href_by_id_by_origin)

        entry_report = generate_missing_ncx_entries(book, split_hrefs, new_hrefs_by_origin)
        add_absorbed_chapter_entries(book, markers_by_href, entry_report)

        # Last step: a file that was originally cut by size rather than
        # by chapter leaves the tail of the previous file's last chapter
        # sitting alone (no heading, no TOC entry) once split. Put it
        # back where it belongs. See ebook_fix.split_fragments for every
        # condition that has to hold; anything skipped is logged.
        if leading_fragment_hrefs:
            anchored = set(current_href_origin)
            merge_result = merge_leading_fragments(book, leading_fragment_hrefs, anchored)
            for fragment_href, target_href in merge_result.merged:
                self.log(f"Rejoined the continuation of a chapter: {fragment_href} merged into {target_href}")
            for fragment_href, reason in merge_result.skipped:
                self.log(f"Left {fragment_href} as its own file: {reason}")

        # Bring book.toc up to date with the NCX/nav edits made above, so
        # anything built from it later (the EPUB 3 nav document, for one)
        # includes the chapters this split just gave entries to.
        if split_count:
            refresh_book_toc(book)

        return split_count, [crossref_report, ncx_report, entry_report], new_hrefs_by_origin

    def run_selected_repairs(self, book, modules, analysis_report, max_passes=5):
        """Public wrapper around _run_repair_passes, for a caller (the
        GUI's Repair tab) that already has a book and a fresh analysis
        in hand -- e.g. right after applying staged metadata edits or a
        staged split -- and wants to run a specific module list without
        going through the CLI-facing repair()'s own
        load/resolve-source/write shell. Doesn't write anything;
        that's the caller's job once every selected change is applied.
        Returns (reports_by_module, pass_num), same as
        _run_repair_passes."""
        return self._run_repair_passes(book, modules, EPUBAnalyzer(), analysis_report, max_passes=max_passes)

    def split_marked(self, book, output, markers_by_href, details=False):
        """Applies chapter splits only at the exact boundaries given in
        markers_by_href (href -> list[SplitMarker]), then writes the
        result -- the same split+rewire+write steps split_chapters()
        performs below, factored out so a caller (the GUI's Review tab)
        can supply a person-approved subset of candidates instead of
        every SEQUENCE_ONLY-or-better boundary automatically. Doesn't
        touch split_chapters() itself or anything the CLI calls.
        Returns (split_count, reports) -- see _split_and_rewire."""
        split_count, reports, _new_hrefs_by_origin = self._split_and_rewire(book, markers_by_href, details=details)
        if split_count > 0:
            EPUBWriter().save(book, output)
        return split_count, reports

    def split_chapters(self, epub, output, overwrite=False, details=False):
        """Phase 1 of the XHTML Recoder plan (see
        the old XHTML recoder plan in git history): a hands-on way to try the
        splitter mechanics (ebook_fix.splitter) against a real book.
        Also runs Phase 2's in-body cross-reference rewriting,
        Phase 3b's NCX entry rewriting, and Phase 3c's NCX entry
        generation (all in ebook_fix.crossref) immediately afterward,
        once per run across every file split -- see _split_and_rewire
        above, which does the actual work and is shared with repair's
        --case3-boundaries path.

        NOT gated by the full split-safety-bar corroboration
        requirement yet (see the old split safety bar notes in git history) -- proper
        gating is Phase 5's job. This only requires a boundary to be
        at least SEQUENCE_ONLY confidence (SEQUENCE_ONLY or
        CORROBORATED, explicitly excluding NEEDS_REVIEW), so it can
        actually be tried against today's sample library even though
        none of them currently have a CORROBORATED boundary (see
        Phase 0e/0f). Fixed 2026-09-12: the eligibility filter used to
        check `confidence != NONE`, which let NEEDS_REVIEW through too
        (that's a superset of "not NONE," not "at least SEQUENCE_ONLY"
        as this docstring already claimed) -- confirmed against
        `CrossReferences-Synthetic.epub`, which was splitting on a
        chapter flagged "needs review" in its own map-structure
        output.

        Treat any output from this command as a mechanics test, not a
        finished conversion -- an EPUB3 nav document's TOC/landmarks
        and a book's NCX both get their entries rewritten to follow a
        split, and a split file with no NCX entry of its own gets one
        generated using its own detected chapter title. This now
        covers a split with *no* existing NCX coverage to extend too,
        anchored by the book's own reading order instead of a
        neighboring entry (see Jacob's three-case framework in
        the old XHTML recoder plan in git history) -- a book with no NCX document at
        all (EPUB3-only, no TOC in its nav.xhtml either) is still out
        of scope, since that's generating a nav.xhtml TOC from
        nothing rather than extending an NCX that already exists.
        """
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        if not self._check_output_path(output, overwrite):
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            self.header("[Chapter Splitting -- proof of concept]")
            self.log(
                "Physically splits any file that has 2+ chapter boundaries at\n"
                "sequence-only confidence or better, then rewrites any in-body\n"
                "footnote/cross-reference links and NCX/nav entries affected by\n"
                "the split, generating a new NCX entry for any resulting chapter\n"
                "that doesn't already have one -- even when the whole split had no\n"
                "existing NCX coverage to extend. This tests the splitting\n"
                "mechanics themselves, not a finished conversion. The Review tab\n"
                "is the gated way to split (a corroborated boundary is required\n"
                "before anything is split).\n"
            )

            tree = analyze_structure(book)
            eligible = [
                node
                for node in iter_chapter_nodes(tree)
                if node.evidence is not None and node.evidence.confidence in (
                    SplitConfidence.SEQUENCE_ONLY, SplitConfidence.CORROBORATED,
                )
            ]
            by_href = {}
            for node in eligible:
                by_href.setdefault(node.start_href, []).append(node)

            markers_by_href = {}
            for href, nodes in by_href.items():
                if len(nodes) < 2:
                    continue
                markers_by_href[href] = [
                    SplitMarker(
                        element=node.evidence.candidate.element,
                        title=node.title,
                        number=marker_number(node.evidence.candidate),
                    )
                    for node in nodes
                ]

            split_count, reports, _new_hrefs_by_origin = self._split_and_rewire(book, markers_by_href, details=details)
            if split_count == 0:
                self.log("No file in this book has 2+ chapter boundaries to split.")
                return
            crossref_report, ncx_report, entry_report = reports

            self.log("")
            self.header("[Cross-Reference Rewriter]")
            crossref_report.print(details=details, verb="fixed")

            self.log("")
            self.header("[NCX Rewriter]")
            ncx_report.print(details=details, verb="fixed")

            self.log("")
            self.header("[NCX Entry Generator]")
            entry_report.print(details=details, verb="added")

            writer = EPUBWriter()
            writer.save(book, output)
            self.log(f"\nSaved: {output}")
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def _log_metadata_review(self, epub, analysis_report) -> None:
        """Cross-book review log -- see metadata/review.py. Only
        called from `repair`/`auto_fix` (once per invocation, using
        the initial analysis, not once per internal re-analysis pass)
        -- not from plain `analyze`, since the CSV is meant to capture
        what an actual repair attempt couldn't resolve on its own and
        needs a person's judgment call, the same role a class-mapping
        file plays for map-css/repair --class-mapping. Running
        `analyze` alone is just looking, so it shouldn't leave a file
        behind."""
        review_rows = review.log_unmatched_identifiers(
            epub,
            analysis_report.summary.title,
            analysis_report.summary.author,
            analysis_report.identifiers.identifiers,
            "epub",
        )
        review_rows += review.log_merge_conflicts(
            epub,
            analysis_report.summary.title,
            analysis_report.summary.author,
            analysis_report.merged_identifiers,
            analysis_report.merged_core_fields,
        )
        if review_rows:
            self.log(f"Logged {review_rows} item(s) needing review to {review.default_review_path()}")

    def _sync_metadata_opf(self, analysis_report) -> dict:
        """Writes the same confidently-resolved core-field values
        MetadataSyncRepair already wrote into the EPUB back into its
        Calibre metadata.opf sidecar too, so the correction shows up
        in Calibre/Calibre-Web, not just in the repaired EPUB file --
        see metadata/calibre_write.py. Also applies the same
        identifier cleanup IdentifierStandardizeRepair already applied
        to the EPUB (independent of core-field syncing -- a scheme's
        own regex is the confidence check, not a second source, so
        this runs even for a book with nothing else to sync). Only
        ever called after the repaired book has actually been saved to
        disk (never during a --dry-run), and only touches a
        Calibre-managed book's metadata.opf, never metadata.db.

        Returns a small status dict (attempted, changed_fields,
        message) in addition to logging -- the CLI already sees
        everything via self.log(), but the GUI has no console to read,
        so apply_repair() in gui/app.py surfaces this same status
        directly in its own result banner instead of leaving a person
        to guess whether anything happened."""
        calibre_context = analysis_report.calibre_context
        if not calibre_context.is_calibre_managed:
            return {"attempted": False, "changed_fields": [], "message": "Not a Calibre-managed book."}
        if not calibre_context.metadata_opf_path:
            return {"attempted": False, "changed_fields": [], "message": "Calibre-managed, but no metadata.opf found next to it."}

        changed = []
        messages = []

        metadata_config = getattr(self.config, "metadata_repair", None)
        if metadata_config is None or not metadata_config.enabled:
            messages.append("metadata_repair is disabled in config.")
        elif not metadata_config.sync_calibre_opf:
            messages.append("sync_calibre_opf is turned off in config.")
        else:
            merged = analysis_report.merged_core_fields
            try:
                changed = calibre_write.sync_metadata_opf(
                    calibre_context.metadata_opf_path,
                    merged.calibre_updates(),
                    merged.subjects_for_calibre(),
                )
            except calibre_write.MetadataOpfWriteError as exc:
                self.log(f"\nWarning: {exc}")
                messages.append(f"Error writing metadata.opf: {exc}")
            if changed:
                self.log(
                    f"Synced {len(changed)} field(s) to metadata.opf ({', '.join(changed)}): "
                    f"{calibre_context.metadata_opf_path}"
                )
                messages.append(f"Synced: {', '.join(changed)}.")
            elif not messages:
                # Attempted, config allowed it, calibre_write ran --
                # there was simply nothing to write. Common and
                # expected: it means the EPUB and metadata.opf already
                # agreed on every field metadata.merge resolves
                # confidently, not that anything failed.
                messages.append("Nothing needed updating (EPUB and metadata.opf already agreed).")

        identifier_config = getattr(self.config, "identifier_repair", None)
        id_changes = []
        if identifier_config is not None and identifier_config.enabled:
            try:
                id_changes = calibre_write.clean_metadata_opf_identifiers(calibre_context.metadata_opf_path)
            except calibre_write.MetadataOpfWriteError as exc:
                self.log(f"\nWarning: {exc}")
                messages.append(f"Error cleaning identifiers: {exc}")
            if id_changes:
                self.log(
                    f"Cleaned up {len(id_changes)} identifier(s) in metadata.opf: "
                    f"{calibre_context.metadata_opf_path}"
                )
                messages.append(f"Cleaned up {len(id_changes)} identifier(s).")

        return {
            "attempted": True,
            "changed_fields": changed,
            "message": " ".join(messages) if messages else None,
        }

    def _sync_metadata_db(self, analysis_report) -> dict:
        """The metadata.db counterpart to _sync_metadata_opf above --
        writes the same already-vetted values into Calibre's own
        database via calibredb, so Calibre's library view reflects
        the correction without a re-scan. See
        metadata/calibredb_write.py; off by default
        (config.metadata_repair.sync_calibre_db) until verified
        against a real Calibre library. Requires calibre_context.book_id
        (resolved from metadata.opf's own calibre:id <meta>, see
        metadata/calibre_detect.py) -- silently does nothing without
        it, same as _sync_metadata_opf silently does nothing for a
        non-Calibre-managed book."""
        calibre_context = analysis_report.calibre_context
        if not calibre_context.is_calibre_managed:
            return {"attempted": False, "changed_fields": [], "message": "Not a Calibre-managed book."}
        if calibre_context.book_id is None:
            return {"attempted": False, "changed_fields": [], "message": "Calibre-managed, but couldn't resolve this book's Calibre id."}

        metadata_config = getattr(self.config, "metadata_repair", None)
        if metadata_config is None or not metadata_config.enabled:
            return {"attempted": False, "changed_fields": [], "message": "metadata_repair is disabled in config."}
        if not metadata_config.sync_calibre_db:
            return {"attempted": False, "changed_fields": [], "message": "sync_calibre_db is turned off in config (off by default)."}

        merged = analysis_report.merged_core_fields
        result = calibredb_write.sync_metadata_db(
            calibre_context.library_root,
            calibre_context.book_id,
            merged.calibre_updates(),
            merged.subjects_for_calibre(),
        )
        if result.error:
            self.log(f"\nWarning: {result.error}")
            # attempted=True here regardless of calibredb_write's own
            # narrower "attempted" (whether a subprocess call actually
            # ran) -- from this method's perspective, every gate above
            # (Calibre-managed, book_id resolved, config enabled) has
            # already passed, so the sync flow itself was genuinely
            # attempted even when the underlying call couldn't run
            # (e.g. calibredb not found).
            return {"attempted": True, "changed_fields": [], "message": result.error}
        if result.fields_written:
            self.log(
                f"Synced {len(result.fields_written)} field(s) to metadata.db "
                f"({', '.join(result.fields_written)}): book id {calibre_context.book_id}"
            )
            return {
                "attempted": True,
                "changed_fields": result.fields_written,
                "message": f"Synced: {', '.join(result.fields_written)}.",
            }
        return {"attempted": True, "changed_fields": [], "message": "Nothing needed updating."}

    def _print_repair_summary(self, repair_reports, details: bool = False) -> None:
        """Prints what was actually changed, module by module -- only
        modules that made a change are listed at all. By default each
        one shows a category breakdown (e.g. "Trailing indentation: 6"),
        matching the analyze command's summary style; pass details=True
        for the full before/after line for every single change."""
        made_changes = [r for r in repair_reports if r.count]
        self.header("[Repair Report]")

        if not made_changes:
            self.log("  No changes were made.")
            return

        total_changes = sum(r.count for r in made_changes)
        total_files = len({issue.location for r in made_changes for issue in r.issues})
        self.log(
            f"  {total_changes} change(s) made across {len(made_changes)} "
            f"module(s), touching {total_files} file(s):\n"
        )

        for r in made_changes:
            self.header(f"  [{r.module_name}]")
            r.print(details=details, verb="fixed")
            self.log("")

        if not details:
            self.log("  (run with --details for the full before/after list)")

    def _run_repair_passes(self, book, modules, analyzer, analysis_report, max_passes=5):
        """Shared by `repair` and `auto_fix`: run the whole module
        list, then check whether that pass changed anything a FRESH
        analysis would now flag as a NEW issue -- not one already
        recomputed live against the current text (see the
        "source_text = issue.before if current_val == issue.before
        else current_val" pattern in ellipsis_repair.py,
        apostrophe_repair.py, and modules/whitespace.py, which already
        closes the "another module edited this exact node first" gap
        within a single pass). What a single pass genuinely can't see
        is a problem that didn't exist until this pass's own edits
        created it -- e.g. Paragraph Repair merging two paragraphs and
        leaving a fresh trailing-space seam at the join, which is a
        real text/tail slot that had nothing wrong with it when
        analysis first ran. Re-analyzing and running the modules again
        catches that, same as manually re-running repair on the output
        would. Capped at max_passes so a genuine (if unexpected)
        oscillation between two modules can't loop forever -- each
        pass only continues if the previous one actually changed
        something, so a book that's already clean, or that converges
        in one or two passes like most do, never pays for more than it
        needs.

        Returns (reports_by_module, pass_num).
        """
        reports_by_module = {}
        # The analysis store keeps each page's per-page findings for as long as
        # the page is unchanged (see ebook_fix.analysis_store), so the
        # settling step and the confirming analysis only read the pages a
        # repair has touched since. An analysis made earlier, such as the
        # Overview's, brings its store along; a report without one gets a new
        # store.
        store = getattr(analysis_report, "store", None)
        if store is None:
            store = AnalysisStore()
        # The dirty check (see ebook_fix.dirty_check): a repair that found
        # nothing to do, with the book unchanged since, is not run again.
        tracker = DirtyTracker(book)
        pass_num = 1
        while True:
            if pass_num > 1:
                self.log(f"\n[Pass {pass_num}] Re-analyzing for anything the previous pass's own edits uncovered...")
                if self.progress is not None:
                    self.progress(f"Checking the book again (pass {pass_num})\u2026")
                analysis_report = analyzer.analyze(book, store=store)

            changes_this_pass = 0

            def _record(module, repair_report):
                nonlocal changes_this_pass
                if repair_report is None:
                    return
                changes_this_pass += repair_report.count
                existing = reports_by_module.get(module.name)
                if existing is None:
                    reports_by_module[module.name] = repair_report
                else:
                    existing.issues.extend(repair_report.issues)

            for module_number, module in enumerate(modules, start=1):
                # The dirty check (see ebook_fix.dirty_check): a repair that
                # found nothing to do and has seen no change to the book
                # since would find nothing again, so it is not run again.
                if tracker.is_clean(module.name):
                    tracker.skipped += 1
                    continue
                self.log(f"Repairing: {module.name}")
                if self.progress is not None:
                    self.progress(f"Fixing: {module.name} ({module_number} of {len(modules)})")
                refresh = _REFRESH_BEFORE.get(module.name)
                if refresh is not None and changes_this_pass:
                    setattr(analysis_report, refresh, store.findings(refresh, book))
                repair_report = module.repair(book, analysis_report)
                _record(module, repair_report)
                tracker.ran(module.name, repair_report.count if repair_report is not None else 0)

            if tracker.end_of_pass():
                self.log(f"[Dirty check] Pass {pass_num}: the book changed although no repair reported a change.")

            if changes_this_pass == 0:
                break
            if pass_num >= max_passes:
                self.log(
                    f"\nStopped after {pass_num} passes (still finding new issues each "
                    "pass) -- run repair again on the output if anything looks unfinished."
                )
                break
            pass_num += 1

        self.log(f"[Dirty check] {tracker.summary()}")
        return reports_by_module, pass_num

    def _build_auto_class_mapping(self, profiles: dict) -> list[ClassMappingEntry]:
        """Auto-fix's in-memory stand-in for the reviewed
        map-css/--class-mapping workflow: the same chapter-heading/
        body-text candidates write_mapping_file would pre-fill, but
        restricted to "high" confidence only (write_mapping_file
        includes "medium" too, since that path assumes a person reads
        it before anything is applied) and returned directly as
        ClassMappingEntry objects instead of a TOML file -- nothing is
        written to disk, and nothing is left for a person to review,
        by design (see engine.auto_fix). "theme-neutral" entries are
        still deliberately left out here: that role clears the full
        THEME_FIGHTING_PROPERTIES set (font-family, background, etc),
        a broader and less reversible change than auto-fix's other
        high-confidence-only guesses are meant to make unattended.
        ColorStripRepair now only removes color from the body-text
        class itself (see ebook_fix.color) rather than every class,
        so a person going through the reviewed map-css path afterward
        may still find real theme-neutral candidates worth applying
        by hand -- that's expected, not a gap.
        """
        ordered = sorted(profiles.values(), key=lambda p: -p.usage_count)
        mappable = [
            p for p in ordered
            if p.likely_role in MAPPABLE_ROLES and p.role_confidence == "high"
        ]
        return [
            ClassMappingEntry(
                old_name=p.class_name,
                role=p.likely_role,
                new_name=DEFAULT_ROLE_NAMES[p.likely_role],
            )
            for p in mappable
        ]

    def auto_fix(self, epub, output, overwrite=False, details=False, max_passes=5, treat_as_fixed_layout=False):
        """One-command, hands-off mode: runs the normal repair module
        list (including Color Strip -- see ebook_fix.modules.
        color_strip and its config.color_repair toggle, same as every
        other module here), then on top of it standardizes chapter-
        heading/body-text classes using only "high" confidence guesses
        (see _build_auto_class_mapping), applied immediately with no
        mapping file written to disk and no review step -- the
        deliberately-less-safe trade this mode makes in exchange for
        being one command; the reviewed `map-css --write-mapping` +
        `repair --class-mapping` path is still there for anyone who
        wants to see the guesses first.

        If the result isn't right for a given book, nothing here is
        exclusive -- the normal `repair` (optionally with a reviewed
        `--class-mapping`) still works on the same input.
        """
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            self.log("Analyzing book structure...")
            analyzer = EPUBAnalyzer()
            analysis_report = analyzer.analyze(book)
            cache_file = save_report(analysis_report, epub)
            self.log(f"Saved analysis cache: {cache_file}")
            self.log("")

            self._log_metadata_review(epub, analysis_report)

            modules = list(self.modules)

            layout = analysis_report.layout
            fixed_layout_triggered = bool(layout.confirmed_fixed_layout) or (
                treat_as_fixed_layout and bool(layout.possible_chapters)
            )
            guard_cfg = getattr(self.config, "fixed_layout_guard", None)
            guard_enabled = guard_cfg is None or getattr(guard_cfg, "enabled", True)

            if fixed_layout_triggered and guard_enabled:
                # Same reasoning as ebook_fix.modules.class_standardize's
                # near-identical-class caution, sharpened further: on a
                # fixed-layout page, a class is very often one specific
                # text box's exact position, not a reusable style. Auto
                # class mapping here has no reviewer in the loop at all
                # (that's the whole point of auto-fix), so it's skipped
                # outright rather than just flagged, unlike everything
                # else this method reports -- see
                # ebook_fix.layout's module docstring.
                self.log(
                    "Fixed-layout book detected -- skipping automatic CSS class "
                    "mapping (see [Fixed-Layout EPUB Detected] above). Use `repair "
                    "--class-mapping` if you want to hand-review consolidation "
                    "candidates for this book instead."
                )
            else:
                profiles = class_profiles_for(book, analysis_report)
                auto_entries = self._build_auto_class_mapping(profiles)
                if auto_entries:
                    names = ", ".join(f".{e.old_name}" for e in auto_entries)
                    self.log(f"Auto class mapping (high confidence only): {names}")
                else:
                    self.log("Auto class mapping: no high-confidence chapter-heading/body-text classes found at first look; it is checked again after each pass.")
                # Added whether or not the first look found anything: an
                # earlier repair can make a class recognizable (Div Paragraphs
                # turns `<div class="p-indent">` into paragraphs, which only
                # then show p-indent as the body class), and a mapping fixed
                # from the first look would leave that for a second run to do.
                modules.append(_AutoClassStandardize(self))

            self.log("")

            if not self._check_output_path(output, overwrite):
                return

            modules, skipped_for_layout = self._apply_fixed_layout_guard(
                modules, analysis_report, treat_as_fixed_layout=treat_as_fixed_layout
            )
            if skipped_for_layout:
                self.log(
                    f"Fixed-layout book detected -- skipping: {', '.join(skipped_for_layout)} "
                    f"(see [Fixed-Layout EPUB Detected] above)"
                )
                self.log("")

            if not modules:
                self.log("No repair modules are enabled in the config. Nothing to do.")
                return

            reports_by_module, pass_num = self._run_repair_passes(
                book, modules, analyzer, analysis_report, max_passes=max_passes
            )

            cache_file.unlink(missing_ok=True)

            self.log("")
            if pass_num > 1:
                self.log(f"(completed in {pass_num} pass(es))\n")
            self._print_repair_summary(list(reports_by_module.values()), details=details)

            writer = EPUBWriter()
            writer.save(book, output)
            self.log(f"\nSaved: {output}")
            self._sync_metadata_opf(analysis_report)
            self._sync_metadata_db(analysis_report)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def _apply_case3_boundaries(self, book, case3_boundaries, details=False):
        """The --case3-boundaries half of repair(): same two-step,
        opt-out convention as --class-mapping (see
        ebook_fix.case3_map's module docstring for why Case 3 needs
        this rather than ever splitting automatically). Returns True
        if repair() should continue on into its normal module
        pipeline afterward, False if it already logged something
        final and repair() should stop here.
        """
        normal_tree = analyze_structure(book)
        if normal_tree.nodes:
            self.log(
                f"'{case3_boundaries}' was given, but this book's normal chapter "
                "detection already found confirmed chapters -- Case 3 handling is "
                "only for a book where that comes back completely empty. Nothing "
                "to do here for Case 3; try `split-structure` instead if you want "
                "to test splitting on this book's normal detection.\n"
            )
            return True

        case3_tree = analyze_case3_structure(book)
        case3_nodes = list(iter_chapter_nodes(case3_tree))

        boundaries_path = Path(case3_boundaries)
        if not boundaries_path.exists():
            book_title = getattr(book.metadata, "title", "") or Path(case3_boundaries).stem
            write_case3_boundaries_file(book_title, case3_nodes, boundaries_path)
            if case3_nodes:
                self.log(
                    f"'{case3_boundaries}' doesn't exist yet -- wrote {len(case3_nodes)} "
                    "detected Case 3 boundary(ies) to it."
                )
                self.log(
                    "\nReview every boundary before applying it -- delete a boundary's "
                    "block entirely to reject it (an unlabeled numbered section header "
                    "can just as easily be something else). Once it looks right, re-run "
                    "this same repair command to apply it.\n"
                )
            else:
                self.log(
                    f"No Case 3 boundaries were detected in this book either -- wrote an "
                    f"empty '{case3_boundaries}' for reference. Nothing to split.\n"
                )
            return False

        try:
            reviewed = load_case3_boundaries_file(case3_boundaries)
        except Case3MappingError as exc:
            self.log(f"ERROR: {exc}")
            return False

        by_position = {(n.start_href, n.start_book_order): n for n in case3_nodes}
        markers_by_href = {}
        skipped = 0
        for b in reviewed:
            node = by_position.get((b.href, b.book_order))
            candidate = node.evidence.candidate if node is not None and node.evidence is not None else None
            if (
                node is None
                or candidate is None
                or str(getattr(candidate, "number", "") or "") != b.number
                or node.title != b.text
            ):
                self.log(
                    f"Skipped a reviewed boundary in {b.href!r} ({b.text!r}) that no longer "
                    f"matches what's detected there now -- the book may have changed since "
                    f"'{case3_boundaries}' was generated. Re-run with a fresh boundaries file "
                    "if this book was meant to change."
                )
                skipped += 1
                continue
            markers_by_href.setdefault(b.href, []).append(
                SplitMarker(element=candidate.element, title=node.title, number=marker_number(candidate))
            )

        if not markers_by_href:
            self.log(f"Note: '{case3_boundaries}' has no boundaries left to split on -- nothing to do for Case 3.\n")
            return True

        total = sum(len(m) for m in markers_by_href.values())
        self.log(f"Applying {total} reviewed Case 3 boundary(ies) across {len(markers_by_href)} file(s)...")
        split_count, reports, _new_hrefs_by_origin = self._split_and_rewire(book, markers_by_href, details=details)
        if split_count:
            crossref_report, ncx_report, entry_report = reports
            self.log("")
            self.header("[Cross-Reference Rewriter]")
            crossref_report.print(details=details, verb="fixed")
            self.log("")
            self.header("[NCX Rewriter]")
            ncx_report.print(details=details, verb="fixed")
            self.log("")
            self.header("[NCX Entry Generator]")
            entry_report.print(details=details, verb="added")
        self.log("")
        return True

    def repair(self, epub, output, dry_run=False, class_mapping=None, case3_boundaries=None, overwrite=False, details=False, max_passes=5, treat_as_fixed_layout=False):
        source, temp_path = self._resolve_source(epub)
        if source is None:
            return
        try:
            self.log("Opening EPUB...")
            parser = EPUBParser()
            book = parser.load(source)
            self.log("")

            self.log("Analyzing book structure...")
            analyzer = EPUBAnalyzer()
            analysis_report = analyzer.analyze(book)
            cache_file = save_report(analysis_report, epub)
            self.log(f"Saved analysis cache: {cache_file}")
            self.log("")

            self._log_metadata_review(epub, analysis_report)

            modules = list(self.modules)
            if class_mapping:
                mapping_path = Path(class_mapping)
                if not mapping_path.exists():
                    self.log(f"'{class_mapping}' doesn't exist yet -- generating it from this book's CSS...")
                    profiles = build_class_profiles(
                        book,
                        chapter_summary=analysis_report.chapters,
                        frontmatter_summary=analysis_report.frontmatter,
                    )
                    write_mapping_file(profiles, mapping_path)
                    self.log(f"Wrote editable mapping to: {mapping_path}")
                    self.log(
                        "\nReview it before applying it -- especially anything marked \"low\" "
                        "confidence, or any class the guess looks wrong for. Once it looks "
                        "right, re-run this same repair command to apply it."
                    )
                    return

                try:
                    entries = load_mapping_file(class_mapping)
                except MappingError as exc:
                    self.log(f"ERROR: {exc}")
                    return
                if not entries:
                    self.log(f"Note: '{class_mapping}' has no class entries -- nothing to standardize.")
                else:
                    modules.append(ClassStandardizeRepair(entries))

            if case3_boundaries:
                if not self._apply_case3_boundaries(book, case3_boundaries, details=details):
                    return
                # The split above (if anything actually got split) changed
                # book.chapters/manifest/spine -- re-analyze so the module
                # pipeline below sees the post-split book on its first
                # pass, not the one from before the split happened
                # (_run_repair_passes only re-analyzes starting at pass 2 --
                # see its own docstring).
                analysis_report = analyzer.analyze(book, store=getattr(analysis_report, "store", None))

            if not dry_run and not self._check_output_path(output, overwrite):
                return

            modules, skipped_for_layout = self._apply_fixed_layout_guard(
                modules, analysis_report, treat_as_fixed_layout=treat_as_fixed_layout
            )
            if skipped_for_layout:
                self.log(
                    f"Fixed-layout book detected -- skipping: {', '.join(skipped_for_layout)} "
                    f"(see [Fixed-Layout EPUB Detected] above)"
                )
                self.log("")

            if not modules:
                self.log("No repair modules are enabled in the config. Nothing to do.")
                return

            reports_by_module, pass_num = self._run_repair_passes(
                book, modules, analyzer, analysis_report, max_passes=max_passes
            )

            # The cache existed to hand this run's findings to the repair
            # modules above -- once they've all had their turn, it's just
            # a leftover file sitting next to the book, so clean it up.
            cache_file.unlink(missing_ok=True)

            self.log("")
            if pass_num > 1:
                self.log(f"(completed in {pass_num} pass(es))\n")
            self._print_repair_summary(list(reports_by_module.values()), details=details)

            if dry_run:
                self.log("\nDry run complete.")
                return
            writer = EPUBWriter()
            writer.save(book, output)
            self.log(f"\nSaved: {output}")
            self._sync_metadata_opf(analysis_report)
            self._sync_metadata_db(analysis_report)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)