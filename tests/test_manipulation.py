"""The manipulation engine: id disambiguation, class suffixing, grafting,
SvgDocument, SvgMapping, namespaces and mutation helpers."""

from __future__ import annotations

import base64

import pytest

import eikogram_svg
from eikogram_svg import (
    class_suffixer,
    graft,
    id_disambiguator,
    mutation,
    namespace,
    namespace_binding,
    scan,
    svg_document,
    svg_mapping,
)

SVG_A = (
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">\n'
    "  <defs>\n"
    '    <linearGradient id="grad"><stop stop-color="red"/></linearGradient>\n'
    '    <clipPath id="clip"><rect width="1" height="1"/></clipPath>\n'
    "  </defs>\n"
    "  <style>#grad { fill: url(#grad) }</style>\n"
    '  <use xlink:href="#grad" href="#grad"/>\n'
    '  <g id="shape"><path clip-path="url(#clip)" style="fill: url(#grad)"/></g>\n'
    "</svg>\n"
)

SVG_B = (
    '<svg xmlns="http://www.w3.org/2000/svg">\n'
    "  <defs>\n"
    '    <linearGradient id="grad"><stop stop-color="blue"/></linearGradient>\n'
    '    <clipPath id="clip"><rect width="2" height="2"/></clipPath>\n'
    "  </defs>\n"
    '  <g id="shape"><circle id="dot" r="1"/></g>\n'
    '  <use xlink:href="#grad"/>\n'
    '  <path clip-path="url(#clip)"/>\n'
    '  <path marker-mid="url(#marker-only)"/>\n'
    "</svg>\n"
)


def test_duplicate_ids_counts_collisions():
    dupes = id_disambiguator.duplicate_ids([SVG_A, SVG_B])
    assert dupes == {"shape": 2, "grad": 2, "clip": 2}
    assert "dot" not in dupes
    assert "marker-only" not in dupes
    # bytes inputs are accepted too
    assert id_disambiguator.duplicate_ids([SVG_A.encode(), SVG_B.encode()]) == dupes


def test_duplicate_ids_of_a_single_document_is_empty():
    assert id_disambiguator.duplicate_ids([SVG_A]) == {}


def test_disambiguator_rewrites_ids_and_references():
    dupes = id_disambiguator.duplicate_ids([SVG_A, SVG_B])
    out_a = id_disambiguator.rewrite(SVG_A, "_inject_0", dupes)
    out_b = id_disambiguator.rewrite(SVG_B, "_inject_1", dupes)
    assert 'id="shape_inject_0"' in out_a
    assert 'id="shape_inject_1"' in out_b
    assert 'id="grad_inject_0"' in out_a
    assert 'id="clip_inject_0"' in out_a
    assert 'xlink:href="#grad_inject_0"' in out_a
    assert 'href="#grad_inject_0"' in out_a
    assert "url(#grad_inject_0)" in out_a
    assert "url(#clip_inject_0)" in out_a
    # unique ids stay untouched
    assert 'id="dot"' in out_b
    assert "url(#marker-only)" in out_b


def test_disambiguator_none_duplicate_ids_is_empty():
    assert id_disambiguator.rewrite(SVG_A, "_inject_0", None) == id_disambiguator.rewrite(
        SVG_A, "_inject_0", {}
    )


def test_disambiguator_rejects_malformed_xml():
    with pytest.raises(eikogram_svg.XmlError):
        id_disambiguator.duplicate_ids(["<svg>"])
    with pytest.raises(eikogram_svg.XmlError):
        id_disambiguator.rewrite("<svg>", "_inject_0", {})


def test_class_suffixer_rewrites_class_lists_and_selectors():
    source = (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        "<style>.foo { fill: red }</style>"
        '<g class="foo bar"/></svg>'
    )
    out = class_suffixer.rewrite(source, "_inject_0")
    assert ".foo_inject_0" in out
    assert 'class="foo_inject_0 bar_inject_0"' in out
    # idempotent: an already-suffixed token is left alone
    assert class_suffixer.rewrite(out, "_inject_0") == out


def test_class_suffixer_leaves_comments_and_cdata():
    source = (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        "<style>.foo { fill: red }<!-- keep --></style>"
        '<g class="foo"/></svg>'
    )
    out = class_suffixer.rewrite(source, "_s")
    assert "<!-- keep -->" in out
    assert ".foo_s" in out


def test_graft_preserves_the_host_envelope():
    host = (
        '<?xml version="1.0"?><!--before--><?host keep?>'
        '<!DOCTYPE article><article id="host"><old/></article><!--after--><?tail keep?>'
    )
    processed = '<svg xmlns="http://www.w3.org/2000/svg"><new/></svg>'
    out = graft.replace_root_content(host, processed)
    assert out.startswith('<?xml version="1.0"?><!--before--><?host keep?><!DOCTYPE article>')
    assert out.endswith("</article><!--after--><?tail keep?>")
    assert 'id="host"' in out
    assert "<old" not in out
    assert "<new" in out
    # idempotent when applied repeatedly
    assert graft.replace_root_content(out, processed) == out


def test_graft_errors():
    with pytest.raises(eikogram_svg.ParsingError, match="invalid host_content XML"):
        graft.replace_root_content("<host>", "<x/>")
    with pytest.raises(eikogram_svg.ParsingError, match="host_content has no document root"):
        graft.replace_root_content("<!--only-->", "<x/>")
    with pytest.raises(eikogram_svg.ParsingError, match="invalid processed_content XML"):
        graft.replace_root_content("<host/>", "<x>")


def test_scan_helpers():
    content = '<?xml version="1.0"?><!-- c --><?pi x?><svg/>'
    assert scan.root_offset(content) == content.index("<svg/>")
    assert scan.root_offset("<a/>") == 0
    assert scan.root_offset("<!--only-->") is None
    assert scan.root_offset("") is None
    assert scan.trailing_envelope("<a/> x \n<!-- t --><?p y?> \n") == " \n<!-- t --><?p y?> \n"
    assert scan.trailing_envelope("<a/></b>") == ""


def test_svg_document_index_suffix():
    document = svg_document.SvgDocument(
        '<svg xmlns="http://www.w3.org/2000/svg" id="a"><use href="#a"/></svg>'
    )
    assert repr(document) == 'SvgDocument(root="svg")'
    document.apply_index_suffix(42)
    assert document.content == (
        '<svg xmlns="http://www.w3.org/2000/svg" id="a_000000042">'
        '<use href="#a_000000042"/></svg>'
    )
    assert document.document.root.attribute("id") == "a_000000042"


def test_svg_document_namespace_stages():
    document = svg_document.SvgDocument(
        '<svg xmlns="http://www.w3.org/2000/svg" id="a"><use href="#a"/></svg>'
    )
    document.namespace(1, links={}, base_dir=".", id_suffix="DOC")
    assert document.content == (
        '<svg xmlns="http://www.w3.org/2000/svg" id="a_DOC_000000001">'
        '<use href="#a_DOC_000000001"/></svg>'
    )


def test_svg_document_remap_links_and_remove_pis():
    document = svg_document.SvgDocument(
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<a href="http://example.com"><g/></a><?pi x?></svg>'
    )
    document.remap_links({"http://example.com": "#t1"}, ".")
    assert 'href="#t1"' in document.content
    document.remove_processing_instructions()
    assert "<?pi" not in document.content


def test_svg_document_update_ids_css_string():
    assert svg_document.update_ids_css_string("#a { fill: red }", ["a"], "x") == (
        "#a_x { fill: red }"
    )
    assert svg_document.update_ids_css_string("[id = 'a'] { fill: red }", ["a"], "x") == (
        "[id='a_x'] { fill: red }"
    )
    assert svg_document.update_ids_css_string("#ab { fill: red }", ["a"], "x") == (
        "#ab { fill: red }"
    )


def test_svg_document_rejects_malformed_xml():
    with pytest.raises(eikogram_svg.XmlError):
        svg_document.SvgDocument("<svg>")


SVGMAP = (
    "<doc>\n"
    "<svgmap>\n"
    "<figure>\n"
    '<svg xmlns="http://www.w3.org/2000/svg" id="pic">'
    '<a href="http://example.com"><rect width="1" height="1"/></a>'
    '<use href="#dot"/><circle id="dot" r="1"/></svg>\n'
    "</figure>\n"
    '<target href="http://example.com"><link target="#t1"/></target>\n'
    "</svgmap>\n"
    "</doc>"
)


def test_svg_mapping_to_xml():
    mapping = svg_mapping.SvgMapping(SVGMAP, base_dir=".")
    out = mapping.to_xml()
    assert "svgmap" not in out
    assert '<a href="#t1">' in out
    assert 'id="pic_000000000"' in out
    assert 'id="dot_000000000"' in out
    assert 'href="#dot_000000000"' in out


def test_svg_mapping_id_suffix():
    mapping = svg_mapping.SvgMapping(SVGMAP, ".", "DOC_1")
    out = mapping.to_xml()
    assert 'id="pic_DOC_1_000000000"' in out
    assert 'id="dot_DOC_1_000000000"' in out


def test_svg_mapping_caller_document_write_back():
    caller = eikogram_svg.decode(SVGMAP)
    mapping = svg_mapping.SvgMapping.from_caller_document(caller, ".", None)
    assert mapping.caller_document == caller
    processed = mapping.call()
    assert "svgmap" not in eikogram_svg.serialize_document(processed)
    caller_after = mapping.caller_document
    assert caller_after is not None
    names = [element.name for element in caller_after.elements()]
    assert "svgmap" not in names
    assert "figure" in names
    # write_back re-applies the processed root children to the caller document
    mapping.write_back()
    assert "svgmap" not in [
        element.name for element in mapping.caller_document.elements()
    ]


def test_svg_mapping_reads_image_files(tmp_path):
    inner = (
        '<svg xmlns="http://www.w3.org/2000/svg" id="pic">'
        '<rect width="2" height="2"/></svg>'
    )
    (tmp_path / "pic.svg").write_text(inner, encoding="utf-8")
    xml = (
        "<doc><svgmap><figure>"
        '<image src="pic.svg"/>'
        "</figure></svgmap></doc>"
    )
    mapping = svg_mapping.SvgMapping(xml, base_dir=str(tmp_path))
    out = mapping.to_xml()
    assert 'id="pic_000000000"' in out
    assert "<oval" not in out
    assert "<rect width=\"2\" height=\"2\"/>" in out


def test_svg_mapping_processes_data_uri_images():
    inner = (
        '<svg xmlns="http://www.w3.org/2000/svg" id="pic">'
        '<rect width="2" height="2"/></svg>'
    )
    uri = "data:image/svg+xml;charset=utf-8;base64," + base64.b64encode(
        inner.encode("utf-8")
    ).decode("ascii")
    xml = f"<doc><svgmap><figure><image src=\"{uri}\"/></figure></svgmap></doc>"
    out = svg_mapping.SvgMapping(xml).to_xml()
    assert 'id="pic_000000000"' in out


def test_svg_mapping_rejects_malformed_xml():
    with pytest.raises(eikogram_svg.XmlError):
        svg_mapping.SvgMapping("<doc>")


def test_expand_path():
    assert svg_mapping.expand_path("/abs/x", "/tmp/base") == "/abs/x"
    assert svg_mapping.expand_path("a/b.svg", "/tmp/base/") == "/tmp/base/a/b.svg"
    assert svg_mapping.expand_path("a/b.svg", ".") == "a/b.svg"
    assert svg_mapping.expand_path("a/b.svg", "") == "a/b.svg"


def test_namespace_constants_and_split_qname():
    assert namespace.SVG_NAMESPACE_URI == "http://www.w3.org/2000/svg"
    assert namespace.XML_NAMESPACE_URI == "http://www.w3.org/XML/1998/namespace"
    assert namespace.XMLNS_NAMESPACE_URI == "http://www.w3.org/2000/xmlns/"
    assert namespace.split_qname("svg") == (None, "svg")
    assert namespace.split_qname("svg:a") == ("svg", "a")
    assert namespace.split_qname(":a") == ("", "a")


def test_namespace_declaration():
    assert namespace.namespace_declaration("xmlns", "urn:d") == ("", "urn:d")
    assert namespace.namespace_declaration("xmlns:p", "urn:p") == ("p", "urn:p")
    assert namespace.namespace_declaration("href", "urn:p") is None


def test_namespace_scope():
    scope = namespace.NamespaceScope()
    assert repr(scope) == "NamespaceScope()"
    scope.declare("p", "urn:p")
    assert scope.resolve("p") == "urn:p"
    assert scope.mentions("p") is True
    assert scope.mentions("q") is False
    assert scope.resolve("q") is None
    scope.declare("p", "")  # undeclare
    assert scope.resolve("p") is None
    assert scope.mentions("p") is True


def test_resolve_prefix_chain_and_implicit_xml():
    outer = namespace.NamespaceScope()
    outer.declare("p", "urn:p")
    inner = namespace.NamespaceScope()
    inner.declare("p", "")
    assert namespace.resolve_prefix([outer], "p") == "urn:p"
    assert namespace.resolve_prefix([outer, inner], "p") is None
    assert namespace.resolve_prefix([], "xml") == namespace.XML_NAMESPACE_URI
    assert namespace.resolve_prefix([], "missing") is None


def test_validate_prefixes():
    document = eikogram_svg.decode(
        '<svg xmlns="http://www.w3.org/2000/svg"><g/></svg>'
    )
    assert namespace.validate_prefixes(document) is None
    with pytest.raises(eikogram_svg.XmlError, match="unbound element prefix"):
        namespace.validate_prefixes(eikogram_svg.decode("<a:svg/>"))


def test_namespace_binding_rewrite():
    source = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink">'
        '<a xlink:href="#x"/></svg>'
    )
    out = namespace_binding.rewrite(
        source,
        bind={"link": "http://www.w3.org/1999/xlink"},
        unbind=["xlink"],
        remap={"http://www.w3.org/1999/xlink": "link"},
    )
    assert "xmlns:link=" in out
    assert "link:href=" in out
    assert "xmlns:xlink=" not in out


def test_namespace_binding_request():
    request = namespace_binding.BindingRequest(
        bind={"p": "urn:p"}, unbind=["q"], remap={"urn:u": "u"}
    )
    assert request.bind == {"p": "urn:p"}
    assert request.unbind == ["q"]
    assert request.remap == {"urn:u": "u"}
    assert repr(request) == "BindingRequest(bind=1, unbind=1, remap=1)"
    empty = namespace_binding.BindingRequest()
    assert empty.bind == {}
    assert empty.unbind == []
    assert empty.remap == {}
    with pytest.raises(eikogram_svg.TransformError, match="invalid or reserved prefix"):
        namespace_binding.BindingRequest(bind={"xml": "urn:x"})
    with pytest.raises(eikogram_svg.TransformError, match="target also requested for unbind"):
        namespace_binding.rewrite(
            '<svg xmlns="http://www.w3.org/2000/svg"/>',
            bind={"a": "urn:a"},
            unbind=["a"],
        )


def test_mutation_helpers():
    document = eikogram_svg.decode("<r><a><b/></a><c/></r>")
    names = [element.name for element in mutation.document_elements(document)]
    assert names == ["r", "a", "b", "c"]
    assert [element.name for element in mutation.elements(document.root)] == [
        "r",
        "a",
        "b",
        "c",
    ]
    replaced = mutation.replace_root_children(document, [eikogram_svg.Element("x")])
    assert eikogram_svg.serialize(replaced) == "<r><x/></r>"
    assert eikogram_svg.serialize(document) == "<r><a><b/></a><c/></r>"
    replaced_none = mutation.replace_root_children(document, None)
    assert eikogram_svg.serialize(replaced_none) == "<r/>"

    caller = eikogram_svg.decode("<caller><old/></caller>")
    processed = eikogram_svg.decode("<p><a/><b/></p>")
    written = mutation.write_back(caller, processed)
    assert eikogram_svg.serialize(written) == "<caller><a/><b/></caller>"
    assert eikogram_svg.serialize(caller) == "<caller><old/></caller>"

    assert mutation.is_named(document.root, "r") is True
    assert mutation.is_named(document.root, "a") is False
    svg_root = eikogram_svg.decode('<svg xmlns="http://www.w3.org/2000/svg"/>').root
    assert mutation.is_named(svg_root, "svg") is False
    assert (
        mutation.is_named(svg_root, "svg", "http://www.w3.org/2000/svg") is True
    )
