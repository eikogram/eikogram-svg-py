"""Type stubs for the ``eikogram_svg.svg_document`` module."""

from typing import Mapping, Sequence

from . import Document

__all__: list[str]

class SvgDocument:
    """A processed SVG document (within XML): two-stage ID suffixing, link
    remapping and processing-instruction removal."""

    def __init__(self, content: str | bytes) -> None: ...
    @property
    def content(self) -> str:
        """The processed SVG content as XML."""
    @property
    def document(self) -> Document:
        """The current document model."""
    def namespace(
        self,
        index_suffix: int,
        links: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
        base_dir: str = ".",
        id_suffix: str | None = None,
    ) -> None:
        """Remap internal links, apply the id suffix (if any), apply the
        nine-digit index suffix, and remove processing instructions."""
    def remap_links(
        self,
        links: Mapping[str, str] | Sequence[tuple[str, str]] | None,
        base_dir: str = ".",
    ) -> None:
        """Remap internal SVG links to their target definitions."""
    def apply_index_suffix(self, index: int) -> None:
        """Apply the nine-digit zero-padded index suffix to all SVG IDs."""
    def remove_processing_instructions(self) -> None:
        """Remove every processing-instruction node in the document."""

def update_ids_css_string(style: str, ids: Sequence[str], suffix: str) -> str:
    """Update ``#id`` references and ``[id='id']`` selectors in a CSS string."""
