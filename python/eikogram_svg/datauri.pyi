"""Type stubs for the ``eikogram_svg.datauri`` module."""

__all__: list[str]

class Datauri:
    """A parsed data URI (``data:<mimetype>[;charset=...];base64,<data>``)."""

    @staticmethod
    def parse(uri: str) -> Datauri:
        """Parse a data URI.

        Raises ``ConversionError`` when the string is not a base64 data URI.
        """
    @property
    def mime(self) -> str:
        """The mimetype parameter."""
    @property
    def is_svg(self) -> bool:
        """True when the mimetype is ``image/svg+xml``."""
    def content(self) -> str:
        """Decode the base64 payload as UTF-8 text."""
    def svg_content(self) -> str:
        """Decode the payload as SVG content; non-SVG mime types are rejected."""

def svg_content(uri: str) -> str:
    """Parse ``uri`` and return its decoded SVG content."""

def strict_encode64(data: bytes | str) -> str:
    """``Base64.strict_encode64``: standard alphabet, padded, no wrapping.

    ``data`` is bytes (or bytearray) or a str, encoded as UTF-8.
    """

def strict_decode64(data: str) -> bytes | None:
    """``Base64.strict_decode64``: standard alphabet, padding required.

    Returns the decoded bytes, or ``None`` when the input is not valid
    strict base64.
    """
