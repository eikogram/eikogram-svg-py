"""The derived serializer rules (subset of the Rust crate's rule test suite)."""

from __future__ import annotations

import eikogram_svg


def ruby(content: str) -> str:
    return eikogram_svg.roundtrip(content, "ruby_xml")


def emf(content: str) -> str:
    return eikogram_svg.roundtrip(content, "emfsvg_svg_builder")


def test_empty_elements_serialize_self_closing():
    assert ruby("<r><a></a></r>") == "<r><a/></r>"
    assert ruby("<r><a/></r>") == "<r><a/></r>"
    assert emf("<r><a></a></r>") == "<r><a /></r>"
    assert emf("<r><a/></r>") == "<r><a /></r>"


def test_whitespace_only_text_survives():
    assert ruby("<r>\n  <a/>\n</r>") == "<r>\n  <a/>\n</r>"


def test_text_escaping_matches_producer():
    assert (
        ruby("<r><t>a &gt; b &amp; c &lt; d</t></r>")
        == "<r><t>a &gt; b &amp; c &lt; d</t></r>"
    )
    assert ruby("<r><t>a > b &amp; c</t></r>") == "<r><t>a &gt; b &amp; c</t></r>"
    assert ruby("<r><t>it's a \"test\"</t></r>") == "<r><t>it's a \"test\"</t></r>"
    # CR re-escapes as a decimal character reference under RubyXml.
    assert ruby("<r><t>a&#xD;b</t></r>") == "<r><t>a&#13;b</t></r>"
    # Literal line ends normalize to LF at decode.
    assert ruby("<r><t>a\r\nb</t></r>") == "<r><t>a\nb</t></r>"
    assert ruby("<r><t>a\rb</t></r>") == "<r><t>a\nb</t></r>"
    assert ruby("<r><t>a\tb</t></r>") == "<r><t>a\tb</t></r>"


def test_attribute_escaping_ruby_xml():
    assert (
        ruby('<r a="a &amp; b &quot;c&quot; &lt; &gt; \'q\'"/>')
        == '<r a="a &amp; b &quot;c&quot; &lt; &gt; \'q\'"/>'
    )
    assert ruby('<r a="a&#9;b&#10;c&#13;d"/>') == '<r a="a&#9;b&#10;c&#13;d"/>'


def test_attribute_escaping_emfsvg_svg_builder():
    assert emf('<r a="a&#9;b&#10;c&#13;d"/>') == '<r a="a\tb\nc\rd" />'


def test_cdata_preserved_and_not_merged():
    assert ruby("<r><t><![CDATA[<x>&y]]></t></r>") == "<r><t><![CDATA[<x>&y]]></t></r>"
    assert ruby("<r><t>a<![CDATA[b]]>c</t></r>") == "<r><t>a<![CDATA[b]]>c</t></r>"
    assert (
        ruby("<r><style><![CDATA[ a > b ]]></style></r>")
        == "<r><style><![CDATA[ a > b ]]></style></r>"
    )


def test_comments_and_pis_survive():
    assert ruby("<r><!-- a -- b --></r>") == "<r><!-- a -- b --></r>"
    assert (
        ruby("<r><t>a</t><!-- c --><t>b</t></r>")
        == "<r><t>a</t><!-- c --><t>b</t></r>"
    )
    assert (
        ruby("<r><t>x</t><?pi data?><t>y</t></r>")
        == "<r><t>x</t><?pi data?><t>y</t></r>"
    )


def test_namespace_declarations_lead_under_ruby_xml():
    # libxml2 emits nsDef before properties: xmlns/xmlns:* come first.
    assert ruby('<r a="x" xmlns:p="urn:p" b="y"/>') == '<r xmlns:p="urn:p" a="x" b="y"/>'
    # EmfsvgSvgBuilder keeps pure model order.
    assert emf('<r a="x" xmlns:p="urn:p" b="y"/>') == '<r a="x" xmlns:p="urn:p" b="y" />'


def test_ruby_xml_emits_root_subtree_only():
    source = '<?xml version="1.0"?><!-- c --><r><a/></r><!-- tail -->'
    assert ruby(source) == "<r><a/></r>"


def test_emfsvg_builder_emits_the_whole_document():
    source = '<?xml version="1.0"?><!-- c --><r><a/></r><!-- tail -->'
    assert emf(source) == '<?xml version="1.0"?><!-- c --><r><a /></r><!-- tail -->'
    # The recorded declaration is preserved verbatim, double space included.
    assert (
        emf('<?xml version="1.0"  encoding="UTF-8" standalone="no"?><r/>')
        == '<?xml version="1.0"  encoding="UTF-8" standalone="no"?><r />'
    )


def test_roundtrip_is_byte_stable():
    for source in (
        "<r><a></a></r>",
        "<r>\n  <a/>\n</r>",
        '<r a="v">text<!-- c --><b/></r>',
        '<?xml version="1.0"?><r><![CDATA[x]]></r>',
    ):
        first = ruby(source)
        assert ruby(first) == first
        first_emf = emf(source)
        assert emf(first_emf) == first_emf
