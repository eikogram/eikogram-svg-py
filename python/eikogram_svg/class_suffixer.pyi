"""Type stubs for the ``eikogram_svg.class_suffixer`` module."""

__all__: list[str]

def rewrite(content: str | bytes, suffix: str) -> str:
    """Suffix every class list and CSS class selector with ``suffix``."""
