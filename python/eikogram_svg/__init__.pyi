"""Type stubs for the ``eikogram_svg`` extension module.

The SVG model — byte-faithful decode and serialize — plus the
vector-manipulation engine. Exported names are also available as attributes
of ``eikogram_svg``.
"""

from typing import Literal, Sequence

from . import class_suffixer as class_suffixer
from . import css as css
from . import datauri as datauri
from . import graft as graft
from . import id_disambiguator as id_disambiguator
from . import input_policy as input_policy
from . import mutation as mutation
from . import namespace as namespace
from . import namespace_binding as namespace_binding
from . import scan as scan
from . import svg_document as svg_document
from . import svg_mapping as svg_mapping
from . import transform as transform
from .transform import SvgTransform as SvgTransform
from .transform import SvgTransformPipeline as SvgTransformPipeline

__version__: str
__all__: list[str]

Profile = Literal["ruby_xml", "emfsvg_svg_builder"]
"""The serialization profile: ``"ruby_xml"`` (the eikogram-svg writer) or
``"emfsvg_svg_builder"`` (emfsvg's renderer serializer)."""

class SvgError(ValueError):
    """Base error of the eikogram-svg SVG model. Subclasses ``ValueError``."""

class XmlError(SvgError):
    """The input is not well-formed XML."""

class NoRootError(SvgError):
    """The input parsed but has no root element."""

class ParsingError(SvgError):
    """A serialized boundary failed to parse (graft envelopes, pipeline inputs)."""

class TransformError(SvgError):
    """An invalid transform sequence, scope mismatch, or invalid namespace request."""

class ConversionError(SvgError):
    """A data URI conversion failure (unparseable data URI or unknown mime type)."""

class ForbiddenExternalReferenceError(SvgError):
    """The input policy refused the content before parsing (DTD internal subsets)."""

class Attribute:
    """An attribute with its raw qualified name and value (immutable)."""

    def __init__(
        self,
        name: str,
        value: str = "",
        *,
        namespace_uri: str | None = None,
        lead: int = 1,
        eq_lead: int = 0,
    ) -> None: ...
    @property
    def name(self) -> str:
        """The raw qualified attribute name (e.g. ``xlink:href``)."""
    @property
    def value(self) -> str:
        """The attribute value."""
    @property
    def namespace_uri(self) -> str | None:
        """The resolved namespace URI, if any."""
    @property
    def lead(self) -> int:
        """The serializer's whitespace-before-attribute quirk count."""
    @property
    def eq_lead(self) -> int:
        """The serializer's name-to-``=`` whitespace quirk count."""
    @property
    def local_name(self) -> str:
        """The local part of the qualified name (``xlink:href`` -> ``href``)."""
    @property
    def prefix(self) -> str | None:
        """The lexical prefix, if any."""
    @property
    def is_namespace_declaration(self) -> bool:
        """True for ``xmlns`` and ``xmlns:*`` declarations."""

class Node:
    """Base class of every SVG/XML document tree node."""

    @property
    def kind(self) -> str:
        """The node kind."""

class Element(Node):
    """An XML element with ORDERED attributes (immutable)."""

    def __init__(
        self,
        name: str,
        attributes: Sequence[Attribute] | None = None,
        children: Sequence[Node] | None = None,
        *,
        namespace_uri: str | None = None,
        trail: int = 0,
    ) -> None: ...
    @property
    def kind(self) -> Literal["element"]: ...
    @property
    def name(self) -> str:
        """The raw qualified element name."""
    @property
    def namespace_uri(self) -> str | None:
        """The resolved namespace URI, if any."""
    @property
    def attributes(self) -> list[Attribute]:
        """The ordered attributes."""
    @property
    def children(self) -> list[Node]:
        """The child nodes (elements, text, CDATA, comments, PIs, ...)."""
    @property
    def trail(self) -> int:
        """The serializer's whitespace quirk count before the open tag's ``>``."""
    @property
    def local_name(self) -> str:
        """The local part of the qualified name (``svg:a`` -> ``a``)."""
    @property
    def prefix(self) -> str | None:
        """The lexical prefix, if any."""
    @property
    def child_elements(self) -> list[Element]:
        """Child elements only."""
    def attribute(self, name: str) -> str | None:
        """The value of the first attribute with the given raw name, or ``None``."""
    def with_attribute(self, name: str, value: str) -> Element:
        """A copy of this element with the attribute set (updated in place or appended)."""

class Text(Node):
    """Character data (an XML text node)."""

    def __init__(self, text: str) -> None: ...
    @property
    def kind(self) -> Literal["text"]: ...
    @property
    def text(self) -> str:
        """The character data."""

class CData(Node):
    """A CDATA section; ``content`` is the raw text between the delimiters."""

    def __init__(self, content: str) -> None: ...
    @property
    def kind(self) -> Literal["cdata"]: ...
    @property
    def content(self) -> str: ...

class Comment(Node):
    """A comment; ``content`` is the raw text between ``<!--`` and ``-->``."""

    def __init__(self, content: str) -> None: ...
    @property
    def kind(self) -> Literal["comment"]: ...
    @property
    def content(self) -> str: ...

class ProcessingInstruction(Node):
    """A processing instruction."""

    def __init__(self, target: str, content: str = "") -> None: ...
    @property
    def kind(self) -> Literal["processing_instruction"]: ...
    @property
    def target(self) -> str: ...
    @property
    def content(self) -> str: ...

class XmlDeclaration(Node):
    """The XML declaration, preserved verbatim."""

    def __init__(self, raw: str) -> None: ...
    @property
    def kind(self) -> Literal["declaration"]: ...
    @property
    def raw(self) -> str:
        """The verbatim declaration content (between ``<?xml`` and ``?>``)."""
    @property
    def version(self) -> str | None: ...
    @property
    def encoding(self) -> str | None: ...
    @property
    def standalone(self) -> str | None: ...

class DocType(Node):
    """A DOCTYPE; ``content`` is the raw text between ``<!DOCTYPE`` and ``>`."""

    def __init__(self, content: str) -> None: ...
    @property
    def kind(self) -> Literal["doctype"]: ...
    @property
    def content(self) -> str: ...

class Document:
    """A parsed SVG/XML document: prolog nodes, the root element, epilog nodes."""

    def __init__(
        self,
        prolog: Sequence[Node] | None = None,
        root: Element | None = None,
        epilog: Sequence[Node] | None = None,
    ) -> None: ...
    @staticmethod
    def parse(content: str | bytes) -> Document:
        """Decode XML content into the SVG model."""
    @property
    def prolog(self) -> list[Node]:
        """Nodes before the root element."""
    @property
    def root(self) -> Element | None:
        """The root element (``svg`` for SVG documents), if any."""
    @property
    def epilog(self) -> list[Node]:
        """Nodes after the root element."""
    def serialize(self, profile: Profile = "ruby_xml") -> str:
        """Serialize the document with the given profile."""
    def elements(self) -> list[Element]:
        """Depth-first iteration over every element in the document."""

def decode(content: str | bytes) -> Document:
    """Decode XML content (str or UTF-8 bytes) into the SVG model.

    Raises ``XmlError`` on malformed XML and ``NoRootError`` when the content
    has no root element.
    """

def serialize(document: Document, profile: Profile = "ruby_xml") -> str:
    """Serialize the document with the given profile."""

def serialize_document(document: Document) -> str:
    """The Ruby ``document.to_xml`` surface: declaration, prolog, root, epilog."""

def roundtrip(content: str | bytes, profile: Profile = "ruby_xml") -> str:
    """Decode and serialize in one step: XML content -> model -> bytes."""
