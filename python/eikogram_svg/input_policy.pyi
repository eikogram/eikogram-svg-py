"""Type stubs for the ``eikogram_svg.input_policy`` module."""

__all__: list[str]

def validate(content: str | bytes) -> None:
    """Validate content before parsing: DTD internal subsets are forbidden.

    Raises ``ForbiddenExternalReferenceError`` for internal DTD subsets.
    """

def ensure_allowed(content: str | bytes) -> None:
    """Same as ``validate``: validates through the error channel."""

def forbidden(data: bytes | str) -> bool:
    """True when the policy refuses the bytes (a DOCTYPE internal subset)."""

def sniff_svg(data: bytes | str) -> bool:
    """True when the first 4096 bytes contain ``<svg`` (the ``:svg`` sniff)."""
