"""Turns a layout's HTML into headings, paragraphs and tables, so the same document
can be written as Word, Excel, text, CSV or RTF."""
from html.parser import HTMLParser
from typing import Literal, Union

Block = Union[tuple[Literal["heading", "para"], str], tuple[Literal["table"], list[list[str]]]]
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_BREAKS = {"p", "div", "li"} | _HEADINGS


class _Blocks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        self._text: list[str] = []
        self._kind: str = "para"
        self._table_depth = 0
        self._rows: list[list[str]] = []
        self._cell: list[str] | None = None

    def _flush(self) -> None:
        text = " ".join("".join(self._text).split())
        if text:
            self.blocks.append((self._kind, text))
        self._text, self._kind = [], "para"

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self._flush()
                self._rows = []
            return
        if self._table_depth:
            if tag == "tr" and self._table_depth == 1:
                self._rows.append([])
            elif tag in ("td", "th") and self._table_depth == 1:
                self._cell = []
            elif tag == "br" and self._cell is not None:
                self._cell.append(" ")
            return
        if tag in _BREAKS:
            self._flush()
            self._kind = "heading" if tag in _HEADINGS else "para"
        elif tag == "br":
            self._text.append(" ")

    def handle_endtag(self, tag):
        if tag == "table":
            self._table_depth -= 1
            if self._table_depth == 0:
                rows = [row for row in self._rows if any(cell for cell in row)]
                if rows:
                    self.blocks.append(("table", rows))
                self._rows = []
            return
        if self._table_depth:
            if tag in ("td", "th") and self._table_depth == 1 and self._cell is not None:
                if not self._rows:
                    self._rows.append([])
                self._rows[-1].append(" ".join("".join(self._cell).split()))
                self._cell = None
            return
        if tag in _BREAKS:
            self._flush()

    def handle_data(self, data):
        if self._table_depth:
            if self._cell is not None:
                self._cell.append(data)
            return
        self._text.append(data)


def parse_blocks(html: str) -> list[Block]:
    parser = _Blocks()
    parser.feed(html)
    parser.close()
    parser._flush()
    return parser.blocks
