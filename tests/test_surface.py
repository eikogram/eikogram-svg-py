"""Package surface: version, __all__, submodules and the exception hierarchy."""

from __future__ import annotations

import importlib
import types

import eikogram_svg

SUBMODULES = {
    "class_suffixer",
    "css",
    "datauri",
    "graft",
    "id_disambiguator",
    "input_policy",
    "mutation",
    "namespace",
    "namespace_binding",
    "scan",
    "svg_document",
    "svg_mapping",
    "transform",
}


def test_module_surface():
    assert eikogram_svg.__version__ == "0.1.0"
    assert set(eikogram_svg.__all__) == {
        "Attribute",
        "CData",
        "Comment",
        "ConversionError",
        "DocType",
        "Document",
        "Element",
        "ForbiddenExternalReferenceError",
        "NoRootError",
        "Node",
        "ParsingError",
        "ProcessingInstruction",
        "SvgError",
        "SvgTransform",
        "SvgTransformPipeline",
        "Text",
        "TransformError",
        "XmlDeclaration",
        "XmlError",
        "class_suffixer",
        "css",
        "datauri",
        "decode",
        "graft",
        "id_disambiguator",
        "input_policy",
        "mutation",
        "namespace",
        "namespace_binding",
        "roundtrip",
        "scan",
        "serialize",
        "serialize_document",
        "svg_document",
        "svg_mapping",
        "transform",
        "__version__",
    }


def test_exception_hierarchy():
    assert issubclass(eikogram_svg.SvgError, ValueError)
    for name in (
        "XmlError",
        "NoRootError",
        "ParsingError",
        "TransformError",
        "ConversionError",
        "ForbiddenExternalReferenceError",
    ):
        assert issubclass(getattr(eikogram_svg, name), eikogram_svg.SvgError), name


def test_submodules_are_package_attributes_and_importable():
    for name in SUBMODULES:
        module = getattr(eikogram_svg, name)
        assert isinstance(module, types.ModuleType), name
        assert module.__name__ == f"eikogram_svg.{name}", name
    assert eikogram_svg.datauri is importlib.import_module("eikogram_svg.datauri")
    assert eikogram_svg.transform is importlib.import_module("eikogram_svg.transform")


def test_transform_classes_are_shared_with_submodule():
    assert eikogram_svg.transform.SvgTransform is eikogram_svg.SvgTransform
    assert eikogram_svg.transform.SvgTransformPipeline is eikogram_svg.SvgTransformPipeline


def test_node_hierarchy():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><text>hi</text></svg>'
    document = eikogram_svg.decode(svg)
    assert isinstance(document.root, eikogram_svg.Node)
    assert isinstance(document.root, eikogram_svg.Element)
    assert isinstance(document.root.children[0], eikogram_svg.Node)
    assert not isinstance(document.root, eikogram_svg.Text)
