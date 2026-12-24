"""Type stubs for the ``eikogram_svg.namespace`` module."""

from typing import Sequence

from . import Document

__all__: list[str]

SVG_NAMESPACE_URI: str
"""The SVG namespace URI: ``http://www.w3.org/2000/svg``."""

XML_NAMESPACE_URI: str
"""The implicit ``xml:`` namespace URI."""

XMLNS_NAMESPACE_URI: str
"""The ``xmlns:`` namespace URI (xmlns declarations themselves)."""

class NamespaceScope:
    """An in-scope namespace declaration set."""

    def __init__(self) -> None: ...
    def declare(self, prefix: str, uri: str) -> None:
        """Declare ``prefix`` (empty = default namespace) bound to ``uri``."""
    def resolve(self, prefix: str) -> str | None:
        """Resolve ``prefix`` in this scope; ``None`` when unbound or undeclared."""
    def mentions(self, prefix: str) -> bool:
        """True when this scope mentions the prefix (including undeclarations)."""

def split_qname(name: str) -> tuple[str | None, str]:
    """Split a raw qualified name into ``(prefix, local)``."""

def namespace_declaration(name: str, value: str) -> tuple[str, str] | None:
    """Read a namespace declaration from an attribute name/value pair."""

def validate_prefixes(document: Document) -> None:
    """Raise ``XmlError`` when a prefixed element or attribute is unbound."""

def resolve_prefix(scopes: Sequence[NamespaceScope], prefix: str) -> str | None:
    """Resolve a prefix through the scope chain (innermost first)."""
