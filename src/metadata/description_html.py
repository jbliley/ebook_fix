"""
metadata.description_html

Cuts the HTML in a book summary (dc:description) down to a few simple
tags: p, br, b/strong and i/em. Every other tag is removed and its text
kept. Block tags (div, headings, list items and so on) become
paragraphs, so the summary does not run together into one block.
"""
from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser

_INLINE = {"b", "strong", "i", "em"}
_BLOCK = {"p", "div", "li", "ul", "ol", "blockquote", "table", "tr",
          "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "hr"}
# Only text holding a real HTML tag is touched, so plain text with a "<"
# in it is left exactly as it is.
_LOOKS_LIKE_HTML = re.compile(
    r"</?(?:p|br|div|span|b|strong|i|em|u|a|font|ul|ol|li|h[1-6]|blockquote|"
    r"table|tr|td|hr|img|sup|sub|small|big|center|section|article|style|script)"
    r"(?:\s[^<>]*)?/?>",
    re.IGNORECASE,
)


class _Simplifier(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self.parts: list[str] = []
        self.open: list[str] = []
        self.skip = 0
        self.has_blocks = False

    def flush(self):
        text = "".join(self.parts) + "".join(f"</{t}>" for t in reversed(self.open))
        text = re.sub(r"<(b|strong|i|em)></\1>", "", text)
        text = re.sub(r"^(?:\s|<br/>)+|(?:\s|<br/>)+$", "", text)
        if re.sub(r"<[^>]*>", "", text).strip():
            self.blocks.append(text)
        self.parts = [f"<{t}>" for t in self.open]

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in _BLOCK:
            self.has_blocks = True
            self.flush()
        elif tag == "br":
            self.parts.append("<br/>")
        elif tag in _INLINE:
            self.open.append(tag)
            self.parts.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif tag in _BLOCK:
            self.flush()
        elif tag in self.open:
            while self.open:
                closing = self.open.pop()
                self.parts.append(f"</{closing}>")
                if closing == tag:
                    break

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(escape(data, quote=False))


def simplify_description(value: str) -> str:
    """The summary with only the simple tags left. Text with no HTML in
    it is returned unchanged."""
    if not value or not _LOOKS_LIKE_HTML.search(value):
        return value
    parser = _Simplifier()
    parser.feed(value)
    parser.close()
    parser.flush()
    if parser.has_blocks:
        return "\n".join(f"<p>{block}</p>" for block in parser.blocks)
    return "".join(parser.blocks)
