"""Type stubs for the ``eikogram_svg.mutation`` module."""

from typing import Sequence

from . import Document, Element, Node

__all__: list[str]

def elements(element: Element) -> list[Element]:
    """Immutable depth-first element collection, root included."""

def document_elements(document: Document) -> list[Element]:
    """The document's root element and every descendant, depth-first."""

def replace_root_children(
    document: Document,
    children: Sequence[Node] | None,
) -> Document:
    """Return a copy of the document with its root's children replaced."""

def write_back(caller: Document, processed: Document) -> Document:
    """Return a copy of ``caller`` with ``processed``'s root children moved in."""

def is_named(element: Element, local_name: str, namespace_uri: str | None = None) -> bool:
    """True when the element's local name and namespace URI match."""
