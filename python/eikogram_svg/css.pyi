"""Type stubs for the ``eikogram_svg.css`` module."""

from typing import Literal

__all__: list[str]

TokenKind = Literal[
    "ident",
    "function",
    "at_keyword",
    "hash",
    "delim",
    "whitespace",
    "comment",
    "colon",
    "semicolon",
    "comma",
    "string",
    "number",
    "percentage",
    "dimension",
    "simple_block",
    "other",
]
"""The crass-shaped CSS token kinds."""

RuleKind = Literal["qualified", "at_rule"]
"""The parsed CSS rule kinds."""

class Token:
    """A crass-shaped CSS token."""

    @property
    def kind(self) -> TokenKind:
        """The token kind."""
    @property
    def pos(self) -> int:
        """The position in the CSS-normalized stream."""
    @property
    def raw(self) -> str:
        """The exact normalized source slice."""
    @property
    def value(self) -> str:
        """The decoded value (CSS escapes resolved)."""
    @property
    def name(self) -> str | None:
        """Function name (without ``(``) or at-keyword name (without ``@``)."""
    @property
    def tokens(self) -> list[Token]:
        """Inner tokens of a function or simple block."""
    @property
    def start(self) -> str | None:
        """For simple blocks, the opening character."""
    def is_trivia(self) -> bool:
        """True for whitespace and comment tokens."""

class Rule:
    """A parsed CSS rule: a qualified rule or an at-rule."""

    @property
    def kind(self) -> RuleKind:
        """The rule kind."""
    @property
    def name(self) -> str | None:
        """The at-rule name (without ``@``); ``None`` for a qualified rule."""
    @property
    def prelude(self) -> list[Token]:
        """The rule prelude tokens."""
    @property
    def block(self) -> list[Token] | None:
        """The rule block tokens, if any."""

def preprocess(css: str) -> str:
    """Apply CSS syntax-level preprocessing: CRLF/CR/FF become LF."""

def tokenize(css: str) -> list[Token]:
    """Tokenize a CSS stream (crass token model)."""

def parse_rules(css: str) -> list[Rule]:
    """Parse top-level CSS rules (qualified rules and at-rules)."""
