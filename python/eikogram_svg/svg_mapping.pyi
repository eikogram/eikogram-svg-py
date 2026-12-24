"""Type stubs for the ``eikogram_svg.svg_mapping`` module."""

from . import Document

__all__: list[str]

class SvgMapping:
    """Processes SVG mapping in XML documents (svgmap extraction, targets,
    ID suffixing) and writes the result back into the caller's document."""

    def __init__(
        self,
        xml: str | bytes,
        base_dir: str = ".",
        id_suffix: str | None = None,
    ) -> None: ...
    @staticmethod
    def from_caller_document(
        caller: Document,
        base_dir: str = ".",
        id_suffix: str | None = None,
    ) -> SvgMapping:
        """Build a mapping over a caller-owned document (the write-back contract)."""
    def call(self) -> Document:
        """Process all svgmap elements; returns the processed document."""
    def to_xml(self) -> str:
        """Process and return the XML string."""
    @property
    def caller_document(self) -> Document | None:
        """The caller document after ``call`` wrote the processed children back."""
    def write_back(self) -> None:
        """Move the processed document's root children under the caller's root."""

def expand_path(value: str, base: str) -> str:
    """Expand a relative path against a base directory."""
