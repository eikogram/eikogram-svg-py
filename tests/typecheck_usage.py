"""Typed usage sample for the eikogram_svg stubs; checked with mypy --strict in CI.

Not collected by pytest (the file name does not match the test pattern).
"""

from __future__ import annotations

import eikogram_svg
from eikogram_svg import (
    Attribute,
    CData,
    Comment,
    DocType,
    Document,
    Element,
    Node,
    ProcessingInstruction,
    SvgError,
    SvgTransform,
    SvgTransformPipeline,
    Text,
    XmlDeclaration,
)

svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="4"/></svg>'
document: Document = eikogram_svg.decode(svg)
document_from_bytes: Document = eikogram_svg.decode(svg.encode("utf-8"))
root: Element | None = document.root
if root is not None:
    name: str = root.name
    namespace_uri: str | None = root.namespace_uri
    attributes: list[Attribute] = root.attributes
    children: list[Node] = root.children
    child_elements: list[Element] = root.child_elements
    width: str | None = root.attribute("width")
    updated: Element = root.with_attribute("width", "4")
    kind: str = root.kind

prolog: list[Node] = document.prolog
epilog: list[Node] = document.epilog
elements: list[Element] = document.elements()
serialized: str = document.serialize()
serialized_emf: str = document.serialize("emfsvg_svg_builder")

parsed: Document = Document.parse(svg)
built: Document = Document(
    [XmlDeclaration('xml version="1.0"')],
    Element("svg", [Attribute("width", "4")], [Text("x")]),
    [Comment(" tail ")],
)
example: Element = Element(
    "svg",
    [Attribute("xmlns", "http://www.w3.org/2000/svg")],
    [
        Text("a"),
        CData("b"),
        Comment("c"),
        DocType("svg"),
        ProcessingInstruction("pi", " data"),
        XmlDeclaration('xml version="1.0"'),
    ],
    namespace_uri="http://www.w3.org/2000/svg",
    trail=0,
)
attribute: Attribute = Attribute("xlink:href", "#a", namespace_uri=None, lead=1, eq_lead=0)
attribute_name: str = attribute.name
attribute_value: str = attribute.value
attribute_ns: str | None = attribute.namespace_uri
attribute_lead: int = attribute.lead
attribute_eq_lead: int = attribute.eq_lead
attribute_local: str = attribute.local_name
attribute_prefix: str | None = attribute.prefix
is_declaration: bool = attribute.is_namespace_declaration

out: str = eikogram_svg.serialize(document)
out_emf: str = eikogram_svg.serialize(document, "emfsvg_svg_builder")
out_doc: str = eikogram_svg.serialize_document(document)
rt: str = eikogram_svg.roundtrip(svg, profile="ruby_xml")
version: str = eikogram_svg.__version__

try:
    eikogram_svg.decode("<svg>")
except eikogram_svg.XmlError as exc:
    message: str = str(exc)
except SvgError as exc:
    message2: str = str(exc)

# Transform pipeline
transform: SvgTransform = SvgTransform.disambiguate(1, {"shape": 2})
suffix_step: SvgTransform = SvgTransform.suffix_classes(1)
bind_step: SvgTransform = SvgTransform.bind_namespaces(
    bind={"link": "http://www.w3.org/1999/xlink"}, unbind=["xlink"], remap={}
)
graft_step: SvgTransform = SvgTransform.graft_into("<svg/>")
step_name: str = transform.name
applied: str = transform.apply(svg)
pipeline: SvgTransformPipeline = SvgTransformPipeline(
    [transform, suffix_step, bind_step]
)
extended: SvgTransformPipeline = pipeline.then([SvgTransform.bind_namespaces()])
profile: str | None = pipeline.profile
steps: list[SvgTransform] = pipeline.steps
result: str = pipeline.call(svg)

# Submodules
from eikogram_svg import (  # noqa: E402
    class_suffixer,
    css,
    datauri,
    id_disambiguator,
    input_policy,
    mutation,
    namespace,
    namespace_binding,
    scan,
    svg_document,
    svg_mapping,
)

datauri_obj: datauri.Datauri = datauri.Datauri.parse("data:image/svg+xml;base64,PHN2Zy8+")
mime: str = datauri_obj.mime
is_svg: bool = datauri_obj.is_svg
content: str = datauri_obj.content()
svg_content: str = datauri_obj.svg_content()
encoded: str = datauri.strict_encode64(b"hello")
encoded_text: str = datauri.strict_encode64("hello")
decoded: bytes | None = datauri.strict_decode64(encoded)
from_uri: str = datauri.svg_content("data:image/svg+xml;base64,PHN2Zy8+")

input_policy.validate(svg)
input_policy.ensure_allowed(svg.encode("utf-8"))
forbidden: bool = input_policy.forbidden(b"<!DOCTYPE svg><svg/>")
sniffed: bool = input_policy.sniff_svg(b"<svg/>")

svg_uri: str = namespace.SVG_NAMESPACE_URI
xml_uri: str = namespace.XML_NAMESPACE_URI
xmlns_uri: str = namespace.XMLNS_NAMESPACE_URI
scope: namespace.NamespaceScope = namespace.NamespaceScope()
scope.declare("p", "urn:p")
resolved: str | None = scope.resolve("p")
mentioned: bool = scope.mentions("p")
qname: tuple[str | None, str] = namespace.split_qname("svg:a")
declaration: tuple[str, str] | None = namespace.namespace_declaration("xmlns", "urn:x")
namespace.validate_prefixes(document)
chain: str | None = namespace.resolve_prefix([scope], "p")

request: namespace_binding.BindingRequest = namespace_binding.BindingRequest(
    bind={"link": "http://www.w3.org/1999/xlink"}, unbind=["xlink"], remap={}
)
bound: dict[str, str] = request.bind
unbound: list[str] = request.unbind
remapped: dict[str, str] = request.remap
rewritten: str = namespace_binding.rewrite(
    svg, bind={"link": "http://www.w3.org/1999/xlink"}, unbind=["xlink"], remap={}
)

duplicates: dict[str, int] = id_disambiguator.duplicate_ids([svg])
rewritten_ids: str = id_disambiguator.rewrite(svg, "_inject_0", duplicates)
rewritten_classes: str = class_suffixer.rewrite(svg, "_inject_0")
grafted: str = eikogram_svg.graft.replace_root_content("<host/>", svg)
offset: int | None = scan.root_offset(svg)
envelope: str = scan.trailing_envelope(svg)

svg_doc: svg_document.SvgDocument = svg_document.SvgDocument(svg)
doc_content: str = svg_doc.content
doc_document: Document = svg_doc.document
svg_doc.namespace(1, links={}, base_dir=".", id_suffix=None)
svg_doc.remap_links({}, base_dir=".")
svg_doc.apply_index_suffix(0)
svg_doc.remove_processing_instructions()
css_updated: str = svg_document.update_ids_css_string("#a { fill: red }", ["a"], "x")

mapping: svg_mapping.SvgMapping = svg_mapping.SvgMapping(svg, base_dir=".", id_suffix=None)
mapping_from_caller: svg_mapping.SvgMapping = svg_mapping.SvgMapping.from_caller_document(
    document
)
mapped_document: Document = mapping.call()
mapped_xml: str = mapping.to_xml()
caller: Document | None = mapping.caller_document
mapping.write_back()
expanded: str = svg_mapping.expand_path("a.svg", "/tmp")

token_list: list[css.Token] = css.tokenize(".a { fill: red }")
rules: list[css.Rule] = css.parse_rules(".a { fill: red }")
preprocessed: str = css.preprocess("a\r\nb")
if token_list:
    token_kind: str = token_list[0].kind
    token_pos: int = token_list[0].pos
    token_raw: str = token_list[0].raw
    token_value: str = token_list[0].value
    token_name: str | None = token_list[0].name
    token_tokens: list[css.Token] = token_list[0].tokens
    token_start: str | None = token_list[0].start
    trivia: bool = token_list[0].is_trivia()
if rules:
    rule_kind: str = rules[0].kind
    rule_name: str | None = rules[0].name
    rule_prelude: list[css.Token] = rules[0].prelude
    rule_block: list[css.Token] | None = rules[0].block

all_elements: list[Element] = mutation.elements(example)
all_doc_elements: list[Element] = mutation.document_elements(document)
replaced: Document = mutation.replace_root_children(document, None)
written: Document = mutation.write_back(document, parsed)
named: bool = mutation.is_named(example, "svg", "http://www.w3.org/2000/svg")
