"""eikogram_svg — the SVG model: byte-faithful decode and serialize.

The compiled extension module lives in ``eikogram_svg.eikogram_svg``; this
package re-exports its public API (``decode``, ``serialize``,
``serialize_document``, ``roundtrip``, the DOM classes ``Document``,
``Element``, ``Attribute``, ``Node``, ``Text``, ..., the error hierarchy
``SvgError`` and its subclasses, and the transform classes ``SvgTransform``
and ``SvgTransformPipeline``) together with the submodules mirroring the
engine's modules (``datauri``, ``input_policy``, ``namespace``,
``namespace_binding``, ``id_disambiguator``, ``class_suffixer``, ``graft``,
``scan``, ``svg_document``, ``svg_mapping``, ``transform``, ``css`` and
``mutation``).
"""

from .eikogram_svg import *  # noqa: F403
from . import eikogram_svg

__doc__ = eikogram_svg.__doc__
if hasattr(eikogram_svg, "__all__"):
    __all__ = eikogram_svg.__all__
