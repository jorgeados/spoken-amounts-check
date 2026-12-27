"""Cut a text into words, numbers and signs, and remember where each one stands.

Digits that are no number (a time, a version, a case number) get the kind "code" here, so that no later
step can turn "8:28" into 8 or 28.
"""

import re
from dataclasses import dataclass

LETTERS = "A-Za-z\u00b5\u2126\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f\u0370-\u03ff"
TOKEN = re.compile(rf"""
    (?P<digits>  \d[\d.,:]*\d | \d | (?<![\w.])\.\d+ )
  | (?P<times>   (?<=\d)[x\u00d7](?=\d) )
  | (?P<word>    [{LETTERS}]+[\u00b2\u00b3]? (?: ['\u2019][{LETTERS}]+ )* )
  | (?P<sign>    \S )
""", re.VERBOSE)
PLAIN = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d*\.?\d+")
DECIMAL_COMMA = re.compile(r"\d+,\d{1,2}")
ORDINAL = re.compile(r"(?:st|nd|rd|th)\b", re.IGNORECASE)
IDENTIFIER_BEFORE = re.compile(rf"(?<!\d)[{LETTERS}]-?$")  # "A15" or "INV-2045", but not the 18 of "12x18"


@dataclass(frozen=True)
class Token:
    kind: str  # "number", "word", "sign" or "code"
    text: str
    start: int
    end: int


def _kind_of_digits(text: str, start: int, end: int) -> str:
    """Tell a number from a time, a version, an ordinal or a part of a case number."""
    digits = text[start:end]
    if not (PLAIN.fullmatch(digits) or DECIMAL_COMMA.fullmatch(digits)):
        return "code"
    if ORDINAL.match(text, end) or IDENTIFIER_BEFORE.search(text[max(0, start - 3):start]):
        return "code"
    return "number"


class Tokens:
    """The tokens of one text, with small questions that the readers ask again and again.

    Every question accepts an index outside the text and answers "no", so the readers need no bounds checks.
    """

    def __init__(self, text: str) -> None:
        self.items: list[Token] = []
        for match in TOKEN.finditer(text):
            kind = match.lastgroup or "sign"
            if kind == "digits":
                kind = _kind_of_digits(text, match.start(), match.end())
            elif kind == "times":
                kind = "word"
            self.items.append(Token(kind, match.group(), match.start(), match.end()))

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, i: int) -> Token:
        return self.items[i]

    def text(self, i: int) -> str:
        return self.items[i].text if 0 <= i < len(self.items) else ""

    def word(self, i: int) -> str:
        """The word at i in lower case, or "" when something else stands there."""
        return self.items[i].text.lower() if 0 <= i < len(self.items) and self.items[i].kind == "word" else ""

    def is_number(self, i: int) -> bool:
        return 0 <= i < len(self.items) and self.items[i].kind == "number"

    def glued(self, i: int) -> bool:
        """True when token i starts right where the token before it ends."""
        return 0 < i < len(self.items) and self.items[i].start == self.items[i - 1].end

    def after_hyphen(self, i: int) -> int:
        """Step over a hyphen inside a compound such as "twenty-five" or "15-bar"."""
        return i + 1 if self.text(i) == "-" and self.glued(i) and self.glued(i + 1) else i
