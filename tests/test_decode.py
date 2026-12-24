"""Decoding surface: decode(), the DOM model, profiles and the error classes."""

from __future__ import annotations

import pytest

import eikogram_svg

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
    '<rect x="1" y="1" width="4" height="4" fill="#ff0000"/></svg>'
)

RICH = (
    '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
    "<!-- a comment -->\n"
    '<?pi data?>\n'
    "<!DOCTYPE svg>\n"
    '<svg xmlns="http://www.w3.org/2000/svg">\n'
    "  <text>a<![CDATA[<raw>&]]>c</text>\n"
    "</svg>\n"
)


def test_decode_and_document():
    document = eikogram_svg.decode(SVG)
    root = document.root
    assert root is not None
    assert root.kind == "element"
    assert root.name == "svg"
    assert root.local_name == "svg"
    assert root.prefix is None
    assert root.namespace_uri == "http://www.w3.org/2000/svg"
    assert root.attribute("width") == "10"
    assert root.attribute("height") == "10"
    assert root.attribute("missing") is None
    assert root.attribute("xmlns") == root.namespace_uri


def test_decode_accepts_text_keyword_and_bytes():
    assert eikogram_svg.decode(content=SVG).root.name == "svg"
    assert eikogram_svg.decode(SVG.encode("utf-8")).root.name == "svg"
    assert eikogram_svg.Document.parse(SVG).root.name == "svg"
    assert eikogram_svg.Document.parse(SVG.encode("utf-8")).root.name == "svg"


def test_attributes_preserve_source_order():
    document = eikogram_svg.decode(SVG)
    attributes = document.root.attributes
    assert [attribute.name for attribute in attributes] == [
        "xmlns",
        "width",
        "height",
    ]
    assert all(isinstance(attribute, eikogram_svg.Attribute) for attribute in attributes)
    first = attributes[0]
    assert first.is_namespace_declaration is True
    assert first.namespace_uri == eikogram_svg.namespace.XMLNS_NAMESPACE_URI
    assert attributes[1].is_namespace_declaration is False
    assert attributes[1].namespace_uri is None
    assert attributes[1].lead == 1
    assert attributes[1].eq_lead == 0


def test_elements_depth_first():
    document = eikogram_svg.decode(SVG)
    names = [element.name for element in document.elements()]
    assert names == ["svg", "rect"]
    rect = document.elements()[1]
    assert rect.attribute("fill") == "#ff0000"
    assert rect.namespace_uri == "http://www.w3.org/2000/svg"


def test_child_elements_and_children():
    document = eikogram_svg.decode(RICH)
    root = document.root
    assert [element.name for element in root.child_elements] == ["text"]
    assert [node.kind for node in root.children] == ["text", "element", "text"]
    text_element = root.child_elements[0]
    kinds = [node.kind for node in text_element.children]
    assert kinds == ["text", "cdata", "text"]
    assert text_element.children[0].text == "a"
    assert text_element.children[1].content == "<raw>&"
    assert text_element.children[2].text == "c"


def test_prolog_and_epilog_nodes():
    document = eikogram_svg.decode(RICH + "<!-- tail -->\n")
    kinds = [node.kind for node in document.prolog]
    assert kinds == [
        "declaration",
        "text",
        "comment",
        "text",
        "processing_instruction",
        "text",
        "doctype",
        "text",
    ]
    declaration = document.prolog[0]
    assert declaration.version == "1.0"
    assert declaration.encoding == "UTF-8"
    assert declaration.standalone == "no"
    assert "version=" in declaration.raw
    comment = document.prolog[2]
    assert comment.content == " a comment "
    instruction = document.prolog[4]
    assert instruction.target == "pi"
    assert instruction.content == " data"
    doctype = document.prolog[6]
    assert doctype.content == "svg"
    assert [node.kind for node in document.epilog] == ["text", "comment", "text"]
    assert document.epilog[1].content == " tail "


def test_prolog_and_epilog_are_read_only_copies():
    document = eikogram_svg.decode(RICH)
    prolog = document.prolog
    prolog.clear()
    assert document.prolog  # a fresh list on every access


def test_document_repr_and_equality():
    document = eikogram_svg.decode(SVG)
    assert repr(document) == 'Document(prolog=0, root="svg", epilog=0)'
    assert document == eikogram_svg.Document.parse(SVG)
    assert document != eikogram_svg.decode("<a/>")


def test_element_equality_and_repr():
    left = eikogram_svg.decode(SVG).root
    right = eikogram_svg.decode(SVG).root
    assert left == right
    assert left != eikogram_svg.decode("<a/>").root
    assert repr(left) == 'Element(name="svg", attributes=3, children=1)'


def test_node_reprs_and_equality():
    assert repr(eikogram_svg.Text("hi")) == 'Text("hi")'
    assert repr(eikogram_svg.CData("x")) == 'CData("x")'
    assert repr(eikogram_svg.Comment("x")) == 'Comment("x")'
    assert repr(eikogram_svg.DocType("svg")) == 'DocType("svg")'
    assert (
        repr(eikogram_svg.ProcessingInstruction("pi", " data"))
        == 'ProcessingInstruction(target="pi", content=" data")'
    )
    assert repr(eikogram_svg.XmlDeclaration('xml version="1.0"')) == (
        'XmlDeclaration("xml version=\\"1.0\\"")'
    )
    assert eikogram_svg.Text("a") == eikogram_svg.Text("a")
    assert eikogram_svg.Text("a") != eikogram_svg.Text("b")
    assert eikogram_svg.Text("a") != eikogram_svg.Comment("a")


def test_attribute_repr_equality_and_construction():
    attribute = eikogram_svg.Attribute("xlink:href", "#a")
    assert attribute.name == "xlink:href"
    assert attribute.value == "#a"
    assert attribute.prefix == "xlink"
    assert attribute.local_name == "href"
    assert attribute.namespace_uri is None
    assert attribute.lead == 1
    assert attribute.eq_lead == 0
    assert repr(attribute) == 'Attribute(name="xlink:href", value="#a")'
    assert attribute == eikogram_svg.Attribute("xlink:href", "#a")
    assert attribute != eikogram_svg.Attribute("xlink:href", "#b")
    declared = eikogram_svg.Attribute("xmlns:p", "urn:p")
    assert declared.is_namespace_declaration is True


def test_immutability():
    document = eikogram_svg.decode(SVG)
    with pytest.raises(AttributeError):
        document.root.name = "other"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        document.root = None  # type: ignore[misc]
    with pytest.raises(AttributeError):
        document.prolog = []  # type: ignore[misc]


def test_build_document_from_python_objects():
    rect = eikogram_svg.Element(
        "rect",
        [eikogram_svg.Attribute("width", "4")],
        namespace_uri="http://www.w3.org/2000/svg",
    )
    svg = eikogram_svg.Element(
        "svg",
        [eikogram_svg.Attribute("xmlns", "http://www.w3.org/2000/svg")],
        [rect],
        namespace_uri="http://www.w3.org/2000/svg",
    )
    document = eikogram_svg.Document(root=svg)
    assert eikogram_svg.serialize(document) == (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<rect width="4"/></svg>'
    )
    assert eikogram_svg.serialize_document(document) == (
        '<?xml version="1.0"?>'
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<rect width="4"/></svg>'
    )
    with_declaration = eikogram_svg.Document(
        prolog=[eikogram_svg.XmlDeclaration('xml version="1.0"')],
        root=eikogram_svg.Element("svg"),
        epilog=[eikogram_svg.Comment(" tail ")],
    )
    assert eikogram_svg.serialize_document(with_declaration) == (
        '<?xml version="1.0"?><svg/><!-- tail -->'
    )
    assert eikogram_svg.Document(root=eikogram_svg.Element("r")).root == (
        eikogram_svg.Element("r")
    )


def test_with_attribute_updates_in_place_or_appends():
    document = eikogram_svg.decode('<svg a="1" b="2"/>')
    updated = document.root.with_attribute("a", "9")
    assert updated is not document.root
    assert [attribute.name for attribute in updated.attributes] == ["a", "b"]
    assert updated.attribute("a") == "9"
    assert document.root.attribute("a") == "1"  # original untouched
    appended = document.root.with_attribute("c", "3")
    assert [attribute.name for attribute in appended.attributes] == ["a", "b", "c"]


def test_xml_declaration_node_from_decode():
    document = eikogram_svg.decode('<?xml version="1.0"?><svg/>')
    declaration = document.prolog[0]
    assert isinstance(declaration, eikogram_svg.XmlDeclaration)
    assert declaration.kind == "declaration"
    assert declaration.version == "1.0"
    assert declaration.encoding is None
    assert declaration.standalone is None
    assert repr(document) == 'Document(prolog=1, root="svg", epilog=0)'


def test_serialize_profiles():
    document = eikogram_svg.decode("<r><a></a></r>")
    assert eikogram_svg.serialize(document) == "<r><a/></r>"
    assert eikogram_svg.serialize(document, "ruby_xml") == "<r><a/></r>"
    assert eikogram_svg.serialize(document, "emfsvg_svg_builder") == "<r><a /></r>"
    assert document.serialize() == "<r><a/></r>"
    assert document.serialize("emfsvg_svg_builder") == "<r><a /></r>"
    assert eikogram_svg.roundtrip("<r><a></a></r>") == "<r><a/></r>"
    assert (
        eikogram_svg.roundtrip("<r><a></a></r>", profile="emfsvg_svg_builder")
        == "<r><a /></r>"
    )


def test_serialize_document_keeps_the_envelope():
    source = '<?xml version="1.0"?><!-- c --><r><a/></r><!-- tail -->'
    assert eikogram_svg.serialize_document(eikogram_svg.decode(source)) == (
        '<?xml version="1.0"?><!-- c --><r><a/></r><!-- tail -->'
    )


def test_unknown_profile_raises_svg_error():
    document = eikogram_svg.decode(SVG)
    with pytest.raises(eikogram_svg.SvgError, match="unknown profile") as excinfo:
        eikogram_svg.serialize(document, "bogus")
    assert isinstance(excinfo.value, ValueError)
    with pytest.raises(eikogram_svg.SvgError, match="unknown profile"):
        eikogram_svg.roundtrip(SVG, "bogus")


def test_malformed_xml_raises_xml_error():
    with pytest.raises(eikogram_svg.XmlError, match="invalid XML") as excinfo:
        eikogram_svg.decode("<svg>")
    assert isinstance(excinfo.value, eikogram_svg.SvgError)
    with pytest.raises(eikogram_svg.XmlError, match="extra content"):
        eikogram_svg.decode("<a/><b/>")
    with pytest.raises(eikogram_svg.XmlError):
        eikogram_svg.Document.parse("<svg>")


def test_rootless_content_raises_no_root_error():
    with pytest.raises(eikogram_svg.NoRootError, match="no root element"):
        eikogram_svg.decode("<!--only-->")
    with pytest.raises(eikogram_svg.NoRootError):
        eikogram_svg.decode("")


def test_wrong_argument_types_raise_type_error():
    with pytest.raises(TypeError, match="str or bytes"):
        eikogram_svg.decode(123)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="expected an Element"):
        eikogram_svg.Document(root="not an element")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="expected a Node instance"):
        eikogram_svg.Element("svg", children=["not a node"])  # type: ignore[list-item]
    with pytest.raises(TypeError, match="children must be a sequence of Node"):
        eikogram_svg.Element("svg", children=5)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="attributes must be a sequence of Attribute"):
        eikogram_svg.Element("svg", attributes=["not an attribute"])  # type: ignore[list-item]


def test_invalid_utf8_bytes():
    with pytest.raises(UnicodeDecodeError):
        eikogram_svg.decode(b"<svg>\xff</svg>")
