# eikogram-svg (Python)

Python bindings for the eikogram SVG model — the structured SVG tree
(elements, ORDERED attributes, text, CDATA, comments, processing
instructions, DOCTYPE, XML declaration) with byte-faithful decode and
serialize and the vector-manipulation engine, built with
[PyO3](https://github.com/PyO3/pyo3) + [maturin](https://github.com/PyO3/maturin).

The engine lives in the
[`eikogram-svg`](https://github.com/eikogram/eikogram-svg-ruby) crate
(`eikogram-svg` on crates.io, from its `vectory-rs` workspace) and lands here
as a Cargo dependency; this repository owns only the Python surface and the
packaging.

## Install

```sh
pip install eikogram-svg
```

## Usage

```python
import eikogram_svg

svg = (
    '<?xml version="1.0"?>\n'
    '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
    '<rect x="1" y="1" width="4" height="4" fill="#ff0000"/></svg>'
)

document = eikogram_svg.decode(svg)
document.root.name                      # "svg"
document.root.attribute("width")        # "10"
document.root.attributes[0].name        # "xmlns"
document.elements()                      # [Element(name='svg', ...), Element(name='rect', ...)]

out = eikogram_svg.serialize(document)               # RubyXml profile (default)
out = eikogram_svg.serialize(document, "emfsvg_svg_builder")
out = eikogram_svg.serialize_document(document)      # document.to_xml surface
out = eikogram_svg.roundtrip(svg)                    # decode + serialize in one step
```

### Two serializer profiles

The serializer reproduces the Ruby producers' SVG output byte-for-byte.
Two explicit profiles exist — never a compromise between them:

* `"ruby_xml"` — the eikogram-svg writer's engine semantics
  (`root.to_xml`): emits the root subtree only, libxml2 escaping, `xmlns`
  declarations first.
* `"emfsvg_svg_builder"` — emfsvg's renderer serializer semantics: emits the
  whole document (recorded declaration, prolog, root, epilog) with
  SvgBuilder's escaping and whitespace quirks.

### The DOM model

`decode()` returns a `Document` with `prolog`, `root` (`Element`) and
`epilog`. Nodes are immutable value objects:

| Class | Fields |
|---|---|
| `Element` | `name`, `namespace_uri`, `attributes`, `children`, `trail`; `local_name`, `prefix`, `child_elements`, `attribute(name)`, `with_attribute(name, value)` |
| `Attribute` | `name`, `value`, `namespace_uri`, `lead`, `eq_lead`; `local_name`, `prefix`, `is_namespace_declaration` |
| `Text` | `text` |
| `CData` / `Comment` / `DocType` | `content` |
| `ProcessingInstruction` | `target`, `content` |
| `XmlDeclaration` | `raw`, `version`, `encoding`, `standalone` |

All node classes derive from `Node` and carry `kind` (`"element"`,
`"text"`, `"cdata"`, `"comment"`, `"processing_instruction"`,
`"declaration"`, `"doctype"`). Documents can also be built directly:

```python
rect = eikogram_svg.Element(
    "rect",
    [eikogram_svg.Attribute("width", "4")],
    namespace_uri="http://www.w3.org/2000/svg",
)
doc = eikogram_svg.Document(root=eikogram_svg.Element("svg", [eikogram_svg.Attribute("xmlns", "http://www.w3.org/2000/svg")], [rect]))
print(eikogram_svg.serialize_document(doc))
```

### Errors

Every failure raises a subclass of `eikogram_svg.SvgError`, itself a
subclass of `ValueError`:

| Exception | Failure |
|---|---|
| `XmlError` | The input is not well-formed XML |
| `NoRootError` | The input parsed but has no root element |
| `ParsingError` | A serialized boundary failed to parse (graft envelopes, pipeline inputs) |
| `TransformError` | An invalid transform sequence, scope mismatch, or invalid namespace request |
| `ConversionError` | A data URI conversion failure |
| `ForbiddenExternalReferenceError` | The input policy refused the content before parsing |

```python
import eikogram_svg

try:
    eikogram_svg.decode("<svg><unclosed")
except eikogram_svg.XmlError as exc:       # also an SvgError and a ValueError
    print(exc)                             # invalid XML: ...
```

### Transform pipeline

`SvgTransform` is an immutable, named operation at a serialized XML
boundary; `SvgTransformPipeline` owns ordering, profile and scope validation:

```python
from eikogram_svg import SvgTransform, SvgTransformPipeline

pipeline = SvgTransformPipeline([
    SvgTransform.disambiguate(1, {"shape": 2}),
    SvgTransform.suffix_classes(1),
    SvgTransform.bind_namespaces(bind={"link": "http://www.w3.org/1999/xlink"}),
])
pipeline.profile          # "svg_cleanup"
out = pipeline.call(svg)
```

`SvgTransform.graft_into(host_content)` captures a host document; the
`"graft"` and `"graft_then_svg_cleanup"` profiles replace its root content
while keeping the host envelope byte-for-byte. Invalid sequences raise
`TransformError` on construction; scope mismatches raise before any step
runs.

### Submodules

The crate's modules are preserved as Python submodules:

```python
from eikogram_svg import datauri, input_policy, namespace, namespace_binding
from eikogram_svg import id_disambiguator, class_suffixer, graft, scan
from eikogram_svg import svg_document, svg_mapping, transform, css, mutation

parsed = datauri.Datauri.parse("data:image/svg+xml;charset=utf-8;base64,PHN2Zy8+")
parsed.mime          # "image/svg+xml"
parsed.is_svg        # True
parsed.svg_content() # "<svg/>"

datauri.strict_encode64(b"hello world")   # "aGVsbG8gd29ybGQ="
datauri.strict_decode64("aGVsbG8gd29ybGQ=")  # b"hello world"

input_policy.validate(b"<!DOCTYPE svg><svg/>")   # accepted
input_policy.forbidden(b"<!DOCTYPE svg [<!ENTITY a 'b'>]><svg/>")  # True
input_policy.sniff_svg(b'<svg xmlns="x"/>')      # True

id_disambiguator.duplicate_ids([svg_a, svg_b])   # {"shape": 2, ...}
id_disambiguator.rewrite(svg_a, "_inject_0", {"shape": 2})
class_suffixer.rewrite(svg, "_inject_0")
graft.replace_root_content(host, processed)
scan.root_offset(svg)                 # byte offset of the root start tag (or None)
scan.trailing_envelope(svg)           # trailing whitespace/comments/PIs

doc = svg_document.SvgDocument(svg)
doc.namespace(1, links={}, base_dir=".")
doc.content

mapping = svg_mapping.SvgMapping(xml, base_dir="/tmp/base")
mapping.to_xml()
mapping.caller_document
```

| Submodule | Members |
|---|---|
| `datauri` | `Datauri` (`parse`, `mime`, `is_svg`, `content()`, `svg_content()`), `svg_content`, `strict_encode64`, `strict_decode64` |
| `input_policy` | `validate`, `ensure_allowed`, `forbidden`, `sniff_svg` |
| `namespace` | `SVG_NAMESPACE_URI`, `XML_NAMESPACE_URI`, `XMLNS_NAMESPACE_URI`, `NamespaceScope`, `split_qname`, `namespace_declaration`, `validate_prefixes`, `resolve_prefix` |
| `namespace_binding` | `BindingRequest`, `rewrite(content, bind=..., unbind=..., remap=...)` |
| `id_disambiguator` | `duplicate_ids`, `rewrite` |
| `class_suffixer` | `rewrite` |
| `graft` | `replace_root_content` |
| `scan` | `root_offset`, `trailing_envelope` |
| `svg_document` | `SvgDocument` (`content`, `document`, `namespace`, `remap_links`, `apply_index_suffix`, `remove_processing_instructions`), `update_ids_css_string` |
| `svg_mapping` | `SvgMapping` (`from_caller_document`, `call`, `to_xml`, `caller_document`, `write_back`), `expand_path` |
| `transform` | `SvgTransform`, `SvgTransformPipeline` (also re-exported at the package root) |
| `css` | `Token`, `Rule`, `preprocess`, `tokenize`, `parse_rules` |
| `mutation` | `elements`, `document_elements`, `replace_root_children`, `write_back`, `is_named` |

Functions taking XML content accept `str` or UTF-8 `bytes`. Binary inputs
(`strict_encode64`, `forbidden`, `sniff_svg`) accept `bytes` (or `bytearray`)
or a `str` encoded as UTF-8.

## Python API

| Member | Description |
|---|---|
| `decode(content)` | XML content (`str` or UTF-8 `bytes`) -> `Document` |
| `serialize(document, profile="ruby_xml")` | Serialize with `"ruby_xml"` or `"emfsvg_svg_builder"` |
| `serialize_document(document)` | The `document.to_xml` surface (declaration, prolog, root, epilog) |
| `roundtrip(content, profile="ruby_xml")` | Decode and serialize in one step |
| `Document`, `Element`, `Attribute`, `Node`, `Text`, `CData`, `Comment`, `ProcessingInstruction`, `XmlDeclaration`, `DocType` | The DOM value classes |
| `SvgTransform`, `SvgTransformPipeline` | The serialized-boundary transform engine |
| `SvgError` and subclasses | The exception hierarchy (each subclasses `ValueError`) |
| `__version__` | The package version (`"0.1.0"`) |

## Typing

The package ships PEP 561 type information (`python/eikogram_svg/py.typed`,
`__init__.pyi` and one stub per submodule), so mypy and pyright see the full
API, including `Literal` types for profiles, node kinds, CSS token kinds and
step names.

```sh
mypy --strict your_script.py
```

## Development

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install maturin pytest mypy
maturin develop            # builds the extension into the venv
python -m pytest -q
mypy --strict tests/typecheck_usage.py   # checks the shipped stubs

cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

Layout: the Rust extension crate is `src/lib.rs`; `python/eikogram_svg/`
holds the package `__init__.py`, the type stubs (`__init__.pyi` plus one
`.pyi` per submodule) and the `py.typed` marker (maturin's mixed source
layout, `python-source = "python"`), and the compiled extension is placed
inside the package at build time.

`eikogram-svg` is a crates.io dependency in `Cargo.toml`. To pick up a newer
engine release, bump the version there (and refresh `Cargo.lock`).

The crate's Rust-side `eikogram` drawing-model projection (`svg_to_eikogram`,
`drawing_to_svg_string`) is not exposed here; these bindings cover the SVG
model and its manipulation engine.

## License

BSD-2-Clause. Same as the engine.
