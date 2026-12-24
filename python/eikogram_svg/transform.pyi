"""Type stubs for the ``eikogram_svg.transform`` module."""

from typing import Literal, Mapping, Sequence

__all__: list[str]

TransformProfile = Literal["graft", "svg_cleanup", "graft_then_svg_cleanup"]
"""The executable transform pipeline profiles."""

StepName = Literal["graft_into", "disambiguate", "suffix_classes", "bind_namespaces"]
"""The step names of the transform pipeline."""

class SvgTransform:
    """An immutable, named operation at a serialized XML boundary."""

    @staticmethod
    def graft_into(host_content: str | bytes) -> SvgTransform:
        """Capture a host document for the graft step, validating it up front."""
    @staticmethod
    def disambiguate(
        index: int,
        duplicate_ids: Mapping[str, int] | None = None,
    ) -> SvgTransform:
        """Build the disambiguation step (``_inject_<index>`` suffix)."""
    @staticmethod
    def suffix_classes(index: int) -> SvgTransform:
        """Build the class-suffixing step (``_inject_<index>`` suffix)."""
    @staticmethod
    def bind_namespaces(
        bind: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
        unbind: Sequence[str] | None = None,
        remap: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
    ) -> SvgTransform:
        """Build the namespace-binding step (bind prefix->uri, remap uri->prefix)."""
    @property
    def name(self) -> StepName:
        """The step name."""
    def apply(self, content: str | bytes) -> str:
        """Apply the step at the serialized boundary."""

class SvgTransformPipeline:
    """A validated sequence of transforms: only the whole-document and
    selected-SVG profiles are executable."""

    def __init__(self, steps: Sequence[SvgTransform]) -> None: ...
    def then(self, additions: Sequence[SvgTransform]) -> SvgTransformPipeline:
        """Return a new pipeline extended with more steps, re-validating."""
    @property
    def profile(self) -> TransformProfile | None:
        """The executable profile when the sequence is complete, else ``None``."""
    @property
    def steps(self) -> list[SvgTransform]:
        """The captured steps."""
    def call(self, content: str | bytes) -> str:
        """Execute the pipeline on serialized content."""
