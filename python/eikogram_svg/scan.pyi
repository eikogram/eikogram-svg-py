"""Type stubs for the ``eikogram_svg.scan`` module."""

__all__: list[str]

def root_offset(content: str | bytes) -> int | None:
    """The byte offset of the root element start tag, or ``None``."""

def trailing_envelope(content: str | bytes) -> str:
    """The trailing envelope: whitespace, comments and processing instructions."""
