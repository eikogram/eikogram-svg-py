"""Type stubs for the ``eikogram_svg.id_disambiguator`` module."""

from typing import Mapping, Sequence

__all__: list[str]

def duplicate_ids(contents: Sequence[str | bytes]) -> dict[str, int]:
    """Ids that appear more than once across the given SVG contents."""

def rewrite(
    content: str | bytes,
    suffix: str,
    duplicate_ids: Mapping[str, int] | None,
) -> str:
    """Suffix every id in ``duplicate_ids`` with ``suffix`` inside ``content``.

    Rewrites all reference forms to match; ids absent from the map are left
    untouched.
    """
