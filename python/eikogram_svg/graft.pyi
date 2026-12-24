"""Type stubs for the ``eikogram_svg.graft`` module."""

__all__: list[str]

def replace_root_content(host_content: str | bytes, processed_content: str | bytes) -> str:
    """Replace the host document's root content with the processed document's
    root children, retaining the host document envelope byte-for-byte."""
