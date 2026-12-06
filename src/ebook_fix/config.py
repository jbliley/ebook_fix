"""
ebook_fix.config

Loads and validates the fixer configuration, which controls which
repair modules -- and which individual fix inside each module -- are
enabled. The config file is TOML; see DEFAULT_CONFIG_TEXT below (also
written out by `cli.py init-config`) for a fully-commented example.

If no config file is found or specified, every fix defaults to ON,
matching the project's "all on by default" behavior.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

DEFAULT_CONFIG_FILENAME = "ebook_fix.toml"


# ---------------------------------------------------------------------
# Per-module config
# ---------------------------------------------------------------------

@dataclass(slots=True)
class ParagraphRepairConfig:
    enabled: bool = True
    fix_empty_paragraphs: bool = True
    # Instead of deleting a blank paragraph that sits between two
    # paragraphs of story text, turn it into a centered "* * *" scene
    # break (only in books where such gaps are rare).
    convert_spacers_to_scene_breaks: bool = True
    fix_watermark_junk: bool = True
    fix_mid_sentence_splits: bool = True


@dataclass(slots=True)
class LineBreakRepairConfig:
    enabled: bool = True
    # Remove a <br/> sitting at the very start or end of a paragraph or
    # heading in the main story (shows up as an extra blank line between
    # paragraphs). A <br/> in the middle of a paragraph is never touched.
    remove_stray_breaks: bool = True


@dataclass(slots=True)
class ImageRepairConfig:
    enabled: bool = True
    fix_broken_images: bool = True
    report_missing_manifest_images: bool = True


@dataclass(slots=True)
class EPUB3UpgradeConfig:
    enabled: bool = True


@dataclass(slots=True)
class ChapterMarkupConfig:
    enabled: bool = True


@dataclass(slots=True)
class ChapterTitleCleanupConfig:
    enabled: bool = True
    # A heading in the middle of a chapter that was cut into its own
    # file and got its own contents entry. Moved back into the chapter
    # before it, and the contents entry is removed.
    merge_false_chapters: bool = True
    # Make the hyphen spacing in numbered chapter titles consistent
    # ("9 - The Lull" vs "9-The Lull").
    standardize_title_separators: bool = True
    # "auto" follows whichever style most titles in the book already
    # use (a tie goes to spaced). "spaced" forces "9 - The Lull",
    # "tight" forces "9-The Lull".
    separator_style: str = "auto"


@dataclass(slots=True)
class DeadLinkConfig:
    enabled: bool = True
    # Point a dead link at the table of contents entry whose label
    # matches the link text (exactly one match), or else at the one
    # chapter whose opening heading is the link text, instead of
    # removing it.
    repoint_from_contents: bool = True
    # Fix a link to a spot (#something) that does not exist.
    fix_missing_anchors: bool = True


@dataclass(slots=True)
class TocCleanupConfig:
    enabled: bool = True
    # A file in the reading order with nothing in it at all, that
    # nothing links to. Dropped, along with its contents entries.
    remove_empty_pages: bool = True
    # An entry nested under an identical entry for the same file
    # ("Contents" inside "Contents").
    collapse_duplicate_entries: bool = True
    # An entry with no label, which readers show as a raw file path.
    fill_blank_labels: bool = True


@dataclass(slots=True)
class TocGenerationConfig:
    enabled: bool = True
    # A contents page left after the last chapter (a conversion from MOBI
    # often does this) is moved to the front of the book.
    move_contents_to_front: bool = True


@dataclass(slots=True)
class WhitespaceRepairConfig:
    enabled: bool = True
    fix_leading_indent: bool = True
    fix_trailing_indent: bool = True
    fix_repeated_whitespace: bool = True
    fix_tabs: bool = True
    fix_space_before_punct: bool = True
    fix_missing_sentence_space: bool = True
    collapse_whitespace_only_nodes: bool = True
    fix_nonbreaking_spaces: bool = True
    fix_unicode_whitespace: bool = True
    fix_zero_width_whitespace: bool = True


@dataclass(slots=True)
class GutenbergRepairConfig:
    enabled: bool = True
    fix_front_matter: bool = True
    fix_back_matter: bool = True


@dataclass(slots=True)
class ExtraContentRemovalConfig:
    """Pages that are not part of the main book. Only plain
    advertisements are on by default; see
    ebook_fix/modules/extra_content_removal.py."""
    enabled: bool = True
    # How sure a page's label must be to be removed without a person
    # looking: "high" or "medium". A page labeled on the Review tab counts
    # as high.
    automatic_confidence: str = "high"
    # The same switch as gutenberg_repair.enabled, shown here so every
    # removal choice is in one place. Setting it here turns the
    # Gutenberg Boilerplate Removal module on or off.
    remove_gutenberg: bool = True
    remove_advertisements: bool = True
    remove_newsletter_signups: bool = False
    remove_teaser_chapters: bool = False
    remove_books_by_author: bool = False
    remove_about_author: bool = False
    remove_publisher_pages: bool = False
    # Parts of a page rather than whole pages (step 4): a one-line ad at the
    # bottom of a copyright page or the last chapter, and ad pictures.
    remove_ad_lines: bool = False
    remove_ad_pictures: bool = False
    # A credit left by the program that made the file at the very end of the
    # last chapter ("This file was created with BookDesigner program",
    # followed by an address, a date and the parser's name).
    remove_converter_credits: bool = True
    # Pages (file names) a person ticked "remove this page" for on the
    # Review tab. Set by the GUI for one Fix run; not a config file option.
    remove_pages: list = field(default_factory=list)


@dataclass(slots=True)
class EllipsisRepairConfig:
    enabled: bool = True
    # "unicode" replaces every ASCII ("...") and spaced (". . .")
    # ellipsis with the single Unicode ellipsis character (…) -- the
    # recommended default, since it's plain UTF-8 text (what an
    # EPUB's HTML content already is) and displays correctly on every
    # reading system. "ascii" instead cleans both shapes down to a
    # tidy three-dot "..." with no internal spaces, for anyone who
    # specifically wants to avoid the single character.
    target_style: str = "unicode"


@dataclass(slots=True)
class ApostropheRepairConfig:
    enabled: bool = True
    # "auto" (recommended) follows whichever apostrophe style the
    # book's own prose already favors, per typography.py's per-book
    # straight-vs-curly apostrophe counts, so a repaired contraction
    # matches the book instead of standing out. "straight" or "curly"
    # force that character regardless of what the book already has.
    target_style: str = "auto"


@dataclass(slots=True)
class SceneBreakRepairConfig:
    enabled: bool = True
    # Replace a genuine mid-chapter <hr> (real content on both sides
    # before hitting the next chapter boundary or file edge) with a
    # centered "* * *" -- the conventional ebook rendering of a scene
    # divider, since a literal horizontal rule reads as a leftover
    # web-page artifact to most readers.
    replace_mid_chapter: bool = True
    # Remove an <hr> that sits at a chapter edge outright -- it's
    # redundant with a boundary that's already marked some other way
    # (a heading, a page break), not a real scene break.
    remove_chapter_edge: bool = True


@dataclass(slots=True)
class SceneOpenerConfig:
    enabled: bool = True


@dataclass(slots=True)
class SceneMarkerConfig:
    enabled: bool = True


@dataclass(slots=True)
class DivParagraphConfig:
    enabled: bool = True


@dataclass(slots=True)
class BlockquoteParagraphConfig:
    enabled: bool = True


@dataclass(slots=True)
class OpeningQuoteConfig:
    enabled: bool = True


@dataclass(slots=True)
class ContentsPageConfig:
    enabled: bool = True


@dataclass(slots=True)
class UnusedCssConfig:
    enabled: bool = True


@dataclass(slots=True)
class ClassCleanupConfig:
    enabled: bool = True


@dataclass(slots=True)
class PageTitleConfig:
    enabled: bool = True


@dataclass(slots=True)
class QuoteStyleConfig:
    enabled: bool = True


@dataclass(slots=True)
class SpanCleanupConfig:
    enabled: bool = True


@dataclass(slots=True)
class BoldTextConfig:
    enabled: bool = True
    # The bold wrappers must cover at least this share of the book's body
    # text, and the body text must be at least min_chars long, before the
    # bold is treated as a conversion mistake and removed.
    min_share: float = 0.85
    min_chars: int = 3000


@dataclass(slots=True)
class ReaderSettingsConfig:
    enabled: bool = True


@dataclass(slots=True)
class LineHeightConfig:
    enabled: bool = True
    # A fixed line height below this multiple of the font size (1.2 is a
    # common one) is removed from body text so the reading app's own line
    # spacing applies. A line height at or above it is left as it is.
    min_line_height: float = 1.4


@dataclass(slots=True)
class BodyVariantConfig:
    enabled: bool = True


@dataclass(slots=True)
class StylesheetDedupeConfig:
    enabled: bool = True
    # Only a repeated stylesheet at least this many bytes long is moved.
    # Small rules that many converters stamp into every page (a 60-byte
    # @page rule, say) are not worth a new file.
    min_size: int = 1024


@dataclass(slots=True)
class JunkFileConfig:
    enabled: bool = True
    # Remove known leftover files (calibre_bookmarks.txt, .DS_Store,
    # Thumbs.db, desktop.ini, the __MACOSX folder).
    remove_known_junk: bool = True
    # Remove a picture that is a byte-for-byte copy of another picture in
    # the book (and point any page that shows it at the copy kept).
    remove_duplicate_images: bool = True
    # Remove a picture that nothing uses and that has exactly the declared
    # cover's pixel size (a leftover copy of the cover in another format).
    remove_unused_cover_copy: bool = True


@dataclass(slots=True)
class LostLetterConfig:
    enabled: bool = True


@dataclass(slots=True)
class HyphenLeftoverConfig:
    enabled: bool = True


@dataclass(slots=True)
class RecurringNameConfig:
    enabled: bool = True


@dataclass(slots=True)
class GluedWordConfig:
    enabled: bool = True


@dataclass(slots=True)
class ParagraphSpacingConfig:
    enabled: bool = True


@dataclass(slots=True)
class TextSizeConfig:
    enabled: bool = True
    # Also pull runs of text inside a paragraph (small caps and the like)
    # back toward the normal text size. A run shown at less than
    # inline_min or more than inline_max times the normal size is moved to
    # that limit.
    fix_inline_size: bool = True
    inline_min: float = 0.9
    inline_max: float = 1.1


@dataclass(slots=True)
class ExtraPageBreakConfig:
    enabled: bool = True


@dataclass(slots=True)
class HeaderSpacingConfig:
    enabled: bool = True
    # Blank lines kept under each chapter header, between the header and
    # the first paragraph: fewer than min_lines get topped up, more than
    # max_lines get cut down. A header that is an image, or that the
    # stylesheet already spaces, is left alone.
    min_lines: int = 2
    max_lines: int = 5
    # Blank lines added directly above each chapter header (0 turns it off).
    lines_before: int = 1
    # Restyle a plain-paragraph header (Prologue) like the other chapter headers.
    match_header_style: bool = True


@dataclass(slots=True)
class ParagraphIndentConfig:
    enabled: bool = False
    # How far the first line of each body paragraph is indented, as a CSS
    # length ("1.5em", "2em", "24px").
    indent: str = "1.5em"
    # Leave the first paragraph after a heading or a scene break flush left,
    # the way printed books do.
    flush_first_paragraph: bool = True


@dataclass(slots=True)
class RunningTitleRepairConfig:
    enabled: bool = True


@dataclass(slots=True)
class CoverRepairConfig:
    enabled: bool = True
    # Only ever runs when analysis found exactly one clearly-resolved,
    # existing, valid cover image -- see modules/cover_repair.py. Both
    # options below are no-ops otherwise, regardless of their own
    # setting.
    #
    # Add whichever of the EPUB2 <meta name="cover">/EPUB3
    # properties="cover-image" declarations is missing, or fix one
    # that disagrees with the other, so both point at the same image.
    sync_declarations: bool = True
    # Rename the cover file to ebook_fix's standard "cover.<ext>"
    # (extension matches the image's actual format, never converted),
    # updating the manifest and any chapter that displays it to match.
    standardize_filename: bool = True
    # Remove a page that holds nothing but a second copy of the cover
    # art, sitting near the real cover page (the reader would
    # otherwise show the cover twice).
    remove_duplicate_cover_page: bool = True
    # Point a cover <link> tag in a page header (e.g. Project Gutenberg's
    # rel="icon" type="image/x-cover") at the real cover when the file it
    # names no longer exists, as left behind by a renamed cover.
    fix_stale_links: bool = True


@dataclass(slots=True)
class IdentifierRepairConfig:
    enabled: bool = True


@dataclass(slots=True)
class TitleCleanupConfig:
    enabled: bool = True
    # Drop the author (and any series number) from a title that is really
    # a leftover filename, like "Kadrey, Richard - 01 Sandman Slim - Sandman Slim".
    strip_author_from_title: bool = True
    # Record the series name and number that title spelled out, when the
    # book has no series set yet.
    read_series_from_title: bool = True
    # Rewrite a "Last, First" author as "First Last" when something else
    # confirms it is a sort name stored as a display name.
    fix_author_order: bool = True
    # Take a series tag written inside the title ("Title (Series #3)",
    # "Series, Book 3 - Title") out of the title and record it as the
    # series, when the book has no series set yet. Needs an explicit
    # marker (#, Book, Vol) so ordinary parentheses are left alone.
    read_embedded_series: bool = True
    # Cut the HTML in the book summary down to paragraphs, line breaks,
    # bold and italic.
    simplify_summary_html: bool = True


@dataclass(slots=True)
class AuthorInitialsConfig:
    enabled: bool = True


@dataclass(slots=True)
class ColorRepairConfig:
    # Removes a hardcoded text `color` only where ebook_fix.color's
    # analysis is confident it's safe to: the confirmed body-text
    # class, the <body> element itself, or inline color set directly
    # on a main-narrative paragraph. Everything else (a pull-quote, a
    # character's dialogue color, anything outside the main narrative)
    # is left alone and reported instead -- see the "[Possible
    # Decorative Color]" section in the analyze output, and
    # ebook_fix.color's module docstring for the full reasoning. On by
    # default: forcing body text to a fixed color is a very common
    # conversion-tool artifact that actively fights a reading system's
    # own theme/night-mode, and the confident/review split already
    # keeps this from touching anything genuinely ambiguous.
    enabled: bool = True
    # Since 2026-10-28 Color Strip removes any color that reaches more
    # than a very small section of the book's text (see ebook_fix.color,
    # "Size rule"). True keeps a very small colored section (a few
    # words or lines) for review; False removes those too, so every
    # hardcoded text color goes except one paired with a background.
    keep_small_sections: bool = True


@dataclass(slots=True)
class FontRepairConfig:
    # Removes an embedded font-family declaration only where
    # ebook_fix.fonts's analysis is confident it's safe to -- the same
    # confident/review split ColorRepairConfig above uses, applied to
    # embedded fonts instead of hardcoded color: the confirmed
    # body-text class, the <body> element itself, or inline
    # font-family set directly on a main-narrative paragraph. Once
    # every usage of a given embedded font anywhere in the book turns
    # out confident, the @font-face rule and the font FILE itself
    # (manifest entry, and any META-INF/encryption.xml reference) are
    # removed too, letting the reading system's own font choice apply
    # instead. A font still used elsewhere (a heading, a pull-quote)
    # keeps its file and @font-face rule even while its confident
    # usages get stripped -- see ebook_fix.fonts's module docstring.
    # On by default for the same reason ColorRepairConfig is: an
    # embedded body-text font is a common conversion-tool artifact
    # that fights a reading system's own font choice, and the
    # confident/review split already keeps this from touching anything
    # genuinely ambiguous.
    enabled: bool = True


@dataclass(slots=True)
class FixedLayoutGuardConfig:
    # When ebook_fix.layout's analysis confirms a book (or an
    # individual page) is fixed-layout/pre-paginated -- via the
    # standard rendition:layout metadata, never a heuristic guess --
    # repair()/auto_fix() automatically drop Color Strip, Font Strip,
    # Paragraph Repair, Chapter Markup, TOC Generation, Scene Break
    # Repair, and Running Title Repair from the module list for that
    # run, and auto_fix() also skips its own automatic CSS class
    # consolidation. All of those assume ordinary reflowable prose and
    # would very likely damage a page where content is deliberately,
    # absolutely positioned over a background image -- see
    # ebook_fix.layout's module docstring. Metadata, identifier, cover,
    # image, and EPUB3-upgrade repairs are unaffected; none of them
    # touch chapter content/styling. On by default for the same reason
    # every other confidence-gated protection here is: it only ever
    # fires on an unambiguous, spec-level declaration, never a guess --
    # a heuristic-only "possible fixed-layout" page is reported in the
    # analyze output instead (see "[Possible Fixed-Layout]") and never
    # auto-gated unless --treat-as-fixed-layout is passed explicitly.
    enabled: bool = True


@dataclass(slots=True)
class MetadataRepairConfig:
    enabled: bool = True
    # Also write the same confidently-resolved values back into the
    # Calibre metadata.opf sidecar (not just the EPUB itself), so the
    # correction persists outside this one repair run and shows up in
    # Calibre/Calibre-Web too. Only ever touches metadata.opf, never
    # metadata.db -- see modules/metadata_repair.py and
    # metadata/calibre_write.py.
    sync_calibre_opf: bool = True
    # Also write the same values into Calibre's own metadata.db via
    # the calibredb command-line tool, so Calibre's library view
    # reflects the correction without needing a re-scan. Off by
    # default -- unlike sync_calibre_opf above, this hasn't been
    # verified against a real Calibre library yet (needs calibredb on
    # the machine running this, and a live library to test against).
    # See the old metadata plan in git history and metadata/calibredb_write.py.
    sync_calibre_db: bool = False
    # Language the Metadata tab's "Use default language" button sets, for
    # books whose language is blank or undetermined: "system" (this
    # computer's language, English if it can't be told), a code such as
    # "en", or "off" to hide the button.
    default_language: str = "system"


@dataclass(slots=True)
class Config:
    epub3_upgrade: EPUB3UpgradeConfig = field(default_factory=EPUB3UpgradeConfig)
    paragraph_repair: ParagraphRepairConfig = field(default_factory=ParagraphRepairConfig)
    linebreak_repair: LineBreakRepairConfig = field(default_factory=LineBreakRepairConfig)
    chapter_markup: ChapterMarkupConfig = field(default_factory=ChapterMarkupConfig)
    chapter_title_cleanup: ChapterTitleCleanupConfig = field(default_factory=ChapterTitleCleanupConfig)
    toc_cleanup: TocCleanupConfig = field(default_factory=TocCleanupConfig)
    dead_link_repair: DeadLinkConfig = field(default_factory=DeadLinkConfig)
    toc_generation: TocGenerationConfig = field(default_factory=TocGenerationConfig)
    image_repair: ImageRepairConfig = field(default_factory=ImageRepairConfig)
    whitespace_repair: WhitespaceRepairConfig = field(default_factory=WhitespaceRepairConfig)
    gutenberg_repair: GutenbergRepairConfig = field(default_factory=GutenbergRepairConfig)
    extra_content_removal: ExtraContentRemovalConfig = field(default_factory=ExtraContentRemovalConfig)
    ellipsis_repair: EllipsisRepairConfig = field(default_factory=EllipsisRepairConfig)
    apostrophe_repair: ApostropheRepairConfig = field(default_factory=ApostropheRepairConfig)
    scene_break_repair: SceneBreakRepairConfig = field(default_factory=SceneBreakRepairConfig)
    scene_opener_repair: SceneOpenerConfig = field(default_factory=SceneOpenerConfig)
    scene_marker_repair: SceneMarkerConfig = field(default_factory=SceneMarkerConfig)
    body_variant_repair: BodyVariantConfig = field(default_factory=BodyVariantConfig)
    line_height_repair: LineHeightConfig = field(default_factory=LineHeightConfig)
    reader_settings_repair: ReaderSettingsConfig = field(default_factory=ReaderSettingsConfig)
    span_cleanup_repair: SpanCleanupConfig = field(default_factory=SpanCleanupConfig)
    bold_text_repair: BoldTextConfig = field(default_factory=BoldTextConfig)
    quote_style_repair: QuoteStyleConfig = field(default_factory=QuoteStyleConfig)
    page_title_repair: PageTitleConfig = field(default_factory=PageTitleConfig)
    class_cleanup_repair: ClassCleanupConfig = field(default_factory=ClassCleanupConfig)
    unused_css_repair: UnusedCssConfig = field(default_factory=UnusedCssConfig)
    div_paragraph_repair: DivParagraphConfig = field(default_factory=DivParagraphConfig)
    blockquote_paragraph_repair: BlockquoteParagraphConfig = field(default_factory=BlockquoteParagraphConfig)
    opening_quote_repair: OpeningQuoteConfig = field(default_factory=OpeningQuoteConfig)
    contents_page_expand: ContentsPageConfig = field(default_factory=ContentsPageConfig)
    stylesheet_dedupe_repair: StylesheetDedupeConfig = field(default_factory=StylesheetDedupeConfig)
    junk_file_repair: JunkFileConfig = field(default_factory=JunkFileConfig)
    lost_letter_repair: LostLetterConfig = field(default_factory=LostLetterConfig)
    hyphen_leftover_repair: HyphenLeftoverConfig = field(default_factory=HyphenLeftoverConfig)
    recurring_name_repair: RecurringNameConfig = field(default_factory=RecurringNameConfig)
    glued_word_repair: GluedWordConfig = field(default_factory=GluedWordConfig)
    paragraph_spacing_repair: ParagraphSpacingConfig = field(default_factory=ParagraphSpacingConfig)
    paragraph_indent_repair: ParagraphIndentConfig = field(default_factory=ParagraphIndentConfig)
    header_spacing_repair: HeaderSpacingConfig = field(default_factory=HeaderSpacingConfig)
    text_size_repair: TextSizeConfig = field(default_factory=TextSizeConfig)
    extra_page_break_repair: ExtraPageBreakConfig = field(default_factory=ExtraPageBreakConfig)
    cover_repair: CoverRepairConfig = field(default_factory=CoverRepairConfig)
    running_title_repair: RunningTitleRepairConfig = field(default_factory=RunningTitleRepairConfig)
    metadata_repair: MetadataRepairConfig = field(default_factory=MetadataRepairConfig)
    identifier_repair: IdentifierRepairConfig = field(default_factory=IdentifierRepairConfig)
    title_cleanup: TitleCleanupConfig = field(default_factory=TitleCleanupConfig)
    author_initials: AuthorInitialsConfig = field(default_factory=AuthorInitialsConfig)
    color_repair: ColorRepairConfig = field(default_factory=ColorRepairConfig)
    font_repair: FontRepairConfig = field(default_factory=FontRepairConfig)
    fixed_layout_guard: FixedLayoutGuardConfig = field(default_factory=FixedLayoutGuardConfig)


# ---------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------

def default_config_path() -> Path:
    return Path.cwd() / DEFAULT_CONFIG_FILENAME


def load_config(path: str | Path | None = None) -> Config:
    """
    Build a Config, optionally overridden by a TOML file.

    - If `path` is given, it must exist (raises FileNotFoundError otherwise).
    - If `path` is None, looks for ./ebook_fix.toml in the current
      directory. If that isn't there either, every fix stays enabled
      (the built-in defaults).
    """
    config = Config()

    if path is None:
        candidate = default_config_path()
        if not candidate.exists():
            return config
        path = candidate
    else:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, "rb") as f:
        data = tomllib.load(f)

    modules = data.get("modules", {})
    _apply_module_toggle(config.epub3_upgrade, modules, "epub3_upgrade")
    _apply_module_toggle(config.paragraph_repair, modules, "paragraph_repair")
    _apply_module_toggle(config.linebreak_repair, modules, "linebreak_repair")
    _apply_module_toggle(config.chapter_markup, modules, "chapter_markup")
    _apply_module_toggle(config.chapter_title_cleanup, modules, "chapter_title_cleanup")
    _apply_module_toggle(config.toc_cleanup, modules, "toc_cleanup")
    _apply_module_toggle(config.dead_link_repair, modules, "dead_link_repair")
    _apply_module_toggle(config.toc_generation, modules, "toc_generation")
    _apply_module_toggle(config.image_repair, modules, "image_repair")
    _apply_module_toggle(config.whitespace_repair, modules, "whitespace_repair")
    _apply_module_toggle(config.gutenberg_repair, modules, "gutenberg_repair")
    _apply_module_toggle(config.extra_content_removal, modules, "extra_content_removal")
    _apply_module_toggle(config.ellipsis_repair, modules, "ellipsis_repair")
    _apply_module_toggle(config.apostrophe_repair, modules, "apostrophe_repair")
    _apply_module_toggle(config.scene_break_repair, modules, "scene_break_repair")
    _apply_module_toggle(config.scene_opener_repair, modules, "scene_opener_repair")
    _apply_module_toggle(config.scene_marker_repair, modules, "scene_marker_repair")
    _apply_module_toggle(config.body_variant_repair, modules, "body_variant_repair")
    _apply_module_toggle(config.line_height_repair, modules, "line_height_repair")
    _apply_module_toggle(config.reader_settings_repair, modules, "reader_settings_repair")
    _apply_module_toggle(config.span_cleanup_repair, modules, "span_cleanup_repair")
    _apply_module_toggle(config.bold_text_repair, modules, "bold_text_repair")
    _apply_module_toggle(config.quote_style_repair, modules, "quote_style_repair")
    _apply_module_toggle(config.page_title_repair, modules, "page_title_repair")
    _apply_module_toggle(config.class_cleanup_repair, modules, "class_cleanup_repair")
    _apply_module_toggle(config.unused_css_repair, modules, "unused_css_repair")
    _apply_module_toggle(config.div_paragraph_repair, modules, "div_paragraph_repair")
    _apply_module_toggle(config.blockquote_paragraph_repair, modules, "blockquote_paragraph_repair")
    _apply_module_toggle(config.contents_page_expand, modules, "contents_page_expand")
    _apply_module_toggle(config.opening_quote_repair, modules, "opening_quote_repair")
    _apply_module_toggle(config.stylesheet_dedupe_repair, modules, "stylesheet_dedupe_repair")
    _apply_module_toggle(config.junk_file_repair, modules, "junk_file_repair")
    _apply_module_toggle(config.lost_letter_repair, modules, "lost_letter_repair")
    _apply_module_toggle(config.hyphen_leftover_repair, modules, "hyphen_leftover_repair")
    _apply_module_toggle(config.recurring_name_repair, modules, "recurring_name_repair")
    _apply_module_toggle(config.glued_word_repair, modules, "glued_word_repair")
    _apply_module_toggle(config.paragraph_spacing_repair, modules, "paragraph_spacing_repair")
    _apply_module_toggle(config.paragraph_indent_repair, modules, "paragraph_indent_repair")
    _apply_module_toggle(config.header_spacing_repair, modules, "header_spacing_repair")
    _apply_module_toggle(config.text_size_repair, modules, "text_size_repair")
    _apply_module_toggle(config.extra_page_break_repair, modules, "extra_page_break_repair")
    _apply_module_toggle(config.cover_repair, modules, "cover_repair")
    _apply_module_toggle(config.running_title_repair, modules, "running_title_repair")
    _apply_module_toggle(config.metadata_repair, modules, "metadata_repair")
    _apply_module_toggle(config.title_cleanup, modules, "title_cleanup")
    _apply_module_toggle(config.identifier_repair, modules, "identifier_repair")
    _apply_module_toggle(config.color_repair, modules, "color_repair")
    _apply_module_toggle(config.font_repair, modules, "font_repair")
    _apply_module_toggle(config.fixed_layout_guard, modules, "fixed_layout_guard")

    _apply_section(config.epub3_upgrade, "epub3_upgrade", data.get("epub3_upgrade", {}))
    _apply_section(config.paragraph_repair, "paragraph_repair", data.get("paragraph_repair", {}))
    _apply_section(config.linebreak_repair, "linebreak_repair", data.get("linebreak_repair", {}))
    _apply_section(config.chapter_markup, "chapter_markup", data.get("chapter_markup", {}))
    _apply_section(config.chapter_title_cleanup, "chapter_title_cleanup", data.get("chapter_title_cleanup", {}))
    _apply_section(config.toc_cleanup, "toc_cleanup", data.get("toc_cleanup", {}))
    _apply_section(config.dead_link_repair, "dead_link_repair", data.get("dead_link_repair", {}))
    _apply_section(config.toc_generation, "toc_generation", data.get("toc_generation", {}))
    _apply_section(config.image_repair, "image_repair", data.get("image_repair", {}))
    _apply_section(config.whitespace_repair, "whitespace_repair", data.get("whitespace_repair", {}))
    _apply_section(config.gutenberg_repair, "gutenberg_repair", data.get("gutenberg_repair", {}))
    _apply_section(config.extra_content_removal, "extra_content_removal", data.get("extra_content_removal", {}))
    _apply_section(config.ellipsis_repair, "ellipsis_repair", data.get("ellipsis_repair", {}))
    _apply_section(config.apostrophe_repair, "apostrophe_repair", data.get("apostrophe_repair", {}))
    _apply_section(config.scene_break_repair, "scene_break_repair", data.get("scene_break_repair", {}))
    _apply_section(config.scene_opener_repair, "scene_opener_repair", data.get("scene_opener_repair", {}))
    _apply_section(config.scene_marker_repair, "scene_marker_repair", data.get("scene_marker_repair", {}))
    _apply_section(config.body_variant_repair, "body_variant_repair", data.get("body_variant_repair", {}))
    _apply_section(config.line_height_repair, "line_height_repair", data.get("line_height_repair", {}))
    _apply_section(config.reader_settings_repair, "reader_settings_repair", data.get("reader_settings_repair", {}))
    _apply_section(config.span_cleanup_repair, "span_cleanup_repair", data.get("span_cleanup_repair", {}))
    _apply_section(config.bold_text_repair, "bold_text_repair", data.get("bold_text_repair", {}))
    _apply_section(config.quote_style_repair, "quote_style_repair", data.get("quote_style_repair", {}))
    _apply_section(config.page_title_repair, "page_title_repair", data.get("page_title_repair", {}))
    _apply_section(config.class_cleanup_repair, "class_cleanup_repair", data.get("class_cleanup_repair", {}))
    _apply_section(config.unused_css_repair, "unused_css_repair", data.get("unused_css_repair", {}))
    _apply_section(config.div_paragraph_repair, "div_paragraph_repair", data.get("div_paragraph_repair", {}))
    _apply_section(config.blockquote_paragraph_repair, "blockquote_paragraph_repair", data.get("blockquote_paragraph_repair", {}))
    _apply_section(config.contents_page_expand, "contents_page_expand", data.get("contents_page_expand", {}))
    _apply_section(config.opening_quote_repair, "opening_quote_repair", data.get("opening_quote_repair", {}))
    _apply_section(config.stylesheet_dedupe_repair, "stylesheet_dedupe_repair", data.get("stylesheet_dedupe_repair", {}))
    _apply_section(config.junk_file_repair, "junk_file_repair", data.get("junk_file_repair", {}))
    _apply_section(config.lost_letter_repair, "lost_letter_repair", data.get("lost_letter_repair", {}))
    _apply_section(config.hyphen_leftover_repair, "hyphen_leftover_repair", data.get("hyphen_leftover_repair", {}))
    _apply_section(config.recurring_name_repair, "recurring_name_repair", data.get("recurring_name_repair", {}))
    _apply_section(config.glued_word_repair, "glued_word_repair", data.get("glued_word_repair", {}))
    _apply_section(config.paragraph_spacing_repair, "paragraph_spacing_repair", data.get("paragraph_spacing_repair", {}))
    _apply_section(config.paragraph_indent_repair, "paragraph_indent_repair", data.get("paragraph_indent_repair", {}))
    _apply_section(config.header_spacing_repair, "header_spacing_repair", data.get("header_spacing_repair", {}))
    _apply_section(config.text_size_repair, "text_size_repair", data.get("text_size_repair", {}))
    _apply_section(config.extra_page_break_repair, "extra_page_break_repair", data.get("extra_page_break_repair", {}))
    _apply_section(config.cover_repair, "cover_repair", data.get("cover_repair", {}))
    _apply_section(config.running_title_repair, "running_title_repair", data.get("running_title_repair", {}))
    _apply_section(config.metadata_repair, "metadata_repair", data.get("metadata_repair", {}))
    _apply_section(config.title_cleanup, "title_cleanup", data.get("title_cleanup", {}))
    _apply_section(config.identifier_repair, "identifier_repair", data.get("identifier_repair", {}))
    _apply_section(config.color_repair, "color_repair", data.get("color_repair", {}))
    _apply_section(config.font_repair, "font_repair", data.get("font_repair", {}))
    if config.extra_content_removal.automatic_confidence not in ("high", "medium"):
        raise ValueError(
            f"Invalid extra_content_removal.automatic_confidence: {config.extra_content_removal.automatic_confidence!r} "
            '(must be "high" or "medium")'
        )

    # remove_gutenberg is the same switch as Gutenberg Boilerplate
    # Removal's own "enabled", shown in the extra-content group. Only an
    # explicit entry in that group changes anything.
    if "remove_gutenberg" in data.get("extra_content_removal", {}):
        config.gutenberg_repair.enabled = config.extra_content_removal.remove_gutenberg
    config.extra_content_removal.remove_gutenberg = config.gutenberg_repair.enabled

    if config.ellipsis_repair.target_style not in ("unicode", "ascii"):
        raise ValueError(
            f"Invalid ellipsis_repair.target_style: {config.ellipsis_repair.target_style!r} "
            '(must be "unicode" or "ascii")'
        )

    if config.chapter_title_cleanup.separator_style not in ("auto", "spaced", "tight"):
        raise ValueError(
            f"Invalid chapter_title_cleanup.separator_style: {config.chapter_title_cleanup.separator_style!r} "
            '(must be "auto", "spaced", or "tight")'
        )

    if config.apostrophe_repair.target_style not in ("auto", "straight", "curly"):
        raise ValueError(
            f"Invalid apostrophe_repair.target_style: {config.apostrophe_repair.target_style!r} "
            '(must be "auto", "straight", or "curly")'
        )

    # A module switched off in [modules] stays off, even if its own
    # section also carries `enabled = true` (a dozen sections do, and the
    # section is applied after the [modules] table, so it used to win and
    # the master switch silently did nothing). A module is on only if
    # neither place says off.
    for key, value in modules.items():
        section_config = getattr(config, key, None)
        if section_config is not None and hasattr(section_config, "enabled") and not value:
            section_config.enabled = False

    config.extra_content_removal.remove_gutenberg = config.gutenberg_repair.enabled
    return config


def _apply_module_toggle(section_config, modules_table, key) -> None:
    if key in modules_table:
        section_config.enabled = bool(modules_table[key])


def _apply_section(section_config, section_name, section_table) -> None:
    valid_keys = {f.name for f in fields(section_config)}
    for key, value in section_table.items():
        if key not in valid_keys:
            raise ValueError(
                f"Unknown config option '{key}' under [{section_name}]."
            )
        # Every option so far has been on/off, so this coerced
        # everything to bool. ellipsis_repair.target_style is the
        # first string-valued option -- coerce based on the field's
        # own default type instead of assuming bool, so existing
        # true/false options keep behaving exactly as before.
        current = getattr(section_config, key)
        if isinstance(current, bool):
            setattr(section_config, key, bool(value))
        else:
            setattr(section_config, key, value)


# ---------------------------------------------------------------------
# Generating a default config file
# ---------------------------------------------------------------------

DEFAULT_CONFIG_TEXT = """\
# ebook_fix configuration
#
# Controls which repair modules -- and which individual fix inside
# each module -- are turned on. Everything defaults to `true`
# (enabled). Set anything to `false` to skip it.
#
# Delete this file (or pass no --config flag) to run with every fix
# enabled.

[modules]
epub3_upgrade = true
paragraph_repair = true
linebreak_repair = true
chapter_markup = true
chapter_title_cleanup = true
toc_cleanup = true
dead_link_repair = true
toc_generation = true
image_repair = true
whitespace_repair = true
gutenberg_repair = true
extra_content_removal = true
ellipsis_repair = true
apostrophe_repair = true
scene_break_repair = true
scene_opener_repair = true
scene_marker_repair = true
body_variant_repair = true
line_height_repair = true
reader_settings_repair = true
span_cleanup_repair = true
bold_text_repair = true
quote_style_repair = true
page_title_repair = true
class_cleanup_repair = true
unused_css_repair = true
div_paragraph_repair = true
blockquote_paragraph_repair = true
opening_quote_repair = true
contents_page_expand = true
stylesheet_dedupe_repair = true
junk_file_repair = true
lost_letter_repair = true
hyphen_leftover_repair = true
recurring_name_repair = true
glued_word_repair = true
paragraph_spacing_repair = true
paragraph_indent_repair = false
header_spacing_repair = true
text_size_repair = true
extra_page_break_repair = true
cover_repair = true
running_title_repair = true
metadata_repair = true
title_cleanup = true
identifier_repair = true
color_repair = true
font_repair = true
fixed_layout_guard = true

# ---------------------------------------------------------------------
# EPUB 3 Upgrade
# ---------------------------------------------------------------------
[epub3_upgrade]

# Upgrade EPUB 2.x (or older Open Packaging Format) books to EPUB 3:
# bumps the package version, adds the required dcterms:modified
# metadata entry, and generates an EPUB 3 Navigation Document. Runs
# first, before every other repair module. The existing NCX is left
# in place for backwards compatibility with EPUB2-only readers.
enabled = true

# ---------------------------------------------------------------------
# Paragraph Repair
# ---------------------------------------------------------------------
[paragraph_repair]

# Remove leftover empty <p></p> tags (conversion artifacts).
fix_empty_paragraphs = true

# Instead of deleting a blank paragraph that sits between two paragraphs
# of story text, turn it into a centered "* * *" scene break. Many books
# mark a scene change with a blank line, and deleting it joins the two
# scenes together. Only done when such blank lines are rare in the book
# (a book with one between most paragraphs is just padded, and those
# are still removed). Has no effect if fix_empty_paragraphs is false.
convert_spacers_to_scene_breaks = true

# Remove conversion-tool watermark/junk paragraphs
# (e.g. "Generated by ABC Amber LIT Converter").
fix_watermark_junk = true

# Merge paragraphs that were incorrectly split mid-sentence.
fix_mid_sentence_splits = true

# ---------------------------------------------------------------------
# Stray Line Break Removal
# ---------------------------------------------------------------------
[linebreak_repair]

# Remove a line break (<br/>) sitting at the very start or end of a
# paragraph or heading in the main story. These show up as an extra
# blank line between paragraphs. A line break in the middle of a
# paragraph is never touched.
remove_stray_breaks = true

# ---------------------------------------------------------------------
# Chapter Markup
# ---------------------------------------------------------------------
[chapter_markup]

# Wrap each confirmed chapter (see the chapter-detection scan in the
# analysis output) in its own <section epub:type="chapter">, with a
# page break before it. Only chapters the detector is confident about
# get split; weak/ambiguous candidates are left alone.
enabled = true

# ---------------------------------------------------------------------
# Chapter Title Cleanup
# ---------------------------------------------------------------------
[chapter_title_cleanup]

# A heading in the middle of a chapter that the book's original
# conversion cut into its own file, giving it its own table of
# contents entry. Only acted on when the numbered chapters on either
# side of the entry count straight through it (2, then the heading,
# then 3). The text is moved back onto the end of the chapter before
# it and the contents entry is removed.
merge_false_chapters = true

# Make the hyphen spacing in numbered chapter titles consistent
# ("9 - The Lull" vs "9-The Lull"), in the chapter heading and in
# every table of contents.
standardize_title_separators = true

# Which spacing to standardize on. "auto" follows whichever style most
# titles in the book already use (a tie goes to spaced). "spaced"
# forces "9 - The Lull". "tight" forces "9-The Lull".
separator_style = "auto"

# ---------------------------------------------------------------------
# TOC Cleanup
# ---------------------------------------------------------------------
[toc_cleanup]

# Drop a file from the reading order when it holds nothing at all (no
# text, no pictures) and nothing links to it, along with its table of
# contents entries. If that empty file stood in for the cover and the
# book has a real cover page outside the reading order, the cover page
# takes its place. Anything blocked is left alone and reported.
remove_empty_pages = true

# Remove a contents entry nested under an identical entry for the same
# file ("Contents" inside "Contents"). Anything nested under the
# duplicate moves up to the parent.
collapse_duplicate_entries = true

# Give a contents entry with no label a readable one (the first heading
# in the file, or "Parent (Part 2)", or "Section 3") instead of leaving
# readers to show a raw file path.
fill_blank_labels = true

# ---------------------------------------------------------------------
# Dead Link Cleanup
# ---------------------------------------------------------------------
[dead_link_repair]

# A link in the book's text to a file that is not in the book (a
# Contents page written for a deleted layout, say) is pointed at the
# table of contents entry whose label matches the link's text, when
# there is exactly one such entry, or else at the one chapter whose
# opening heading is the link's text (ignoring case, punctuation and a
# leading "Chapter"). Otherwise the link is removed and its text is kept.
repoint_from_contents = true

# A link to a spot (#something) that does not exist: a link into another
# file keeps going to that file, and a link to a spot on its own page is
# removed.
fix_missing_anchors = true

# ---------------------------------------------------------------------
# TOC Generation
# ---------------------------------------------------------------------
[toc_generation]

# For a book with no NCX and no EPUB3 nav document with any TOC
# entries at all, generate one from the book's detected chapter
# structure: a toc.ncx always, plus a nav.xhtml too if the book is
# EPUB3 and doesn't have one yet. A book with even a sparse or broken
# existing TOC is left alone -- this only ever fires when there's
# genuinely nothing there to begin with. The one exception is a book
# whose own table of contents is only missing a few numbered chapters
# (the dedication shares a page with Chapter One, so the list starts at
# Two): that table is rebuilt from the detected chapters, and the book's
# own contents page gets the missing lines too.
enabled = true

# A contents page that sits after the last chapter (conversions from
# MOBI often leave it there) is moved to the front of the book, before the
# first chapter. Only the reading order changes.
move_contents_to_front = true

# ---------------------------------------------------------------------
# Image Repair
# ---------------------------------------------------------------------
[image_repair]

# Remove <img> tags in chapters whose file doesn't exist in the EPUB.
fix_broken_images = true

# Report (not fixed yet) manifest entries pointing at missing images.
report_missing_manifest_images = true

# ---------------------------------------------------------------------
# Whitespace Normalizer
# ---------------------------------------------------------------------
[whitespace_repair]

# Cleans up leading/trailing indentation, repeated whitespace, tabs,
# space before punctuation, and clearly missing spaces after sentence
# punctuation -- all DOM-aware, so pre/code/script/style/svg/math
# content is never touched. See the analysis output for a category
# breakdown before turning this off.
enabled = true

# Remove leading whitespace/indentation at the start of a text node.
fix_leading_indent = true

# Remove trailing whitespace/indentation at the end of a text node.
fix_trailing_indent = true

# Collapse runs of 2+ whitespace characters (anywhere, not just at
# the edges) down to a single space.
fix_repeated_whitespace = true

# Treat tab characters as whitespace at all. Turning this off leaves
# every tab untouched -- not just unconverted, but invisible to every
# other option above too, so a tab is never stripped or collapsed.
fix_tabs = true

# Remove a stray space/tab sitting directly before a punctuation mark
# (" ,text" -> ",text").
fix_space_before_punct = true

# Insert a missing space after . / ! / ? / , / ; / : where a new word
# or sentence clearly starts with no space at all. Narrow and
# conservative -- see the module docstring in ebook_fix/whitespace.py
# for exactly what it will and won't touch (things like "3.14",
# "U.S.A.", and "Mr.Smith" are deliberately left alone).
fix_missing_sentence_space = true

# Collapse a text/tail node that's nothing but whitespace down to a
# single space. Never deletes one outright, even between two
# block-level tags -- see the module docstring, "Standalone
# whitespace-only nodes", for why that's the safe default.
collapse_whitespace_only_nodes = true

# Replace a non-breaking space (U+00A0) with an ordinary space.
fix_nonbreaking_spaces = true

# Replace other Unicode space characters (en/em space, thin space,
# ideographic space, and similar Zs/Zl/Zp-category characters) with an
# ordinary space. Doesn't affect the non-breaking space above -- that
# has its own switch since it's the far more common case.
fix_unicode_whitespace = true

# Remove invisible zero-width characters that sometimes turn up as
# conversion artifacts (zero-width space, word joiner, and a stray
# byte-order-mark sitting inside the text itself, not the one at the
# very start of a file, which the EPUB reader already handles
# separately).
fix_zero_width_whitespace = true

# ---------------------------------------------------------------------
# Gutenberg Boilerplate Removal
# ---------------------------------------------------------------------
[gutenberg_repair]

# Remove the standard Project Gutenberg front disclaimer, wherever
# ebook_fix.gutenberg found it. Always a subtree cut (the disclaimer
# shares its file with real content in every conversion style seen so
# far) -- see the module docstring in
# ebook_fix/modules/gutenberg_repair.py for exactly what does and
# doesn't get swept.
fix_front_matter = true

# Remove the standard Project Gutenberg back license, wherever
# ebook_fix.gutenberg found it, plus any further spine files that are
# nothing but leftover license text with no marker of their own. Drops
# the whole file when the marker's file is nothing but boilerplate,
# otherwise a subtree cut like the front matter above.
fix_back_matter = true

# ---------------------------------------------------------------------
# Extra Content Removal
# ---------------------------------------------------------------------
[extra_content_removal]

# Removes whole pages that are not part of the book itself. Only plain
# advertisements (and the Project Gutenberg boilerplate above) are on by
# default. Everything else is off until you turn it on. Pages that are
# part of the book (cover, title page, copyright, dedication, chapters,
# prologue, epilogue and so on) are never removed.
enabled = true

# How sure the program must be about a page before it removes it without
# anyone looking: "high" or "medium". A page you label on the Review tab
# always counts as sure.
automatic_confidence = "high"

# Same switch as gutenberg_repair above: the Project Gutenberg header and
# license.
remove_gutenberg = true

# Store and retailer ads, "buy now" pages, a publisher promoting its own
# catalog.
remove_advertisements = true

# "Sign up for our newsletter" and "follow the author" pages.
remove_newsletter_signups = false

# A preview of another book after the story ("Turn the page for a
# preview of ...").
remove_teaser_chapters = false

# "Also by" and "Books by" lists.
remove_books_by_author = false

# About the Author pages.
remove_about_author = false

# Publisher information and colophon pages.
remove_publisher_pages = false

# A one-line promotion at the bottom of a copyright page or the last
# chapter ("A free ebook from ...", "Generated by ... Converter, www...").
# Only that line is removed; the rest of the page stays.
remove_ad_lines = false

# Pictures that are advertisements: a picture named like an ad, with selling
# wording in its description, or linking out to a book retailer. A picture
# that is only a page of its own is removed with the page. A picture that
# only has a web address as its description is NOT treated as an ad (those
# are often the book's own illustrations).
remove_ad_pictures = false

# A credit left by the program that made the file, at the very end of the
# last chapter ("This file was created with BookDesigner program" and the
# address, date and parser name under it). Only those lines are removed.
remove_converter_credits = true

# ---------------------------------------------------------------------
# Ellipsis Normalizer
# ---------------------------------------------------------------------
[ellipsis_repair]

# Normalize both a plain three-dot ASCII ellipsis ("...") and a
# spaced-dot ellipsis (". . .") to the same target style below.
enabled = true

# "unicode" (recommended) replaces both shapes with the single
# Unicode ellipsis character (…). It's plain UTF-8 text, which is
# what an EPUB's HTML content already is, so it displays correctly on
# every reading system. "ascii" instead cleans both shapes down to a
# tidy three-dot "..." with no internal spaces, for anyone who
# specifically wants to avoid the single character.
target_style = "unicode"

# ---------------------------------------------------------------------
# Apostrophe Repair
# ---------------------------------------------------------------------
# Embedded Stylesheet Consolidation
# ---------------------------------------------------------------------
[stylesheet_dedupe_repair]

# Only a repeated stylesheet at least this many bytes long is moved. Small
# rules that many converters stamp into every page (a 60-byte @page rule,
# say) are not worth a new file.
min_size = 1024

# When a book pastes the same stylesheet into the top of several of its
# files (a 42 KB block copied into 12 pages, say), it is moved into one
# shared stylesheet file and each page links to it instead. A block that
# only one file has, that differs between files, or that refers to other
# files from several folders is left alone.

# ---------------------------------------------------------------------
# Junk File Removal
# ---------------------------------------------------------------------
[junk_file_repair]

# Remove leftover files that do not belong in a finished book:
# calibre_bookmarks.txt, .DS_Store, Thumbs.db, desktop.ini and the
# __MACOSX folder. Nothing else in META-INF is ever touched.
remove_known_junk = true

# Remove a picture that is a byte-for-byte copy of another picture in the
# book. The declared cover (or else the copy the book uses) is kept; a page
# that shows the removed copy is pointed at the kept one. A copy used from a
# stylesheet or link is left alone.
remove_duplicate_images = true

# Remove a picture that nothing refers to at all and that has exactly the
# declared cover's width and height (a leftover copy of the cover saved in
# another format, so not an exact copy). Nothing else unused is touched.
remove_unused_cover_copy = true

# ---------------------------------------------------------------------
# Lost Letter Repair
# ---------------------------------------------------------------------
[lost_letter_repair]

# No options: turn this module on or off in the [modules] list above.
# Puts back an "l" a bad scan or conversion lost before a final "s"
# ("hil s" to "hills"). It only acts when the first piece is not a word on
# its own and the repaired word is in the English word list. A book where
# every "ll" was turned into "l " is repaired throughout.

# ---------------------------------------------------------------------
# Mid-Word Hyphen Repair
# ---------------------------------------------------------------------
[hyphen_leftover_repair]

# No options: turn this module on or off in the [modules] list above.
# Joins a word left split by a line-break hyphen ("colum-barium") when the
# book itself shows the joined word ("columbarium") is how it is normally
# spelled. A real compound ("well-known"), a hyphen after a prefix
# ("re-enter"), a heading and anything the book does not back up are left
# alone.

# ---------------------------------------------------------------------
# Recurring Name Repair
# ---------------------------------------------------------------------
[recurring_name_repair]

# No options: turn this module on or off in the [modules] list above.
# Fixes a name that a bad scan spelled wrongly in a few places ("Readier"
# for "Reacher") when the book itself uses the correct name far more often.
# Names are found from how the book writes them (capitalized in the middle
# of sentences, never in lowercase), so nothing has to be typed in. A word
# that is also an ordinary word in the book ("Clock" for "Glock"), a name
# that appears only a few times and anything the book does not back up are
# left alone and only listed in the analysis for you to check.

# ---------------------------------------------------------------------
# Glued Word Repair
# ---------------------------------------------------------------------
[glued_word_repair]

# No options: turn this module on or off in the [modules] list above.
# Puts the space back in two words a bad scan ran together ("thedoor",
# "hisguns", "aboutfive") when the book itself writes both pieces as words
# many times and the glued form only once or twice. Only small common words
# such as "the", "his", "and" and "from" count as one of the pieces, so real
# compounds ("fireplace", "nighttime") are never split.

# ---------------------------------------------------------------------
# Paragraph Spacing
# ---------------------------------------------------------------------
[paragraph_spacing_repair]

# No options: turn this module on or off in the [modules] list above.
# When a book's main body-text style has BOTH an indent and a gap between
# paragraphs (an indent and a blank gap both say "new paragraph"), the gap
# is removed and the indent kept. Books that are indented with no gap, or
# spaced with no indent, are left alone, and the space under chapter
# headers is kept exactly as it was.

# ---------------------------------------------------------------------
# Text Size
# ---------------------------------------------------------------------
[text_size_repair]

# Fixes text that shows far too large (or small) in reading apps that
# ignore the size set on the page body, because the book sizes its text
# in two layers that only work together (for example a body size of
# 0.41667em with 1.8em on every span of text). Stylesheet-only, and does
# nothing when the stylesheet is too unusual to be sure.
enabled = true

# Also finds runs of text inside a paragraph (small caps and the like)
# that show far smaller or larger than the normal text, such as 0.556em
# on a name in capitals, and moves them to the nearest limit below. Only
# acts when every use of that size is a run inside normal-sized text.
fix_inline_size = true

# A run shown at less than inline_min or more than inline_max times the
# normal text size is moved to that limit (0.9 and 1.1 by default).
inline_min = 0.9
inline_max = 1.1

# ---------------------------------------------------------------------
# Extra Page Break Removal
# ---------------------------------------------------------------------
[extra_page_break_repair]

# Removes a forced page break that can only add an empty page: every
# file already starts on a new page, so a break with nothing visible
# between it and the start (or end) of its file shows up as a blank page
# before the chapter. Only the break itself is removed from the style;
# a break that follows visible text is never touched.
enabled = true

# ---------------------------------------------------------------------
# Chapter Header Spacing
# ---------------------------------------------------------------------
[header_spacing_repair]

# Keeps a visible gap under each chapter header (between the header and
# the first paragraph). Fewer blank lines than min_lines get topped up to
# min_lines; more than max_lines get cut down to max_lines. A header that
# is an image, or that the stylesheet already spaces, is left alone.
min_lines = 2
max_lines = 5
# Blank lines added directly above each chapter header (0 turns it off).
lines_before = 1
# Restyle a header that looks like body text (a Prologue) to match the
# other chapter headers.
match_header_style = true

# ---------------------------------------------------------------------
# Paragraph Indent
# ---------------------------------------------------------------------
[paragraph_indent_repair]

# When a book's main body-text style has NO indent and NO gap between
# paragraphs (a wall of text, as in many converted FB2 books), a first-line
# indent is added to show where each paragraph starts. Books that already
# indent, or that put a gap between paragraphs, are left alone, and so is
# any book where the stylesheet is too unusual to be sure.

# How far the first line is indented: a CSS length such as "1.5em" or "2em".
indent = "1.5em"

# Leave the first paragraph after a heading or a scene break flush left,
# the way printed books do. Set to false to indent every paragraph.
flush_first_paragraph = true

# ---------------------------------------------------------------------
# Scene Opener Markers
# ---------------------------------------------------------------------
[scene_opener_repair]

# No options: turn this module on or off in the [modules] list above.
# When on, a scene change that has no visible marker, only an opening in
# capitals ("THERE'S AN UNLIT parking lot behind ..."), gets a centered
# "* * *" in front of it. It only acts when the book clearly uses such
# openers as scene markers (at least five, rare among the paragraphs, all
# styled alike and unlike ordinary paragraphs), and never on the first
# thing in a file or right under a chapter header, rule, marker or blank
# spacer line.

# ---------------------------------------------------------------------
# Scene Break Markers
# ---------------------------------------------------------------------
[scene_marker_repair]

# No options: turn this module on or off in the [modules] list above.
# When on, a paragraph that holds only break ornaments ("# # #", "###",
# "***", "- - -", a row of dashes) becomes a centered "* * *" with a blank
# line above and below, and a "* * *" made by another module gets the same
# spacing. Anything with a letter or digit in it, a heading, a picture, and
# a one or two glyph ornament are left alone.
# A book that already marks its scene changes with its own row of symbols
# ("∞ ∞ ∞ ∞ ∞", used at least twice) keeps that marker: every scene break
# the tool adds or tidies uses it instead of "* * *". A row of dashes or
# underscores never counts as the book's own marker.

# ---------------------------------------------------------------------
# Body Paragraph Look
# ---------------------------------------------------------------------
[body_variant_repair]

# No options: turn this module on or off in the [modules] list above.
# When on, paragraphs set in a copy of the book's main body class that
# differs only in line height or top/bottom spacing (for example 8
# paragraphs at a line height of 150% in a book set at 1.2) are switched
# to the main body class. A class used on more than a quarter as many
# paragraphs as the body class is left alone.

# ---------------------------------------------------------------------
# Line Height
# ---------------------------------------------------------------------
[line_height_repair]

# Removes a tight, fixed line height from body text (for example the
# "line-height: 1.2" many Amazon and Calibre conversions put on every
# paragraph) so the reading app's own line spacing setting applies, which is
# usually roomier. Headings, display-size text, code and tables are left
# alone. Turn this module on or off in the [modules] list above.

# A fixed line height below this multiple of the font size is removed. A
# line height at or above it is left as it is.
min_line_height = 1.4

# ---------------------------------------------------------------------
# Reader Settings
# ---------------------------------------------------------------------
[reader_settings_repair]

# No options: turn this module on or off in the [modules] list above.
# Removes book-wide styling that a reading app has its own setting for, so
# the app's choice is not overwritten: on the body text, the line height,
# paragraph indent, gap between paragraphs, justify / left alignment, letter
# and word spacing; on the page, its margins and padding; anywhere,
# hyphenation switches and converter leftovers. The space under chapter
# headers is kept. Headings, centered titles, quotes, small caps and other
# one-off styling are left alone. Because the app now decides indents,
# paragraph_indent_repair is off by default.

# ---------------------------------------------------------------------
# Span Cleanup
# ---------------------------------------------------------------------
[span_cleanup_repair]

# No options: turn this module on or off in the [modules] list above.
# Unwraps <span> tags that do nothing, such as the converter spans whose
# style was removed by Reader Settings, and removes empty spans. A span with
# an id, a style, a language or any other attribute is never touched, and the
# text of every page is checked to be identical before and after.

# ---------------------------------------------------------------------
# Bold Text
# ---------------------------------------------------------------------
[bold_text_repair]

# Removes bold that a conversion put on (nearly) every word of the book,
# such as a `<span class="bold">` around every paragraph. Only acts when
# those bold wrappers cover at least min_share of the body text and the
# body text has at least min_chars characters. Chapter titles and other
# short title lines keep their bold, a book with real emphasis in a normal
# amount is never touched, and the text of every page is checked to be
# identical before and after.
enabled = true
min_share = 0.85
min_chars = 3000

# ---------------------------------------------------------------------
# Quote Style
# ---------------------------------------------------------------------
[quote_style_repair]

# No options: turn this module on or off in the [modules] list above.
# In a book that already uses curly quotes, turns the stray straight quotes
# and apostrophes into curly ones so the whole book matches. A book that
# mostly uses straight quotes, or a mixed one, is left alone, and inch and
# foot marks are never changed. Only the quote characters change, never a word.

# ---------------------------------------------------------------------
# Page Titles
# ---------------------------------------------------------------------
[page_title_repair]

# No options: turn this module on or off in the [modules] list above.
# Replaces a placeholder <title> in a page (Unknown, Untitled, a bare file
# name, or none at all) with the page's first heading, or the book's title
# when the page has no heading. Titles that already say something are left
# alone, and nothing in the page text is changed.

# ---------------------------------------------------------------------
# Class Cleanup
# ---------------------------------------------------------------------
[class_cleanup_repair]

# No options: turn this module on or off in the [modules] list above.
# Removes class names (the converter's calibre, calibre1, calibre2 and so
# on) that no style in the book mentions any more, so they can no longer
# affect how anything looks. Names used by ebook_fix itself are kept. Spans
# left with no attributes are then removed by Span Cleanup.

# ---------------------------------------------------------------------
# Unused CSS
# ---------------------------------------------------------------------
[unused_css_repair]

# No options: turn this module on or off in the [modules] list above.
# Removes style rules for classes that no page in the book uses (a converter
# writes a rule for every class in the original file). Rules for plain tags
# such as body, p and h1, @font-face and @page rules, and anything used by
# ebook_fix are kept. A book containing a script is left alone.

# ---------------------------------------------------------------------
# Blockquote Paragraphs
# ---------------------------------------------------------------------
[blockquote_paragraph_repair]

# No options: turn this module on or off in the [modules] list above.
# In a book where a conversion wrote the last paragraph of each chapter (or
# scene) as a blockquote instead of a normal paragraph, so it sits further
# in than the text above it, turns it back into a normal paragraph with the
# same look as the others. Only acts when at least 5 such blockquotes exist
# and they are at least 70% of that class's blockquotes. A real quotation
# inside the story (followed by more paragraphs) is never touched, and the
# text of every page is checked to be identical before and after.

# ---------------------------------------------------------------------
# Opening Quotes
# ---------------------------------------------------------------------
[opening_quote_repair]

# No options: turn this module on or off in the [modules] list above.
# Puts back the opening quotation mark a conversion dropped from the first
# paragraph of a chapter, such as `You seem ill at ease?”` that should start
# with “. Only the first paragraph after a chapter heading is looked at, only
# in a book that uses curly quotes, and only when that paragraph has one
# closing quote and no opening quote at all. Nothing else is changed.

# ---------------------------------------------------------------------
# Contents Page
# ---------------------------------------------------------------------
[contents_page_expand]

# No options: turn this module on or off in the [modules] list above.
# When the book's own "Table of Contents" page lists only some of the
# entries of the real table of contents (for example the Parts but none of
# the chapters), adds the missing entries to that page in order, in the same
# style as the ones already there. Only acts when every entry already on the
# page matches the table of contents, in the same order, and at least 3
# entries are missing. Existing entries are never changed.

# ---------------------------------------------------------------------
# Div Paragraphs
# ---------------------------------------------------------------------
[div_paragraph_repair]

# No options: turn this module on or off in the [modules] list above.
# In a book that writes its paragraphs as div tags (class="p-indent" and the
# like) instead of p tags, turns them into real paragraphs so every other
# repair can see them. The look does not change: matching p selectors are
# added next to the div ones, and the text is not touched. A book that mixes
# both kinds, or has only a few div paragraphs, is left alone.

# ---------------------------------------------------------------------
[apostrophe_repair]

# Fixes a dropped-apostrophe conversion artifact: a contraction that
# lost its apostrophe and got left with a plain space instead, e.g.
# "don t" -> "don't", "it s" -> "it's". Matched against a closed
# whitelist of known contractions only, so this stays safe -- it will
# never touch a genuine two-word phrase that happens to share the
# same shape. Possessives ("the dog s bone") are a separate, much
# higher-false-positive-risk problem and are NOT handled by this
# module.
enabled = true

# "auto" (recommended) follows whichever apostrophe style the book's
# own prose already uses -- straight (') or curly ('), per the
# Typography Overview in the analysis output -- so a repaired
# contraction matches the rest of the book. "straight" or "curly"
# force that character regardless of what the book already has.
target_style = "auto"

# ---------------------------------------------------------------------
# Scene Break Normalizer
# ---------------------------------------------------------------------
[scene_break_repair]

# Replace a genuine mid-chapter <hr> (real content on both sides
# before hitting the next chapter boundary) with a centered "* * *" --
# the conventional ebook rendering of a scene divider. A literal
# horizontal rule reads as a leftover web-page artifact to most
# readers.
enabled = true
replace_mid_chapter = true

# Remove an <hr> that sits at a chapter edge outright -- redundant
# with a boundary that's already marked some other way (a heading, a
# page break), not a real scene break.
remove_chapter_edge = true

# ---------------------------------------------------------------------
# Cover Repair
# ---------------------------------------------------------------------
[cover_repair]

# Only ever acts when analysis found exactly one clearly-resolved,
# existing, valid cover image -- an ambiguous or missing cover is
# reported, never guessed at.
enabled = true

# Add whichever of the EPUB2 <meta name="cover">/EPUB3
# properties="cover-image" declarations is missing, or fix one that
# disagrees with the other, so both point at the same image.
sync_declarations = true

# Rename the cover file to ebook_fix's standard "cover.<ext>"
# (extension matches the image's actual format, never converted),
# updating the manifest and any chapter that displays it (e.g. a
# dedicated cover.xhtml page) to match.
standardize_filename = true

# Remove a page that holds nothing but a second copy of the cover art,
# near the real cover page, so the cover isn't shown twice. Only
# acts on a page with no text and one image with the same shape as the
# cover, within the first few pages of the book.
remove_duplicate_cover_page = true

# Fix a cover <link> tag in a page header (for example Project
# Gutenberg's rel="icon" type="image/x-cover") that names a cover file
# which no longer exists, typically because the cover was renamed. The
# tag is pointed at the book's real cover. A link to a file that exists
# is never changed.
fix_stale_links = true

# ---------------------------------------------------------------------
# Running Title Removal
# ---------------------------------------------------------------------
[running_title_repair]

# Remove a book-title heading repeated as a running header at the top
# of every chapter -- a conversion-tool leftover (a shared template
# stamping the book's own title into every page, not just its actual
# title page). Only ever touches a CONFIRMED chapter's own leading
# content, never front matter (a real title page, a Contents page) --
# see ebook_fix/running_title.py for exactly what counts as a match.
enabled = true

# ---------------------------------------------------------------------
# Metadata Sync
# ---------------------------------------------------------------------
[metadata_repair]

# Only ever acts on a Calibre-managed book (one with a metadata.opf
# sidecar next to it) -- that sidecar is treated as a second source
# confirming the value, which is what makes writing here safe to run
# automatically. A standalone EPUB with no such backup is left alone,
# same as before (still just flagged for review if anything looks
# off). Only writes a field when metadata.merge has already ruled out
# ambiguity: the EPUB and metadata.opf already agree, one side was
# simply empty, or the two sides are the same value in a different
# rendering (e.g. "Smith, John" vs "John Smith"). A genuine
# disagreement is never auto-written.
enabled = true

# Also write the same resolved values into the metadata.opf sidecar
# itself (not just the EPUB), so the correction shows up in Calibre
# and Calibre-Web too, not only in the repaired EPUB file.
sync_calibre_opf = true

# Language the Metadata tab's "Use default language" button sets (handy for
# books whose language is blank or "undetermined"). "system" uses this
# computer's language (English if it can't be told), or give a code such
# as "en". "off" hides the button.
default_language = "system"

# Also write the same values into Calibre's own metadata.db via the
# calibredb command-line tool, so Calibre's library view reflects the
# correction immediately, without a re-scan. Off by default --
# requires calibredb to be installed and on PATH (or in one of the
# usual Windows install locations), and hasn't been verified yet
# against a real Calibre library. Turn this on once that's confirmed
# to work well on your machine.
sync_calibre_db = false

# ---------------------------------------------------------------------
# Title Cleanup
# ---------------------------------------------------------------------
[title_cleanup]

# Cut the HTML in the book summary down to paragraphs, line breaks, bold
# and italic (p, br, b/strong, i/em). Other tags are removed and their
# text is kept.
simplify_summary_html = true

# Drop the author (and any series number) from a title that is really a
# leftover filename, like "Kadrey, Richard - 01 Sandman Slim - Sandman
# Slim", which becomes "Sandman Slim". Only done when the first or last
# " - " piece of the title is the book's own author, so an ordinary
# title that happens to contain a dash is never touched. A sort title
# holding the same junk is cleaned to match.
strip_author_from_title = true

# When that title spelled out a series name and number ("01 Sandman
# Slim"), record it as the book's series (in both the Calibre and EPUB 3
# forms), but only if the book has no series set yet.
read_series_from_title = true

# Rewrite a "Last, First" author as "First Last". Only done when the
# OPF's own sort name matches the same text, or the title started with
# it. The sort name keeps the comma form. Several authors, suffixes
# like "Jr." and company names are left alone.
fix_author_order = true

# Take a series tag written inside the title out of it and record it as
# the book's series, but only if the book has no series set yet. Forms
# recognized: "Title (Series #3)", "Title (Series, Book 3)", "Title
# [Series Vol. 3]", "Title (Book 3 of the Series)", "Series #3: Title" and
# "Series, Book 3 - Title". A tag with no marker ("Title (Series 3)") is
# left alone, since a bare number could be an edition or part of the title.
read_embedded_series = true

# ---------------------------------------------------------------------
# Identifier Standardize
# ---------------------------------------------------------------------
[identifier_repair]

# Rewrites every <dc:identifier> into a clean, correctly-scoped form:
# a garbled or missing opf:scheme attribute is corrected once the
# value's own shape (or an embedded label like "ISBN: ") confidently
# matches a known scheme in identifier_schemes.json, the value itself
# is cleaned up (dashes/spaces stripped, case normalized, etc. per
# that scheme's own rule), and an exact duplicate that results after
# cleanup is dropped. Runs on every book, Calibre-managed or not --
# unlike metadata_repair, this doesn't need a second source to be
# confident, just the scheme's own regex. An identifier that doesn't
# match any known scheme is left as an honest, unscoped bare-DC entry,
# same as before -- never guessed at.
enabled = true

# ---------------------------------------------------------------------
# Color Strip
# ---------------------------------------------------------------------
[color_repair]

# Removes hardcoded text color so the reading system's own light or
# dark theme decides: the body text class, <body> itself, inline color
# on a paragraph, color that only reaches links or empty elements, and
# any color reaching more than a very small section of the book.
# A very small colored section (a few words or lines) and a color set
# in the same rule as a background are left alone and reported under
# "[Possible Decorative Color]" in the analyze output.
enabled = true

# Keep a very small colored section for review. Set to false to remove
# those too (a color paired with a background is still left alone).
keep_small_sections = true

# ---------------------------------------------------------------------
# Font Strip
# ---------------------------------------------------------------------
[font_repair]

# Removes embedded fonts so the reading system's own font choice
# applies: body text, titles, drop caps and any other embedded font
# usage. Kept and reported under "[Possible Decorative Font]" in the
# analyze output: a font whose stack ends in monospace, cursive or
# fantasy (code, handwriting), a font drawing symbol or icon glyphs
# (private-use characters), and a selector too complex to measure.
# Once every usage of a given embedded font anywhere in the book is
# removable, the @font-face rule and the font file itself (manifest
# entry, and any META-INF/encryption.xml reference) are removed too.
# A font that is still kept somewhere keeps its file and @font-face
# rule.
enabled = true

# ---------------------------------------------------------------------
# Fixed-Layout Guard
# ---------------------------------------------------------------------
[fixed_layout_guard]

# When a book (or an individual page) declares itself fixed-layout/
# pre-paginated via the standard EPUB3 rendition:layout metadata --
# never a heuristic guess -- repair/auto-fix automatically drop Color
# Strip, Font Strip, Paragraph Repair, Chapter Markup, TOC Generation,
# Scene Break Repair, and Running Title Repair for that run (auto-fix
# also skips its own automatic CSS class consolidation). All of those
# assume ordinary reflowable prose and would very likely damage a page
# where content is deliberately, pixel-positioned over a background
# image. Metadata, identifier, cover, image, and EPUB3-upgrade repairs
# are unaffected. A heuristic-only "possible fixed-layout" page (no
# metadata declaring it either way) is reported in the analyze output
# instead of being auto-gated -- see "[Possible Fixed-Layout]".
enabled = true
"""


def write_default_config(path: str | Path) -> Path:
    """Write the default, fully-commented config file to `path`."""
    path = Path(path)
    path.write_text(DEFAULT_CONFIG_TEXT)
    return path
