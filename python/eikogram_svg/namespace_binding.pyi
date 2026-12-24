"""Type stubs for the ``eikogram_svg.namespace_binding`` module."""

from typing import Mapping, Sequence

__all__: list[str]

class BindingRequest:
    """A validated bind/unbind/remap request."""

    def __init__(
        self,
        bind: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
        unbind: Sequence[str] | None = None,
        remap: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
    ) -> None: ...
    @property
    def bind(self) -> dict[str, str]:
        """The requested bindings: prefix -> namespace URI."""
    @property
    def unbind(self) -> list[str]:
        """The prefixes requested for unbinding."""
    @property
    def remap(self) -> dict[str, str]:
        """The requested remaps: namespace URI -> new prefix."""

def rewrite(
    content: str | bytes,
    bind: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
    unbind: Sequence[str] | None = None,
    remap: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
) -> str:
    """Rewrite the namespace declarations of one serialized SVG.

    ``bind`` maps prefix -> namespace URI; ``unbind`` lists prefixes to
    remove; ``remap`` maps namespace URI -> new prefix (empty prefix = the
    default namespace).
    """
