//! Python bindings for the `eikogram-svg` SVG model.
//!
//! The extension module is a thin PyO3 shell over the published `eikogram-svg`
//! crate: every behavior (decoding, both serializer profiles, the DOM model,
//! the vector-manipulation engine, the transform pipeline, data URIs and the
//! input policy) comes from the Rust core; this crate only converts between
//! Python objects and the core's data model.
//!
//! ```python
//! import eikogram_svg
//!
//! document = eikogram_svg.decode("<svg xmlns=\"http://www.w3.org/2000/svg\"><rect/></svg>")
//! document.root.name                        # "svg"
//! document.root.attribute("xmlns")          # "http://www.w3.org/2000/svg"
//! out = eikogram_svg.serialize(document)    # RubyXml profile bytes
//! out = eikogram_svg.roundtrip("<svg><a></a></svg>", "emfsvg_svg_builder")
//! ```
//!
//! The crate's module structure is preserved as Python submodules:
//! `eikogram_svg.datauri`, `eikogram_svg.input_policy`,
//! `eikogram_svg.namespace`, `eikogram_svg.namespace_binding`,
//! `eikogram_svg.id_disambiguator`, `eikogram_svg.class_suffixer`,
//! `eikogram_svg.graft`, `eikogram_svg.scan`, `eikogram_svg.svg_document`,
//! `eikogram_svg.svg_mapping`, `eikogram_svg.transform`, `eikogram_svg.css`
//! and `eikogram_svg.mutation`.

use std::collections::HashMap;
use std::path::Path;

use pyo3::create_exception;
use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyByteArray, PyBytes, PyDict, PyModule};

use ::eikogram_svg as ek;

// ---------------------------------------------------------------------------
// Exceptions
// ---------------------------------------------------------------------------

create_exception!(
    eikogram_svg,
    SvgError,
    PyValueError,
    "Base error of the eikogram-svg SVG model. Subclasses ValueError."
);
create_exception!(
    eikogram_svg,
    XmlError,
    SvgError,
    "The input is not well-formed XML."
);
create_exception!(
    eikogram_svg,
    NoRootError,
    SvgError,
    "The input parsed but has no root element."
);
create_exception!(
    eikogram_svg,
    ParsingError,
    SvgError,
    "A serialized boundary failed to parse (graft envelopes, pipeline inputs)."
);
create_exception!(
    eikogram_svg,
    TransformError,
    SvgError,
    "An invalid transform sequence, scope mismatch, or invalid namespace request."
);
create_exception!(
    eikogram_svg,
    ConversionError,
    SvgError,
    "A data URI conversion failure (unparseable data URI or unknown mime type)."
);
create_exception!(
    eikogram_svg,
    ForbiddenExternalReferenceError,
    SvgError,
    "The input policy refused the content before parsing (DTD internal subsets)."
);

fn error_to_py(error: ek::Error) -> PyErr {
    let message = error.to_string();
    match error {
        ek::Error::Xml(_) => XmlError::new_err(message),
        ek::Error::NoRoot => NoRootError::new_err(message),
        ek::Error::Parsing(_) => ParsingError::new_err(message),
        ek::Error::Transform(_) => TransformError::new_err(message),
        ek::Error::Conversion(_) => ConversionError::new_err(message),
        ek::Error::ForbiddenExternalReference(_) => {
            ForbiddenExternalReferenceError::new_err(message)
        }
    }
}

// ---------------------------------------------------------------------------
// Argument conversion helpers
// ---------------------------------------------------------------------------

/// Accepts a Python `str` (kept as-is) or `bytes`/`bytearray` (decoded as
/// UTF-8; invalid UTF-8 raises the standard `UnicodeDecodeError`).
fn text_arg(value: &Bound<'_, PyAny>, name: &str) -> PyResult<String> {
    if let Ok(text) = value.extract::<String>() {
        return Ok(text);
    }
    if let Ok(bytes) = value.cast::<PyBytes>() {
        return bytes
            .as_any()
            .call_method1("decode", ("utf-8",))?
            .extract::<String>();
    }
    if let Ok(bytearray) = value.cast::<PyByteArray>() {
        return bytearray
            .as_any()
            .call_method1("decode", ("utf-8",))?
            .extract::<String>();
    }
    Err(PyTypeError::new_err(format!("{name} must be str or bytes")))
}

/// Accepts `bytes`/`bytearray` or a `str` (encoded as UTF-8) and returns bytes.
fn bytes_arg(value: &Bound<'_, PyAny>, name: &str) -> PyResult<Vec<u8>> {
    if let Ok(text) = value.extract::<String>() {
        return Ok(text.into_bytes());
    }
    if let Ok(bytes) = value.cast::<PyBytes>() {
        return Ok(bytes.as_bytes().to_vec());
    }
    if let Ok(bytearray) = value.cast::<PyByteArray>() {
        return Ok(bytearray.to_vec());
    }
    Err(PyTypeError::new_err(format!("{name} must be bytes or str")))
}

/// Accepts a Python mapping (`dict`) or a sequence of `(str, str)` pairs.
fn pairs_arg(value: Option<&Bound<'_, PyAny>>, name: &str) -> PyResult<Vec<(String, String)>> {
    let Some(value) = value else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    if let Ok(dict) = value.cast::<PyDict>() {
        let mut out = Vec::with_capacity(dict.len());
        for (key, val) in dict.iter() {
            let key = key
                .extract::<String>()
                .map_err(|_| PyTypeError::new_err(format!("{name} keys must be str")))?;
            let val = val
                .extract::<String>()
                .map_err(|_| PyTypeError::new_err(format!("{name} values must be str")))?;
            out.push((key, val));
        }
        return Ok(out);
    }
    let bad = || {
        PyTypeError::new_err(format!(
            "{name} must be a mapping or a sequence of (str, str) pairs"
        ))
    };
    let mut out = Vec::new();
    for item in value.try_iter().map_err(|_| bad())? {
        let item = item?;
        out.push(item.extract::<(String, String)>().map_err(|_| bad())?);
    }
    Ok(out)
}

fn string_list_arg(value: Option<&Bound<'_, PyAny>>, name: &str) -> PyResult<Vec<String>> {
    let Some(value) = value else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    if value.extract::<String>().is_ok() {
        return Err(PyTypeError::new_err(format!(
            "{name} must be a sequence of str"
        )));
    }
    value
        .extract::<Vec<String>>()
        .map_err(|_| PyTypeError::new_err(format!("{name} must be a sequence of str")))
}

fn duplicate_ids_arg(value: Option<&Bound<'_, PyAny>>) -> PyResult<HashMap<String, usize>> {
    let Some(value) = value else {
        return Ok(HashMap::new());
    };
    if value.is_none() {
        return Ok(HashMap::new());
    }
    value
        .extract::<HashMap<String, usize>>()
        .map_err(|_| PyTypeError::new_err("duplicate_ids must be a mapping of str to int"))
}

fn parse_serialize_profile(profile: &str) -> PyResult<ek::Profile> {
    match profile.to_ascii_lowercase().as_str() {
        "ruby_xml" => Ok(ek::Profile::RubyXml),
        "emfsvg_svg_builder" => Ok(ek::Profile::EmfsvgSvgBuilder),
        _ => Err(SvgError::new_err(format!(
            "unknown profile {profile:?} (expected 'ruby_xml' or 'emfsvg_svg_builder')"
        ))),
    }
}

fn pairs_to_dict<'py>(py: Python<'py>, pairs: &[(String, String)]) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    for (key, value) in pairs {
        dict.set_item(key, value)?;
    }
    Ok(dict)
}

// ---------------------------------------------------------------------------
// DOM model: Node base class and leaf node classes
// ---------------------------------------------------------------------------

/// Base class of every SVG/XML document tree node.
///
/// The concrete node classes are `Element`, `Text`, `CData`, `Comment`,
/// `ProcessingInstruction`, `XmlDeclaration` and `DocType`.
#[pyclass(name = "Node", module = "eikogram_svg", subclass)]
pub struct PyNode;

/// An attribute with its raw qualified name and value.
///
/// Attribute order is source order — serialization fidelity depends on it.
#[pyclass(name = "Attribute", module = "eikogram_svg", frozen)]
pub struct PyAttribute {
    inner: ek::Attribute,
}

fn attribute_to_py(py: Python<'_>, attribute: &ek::Attribute) -> PyResult<Py<PyAny>> {
    Ok(Py::new(
        py,
        PyAttribute {
            inner: attribute.clone(),
        },
    )?
    .into_any())
}

fn attributes_from_py(value: Option<&Bound<'_, PyAny>>) -> PyResult<Vec<ek::Attribute>> {
    let Some(value) = value else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    let bad = || PyTypeError::new_err("attributes must be a sequence of Attribute");
    let mut attributes = Vec::new();
    for item in value.try_iter().map_err(|_| bad())? {
        let item = item?;
        let attribute = item
            .extract::<PyRef<'_, PyAttribute>>()
            .map_err(|_| bad())?;
        attributes.push(attribute.inner.clone());
    }
    Ok(attributes)
}

#[pymethods]
impl PyAttribute {
    #[new]
    #[pyo3(signature = (name, value = String::new(), *, namespace_uri = None, lead = 1, eq_lead = 0))]
    fn new(
        name: String,
        value: String,
        namespace_uri: Option<String>,
        lead: u8,
        eq_lead: u8,
    ) -> Self {
        PyAttribute {
            inner: ek::Attribute {
                name,
                value,
                namespace_uri,
                lead,
                eq_lead,
            },
        }
    }

    /// The raw qualified attribute name (e.g. `xlink:href`, `xmlns:xlink`).
    #[getter]
    fn name(&self) -> &str {
        &self.inner.name
    }

    /// The attribute value.
    #[getter]
    fn value(&self) -> &str {
        &self.inner.value
    }

    /// The resolved namespace URI, if any.
    #[getter]
    fn namespace_uri(&self) -> Option<&str> {
        self.inner.namespace_uri.as_deref()
    }

    /// The serializer's whitespace-before-attribute quirk count.
    #[getter]
    fn lead(&self) -> u8 {
        self.inner.lead
    }

    /// The serializer's name-to-`=` whitespace quirk count.
    #[getter]
    fn eq_lead(&self) -> u8 {
        self.inner.eq_lead
    }

    /// The local part of the qualified name (`xlink:href` -> `href`).
    #[getter]
    fn local_name(&self) -> &str {
        self.inner.local_name()
    }

    /// The lexical prefix (`xlink:href` -> `xlink`), if any.
    #[getter]
    fn prefix(&self) -> Option<&str> {
        self.inner.prefix()
    }

    /// True for `xmlns` and `xmlns:*` declarations.
    #[getter]
    fn is_namespace_declaration(&self) -> bool {
        self.inner.is_namespace_declaration()
    }

    fn __repr__(&self) -> String {
        format!(
            "Attribute(name={:?}, value={:?})",
            self.inner.name, self.inner.value
        )
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyAttribute>>()
            .is_ok_and(|other| self.inner == other.inner)
    }
}

/// An XML element with ORDERED attributes.
///
/// `name` is the raw qualified name as written (`svg:a`, `xmlns:xlink`);
/// `namespace_uri` is the resolved namespace.
#[pyclass(name = "Element", module = "eikogram_svg", extends = PyNode, frozen)]
pub struct PyElement {
    inner: ek::Element,
}

fn element_initializer(inner: ek::Element) -> PyClassInitializer<PyElement> {
    PyClassInitializer::from(PyNode).add_subclass(PyElement { inner })
}

fn element_to_py(py: Python<'_>, element: &ek::Element) -> PyResult<Py<PyAny>> {
    Ok(Py::new(py, element_initializer(element.clone()))?.into_any())
}

fn element_from_py(value: &Bound<'_, PyAny>) -> PyResult<ek::Element> {
    value
        .extract::<PyRef<'_, PyElement>>()
        .map(|element| element.inner.clone())
        .map_err(|_| PyTypeError::new_err("expected an Element instance"))
}

#[pymethods]
impl PyElement {
    #[new]
    #[pyo3(signature = (name, attributes = None, children = None, *, namespace_uri = None, trail = 0))]
    fn new(
        name: String,
        attributes: Option<&Bound<'_, PyAny>>,
        children: Option<&Bound<'_, PyAny>>,
        namespace_uri: Option<String>,
        trail: u8,
    ) -> PyResult<PyClassInitializer<Self>> {
        let attributes = attributes_from_py(attributes)?;
        let children = children_from_py(children)?;
        Ok(element_initializer(ek::Element {
            name,
            namespace_uri,
            attributes,
            children,
            trail,
        }))
    }

    /// The node kind: `"element"`.
    #[getter]
    fn kind(&self) -> &'static str {
        "element"
    }

    /// The raw qualified element name.
    #[getter]
    fn name(&self) -> &str {
        &self.inner.name
    }

    /// The resolved namespace URI, if any.
    #[getter]
    fn namespace_uri(&self) -> Option<&str> {
        self.inner.namespace_uri.as_deref()
    }

    /// The ordered attributes.
    #[getter]
    fn attributes(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        self.inner
            .attributes
            .iter()
            .map(|attribute| attribute_to_py(py, attribute))
            .collect()
    }

    /// The child nodes (elements, text, CDATA, comments, PIs, ...).
    #[getter]
    fn children(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        self.inner
            .children
            .iter()
            .map(|child| node_to_py(py, child))
            .collect()
    }

    /// The serializer's whitespace quirk count before the open tag's `>`.
    #[getter]
    fn trail(&self) -> u8 {
        self.inner.trail
    }

    /// The local part of the qualified name (`svg:a` -> `a`).
    #[getter]
    fn local_name(&self) -> &str {
        self.inner.local_name()
    }

    /// The lexical prefix (`svg:a` -> `svg`), if any.
    #[getter]
    fn prefix(&self) -> Option<&str> {
        self.inner.prefix()
    }

    /// Child elements only (skipping text, comments and other non-element nodes).
    #[getter]
    fn child_elements(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        self.inner
            .child_elements()
            .map(|element| element_to_py(py, element))
            .collect()
    }

    /// The value of the first attribute with the given raw name, or `None`.
    fn attribute(&self, name: &str) -> Option<String> {
        self.inner.attribute(name).map(str::to_string)
    }

    /// A copy of this element with the attribute set: an existing attribute
    /// of the same name is updated in place, otherwise one is appended.
    fn with_attribute(&self, py: Python<'_>, name: &str, value: &str) -> PyResult<Py<PyAny>> {
        let mut element = self.inner.clone();
        element.set_attribute(name, value);
        element_to_py(py, &element)
    }

    fn __repr__(&self) -> String {
        format!(
            "Element(name={:?}, attributes={}, children={})",
            self.inner.name,
            self.inner.attributes.len(),
            self.inner.children.len()
        )
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyElement>>()
            .is_ok_and(|other| self.inner == other.inner)
    }
}

/// Character data (an XML text node).
#[pyclass(name = "Text", module = "eikogram_svg", extends = PyNode, frozen)]
pub struct PyText {
    text: String,
}

fn text_initializer(text: String) -> PyClassInitializer<PyText> {
    PyClassInitializer::from(PyNode).add_subclass(PyText { text })
}

#[pymethods]
impl PyText {
    #[new]
    fn new(text: String) -> PyClassInitializer<Self> {
        text_initializer(text)
    }

    /// The node kind: `"text"`.
    #[getter]
    fn kind(&self) -> &'static str {
        "text"
    }

    /// The character data.
    #[getter]
    fn text(&self) -> &str {
        &self.text
    }

    fn __repr__(&self) -> String {
        format!("Text({:?})", self.text)
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyText>>()
            .is_ok_and(|other| self.text == other.text)
    }
}

/// A CDATA section; `content` is the raw text between the delimiters.
#[pyclass(name = "CData", module = "eikogram_svg", extends = PyNode, frozen)]
pub struct PyCData {
    content: String,
}

fn cdata_initializer(content: String) -> PyClassInitializer<PyCData> {
    PyClassInitializer::from(PyNode).add_subclass(PyCData { content })
}

#[pymethods]
impl PyCData {
    #[new]
    fn new(content: String) -> PyClassInitializer<Self> {
        cdata_initializer(content)
    }

    /// The node kind: `"cdata"`.
    #[getter]
    fn kind(&self) -> &'static str {
        "cdata"
    }

    #[getter]
    fn content(&self) -> &str {
        &self.content
    }

    fn __repr__(&self) -> String {
        format!("CData({:?})", self.content)
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyCData>>()
            .is_ok_and(|other| self.content == other.content)
    }
}

/// A comment; `content` is the raw text between `<!--` and `-->`.
#[pyclass(name = "Comment", module = "eikogram_svg", extends = PyNode, frozen)]
pub struct PyComment {
    content: String,
}

fn comment_initializer(content: String) -> PyClassInitializer<PyComment> {
    PyClassInitializer::from(PyNode).add_subclass(PyComment { content })
}

#[pymethods]
impl PyComment {
    #[new]
    fn new(content: String) -> PyClassInitializer<Self> {
        comment_initializer(content)
    }

    /// The node kind: `"comment"`.
    #[getter]
    fn kind(&self) -> &'static str {
        "comment"
    }

    #[getter]
    fn content(&self) -> &str {
        &self.content
    }

    fn __repr__(&self) -> String {
        format!("Comment({:?})", self.content)
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyComment>>()
            .is_ok_and(|other| self.content == other.content)
    }
}

/// A processing instruction; `content` is everything between the target and
/// `?>` (including its leading space when present).
#[pyclass(name = "ProcessingInstruction", module = "eikogram_svg", extends = PyNode, frozen)]
pub struct PyProcessingInstruction {
    target: String,
    content: String,
}

fn processing_instruction_initializer(
    target: String,
    content: String,
) -> PyClassInitializer<PyProcessingInstruction> {
    PyClassInitializer::from(PyNode).add_subclass(PyProcessingInstruction { target, content })
}

#[pymethods]
impl PyProcessingInstruction {
    #[new]
    #[pyo3(signature = (target, content = String::new()))]
    fn new(target: String, content: String) -> PyClassInitializer<Self> {
        processing_instruction_initializer(target, content)
    }

    /// The node kind: `"processing_instruction"`.
    #[getter]
    fn kind(&self) -> &'static str {
        "processing_instruction"
    }

    #[getter]
    fn target(&self) -> &str {
        &self.target
    }

    #[getter]
    fn content(&self) -> &str {
        &self.content
    }

    fn __repr__(&self) -> String {
        format!(
            "ProcessingInstruction(target={:?}, content={:?})",
            self.target, self.content
        )
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyProcessingInstruction>>()
            .is_ok_and(|other| self.target == other.target && self.content == other.content)
    }
}

/// The XML declaration, preserved verbatim so serialization reproduces the
/// source bytes.
#[pyclass(name = "XmlDeclaration", module = "eikogram_svg", extends = PyNode, frozen)]
pub struct PyXmlDeclaration {
    raw: String,
}

fn xml_declaration_initializer(raw: String) -> PyClassInitializer<PyXmlDeclaration> {
    PyClassInitializer::from(PyNode).add_subclass(PyXmlDeclaration { raw })
}

#[pymethods]
impl PyXmlDeclaration {
    #[new]
    fn new(raw: String) -> PyClassInitializer<Self> {
        xml_declaration_initializer(raw)
    }

    /// The node kind: `"declaration"`.
    #[getter]
    fn kind(&self) -> &'static str {
        "declaration"
    }

    /// The verbatim declaration content (everything between `<?xml` and `?>`).
    #[getter]
    fn raw(&self) -> &str {
        &self.raw
    }

    /// The `version` attribute value, if present.
    #[getter]
    fn version(&self) -> Option<String> {
        let declaration = ek::XmlDeclaration {
            raw: self.raw.clone(),
        };
        declaration.version().map(str::to_string)
    }

    /// The `encoding` attribute value, if present.
    #[getter]
    fn encoding(&self) -> Option<String> {
        let declaration = ek::XmlDeclaration {
            raw: self.raw.clone(),
        };
        declaration.encoding().map(str::to_string)
    }

    /// The `standalone` attribute value, if present.
    #[getter]
    fn standalone(&self) -> Option<String> {
        let declaration = ek::XmlDeclaration {
            raw: self.raw.clone(),
        };
        declaration.standalone().map(str::to_string)
    }

    fn __repr__(&self) -> String {
        format!("XmlDeclaration({:?})", self.raw)
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyXmlDeclaration>>()
            .is_ok_and(|other| self.raw == other.raw)
    }
}

/// A DOCTYPE; `content` is the raw text between `<!DOCTYPE` and `>`.
#[pyclass(name = "DocType", module = "eikogram_svg", extends = PyNode, frozen)]
pub struct PyDocType {
    content: String,
}

fn doctype_initializer(content: String) -> PyClassInitializer<PyDocType> {
    PyClassInitializer::from(PyNode).add_subclass(PyDocType { content })
}

#[pymethods]
impl PyDocType {
    #[new]
    fn new(content: String) -> PyClassInitializer<Self> {
        doctype_initializer(content)
    }

    /// The node kind: `"doctype"`.
    #[getter]
    fn kind(&self) -> &'static str {
        "doctype"
    }

    #[getter]
    fn content(&self) -> &str {
        &self.content
    }

    fn __repr__(&self) -> String {
        format!("DocType({:?})", self.content)
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyDocType>>()
            .is_ok_and(|other| self.content == other.content)
    }
}

fn node_to_py(py: Python<'_>, node: &ek::Node) -> PyResult<Py<PyAny>> {
    match node {
        ek::Node::Element(element) => element_to_py(py, element),
        ek::Node::Text(text) => Ok(Py::new(py, text_initializer(text.0.clone()))?.into_any()),
        ek::Node::CData(content) => Ok(Py::new(py, cdata_initializer(content.clone()))?.into_any()),
        ek::Node::Comment(content) => {
            Ok(Py::new(py, comment_initializer(content.clone()))?.into_any())
        }
        ek::Node::ProcessingInstruction { target, content } => Ok(Py::new(
            py,
            processing_instruction_initializer(target.clone(), content.clone()),
        )?
        .into_any()),
        ek::Node::Declaration(declaration) => {
            Ok(Py::new(py, xml_declaration_initializer(declaration.raw.clone()))?.into_any())
        }
        ek::Node::DocType(content) => {
            Ok(Py::new(py, doctype_initializer(content.clone()))?.into_any())
        }
    }
}

fn node_from_py(value: &Bound<'_, PyAny>) -> PyResult<ek::Node> {
    if let Ok(element) = value.extract::<PyRef<'_, PyElement>>() {
        return Ok(ek::Node::Element(element.inner.clone()));
    }
    if let Ok(text) = value.extract::<PyRef<'_, PyText>>() {
        return Ok(ek::Node::Text(ek::Text(text.text.clone())));
    }
    if let Ok(cdata) = value.extract::<PyRef<'_, PyCData>>() {
        return Ok(ek::Node::CData(cdata.content.clone()));
    }
    if let Ok(comment) = value.extract::<PyRef<'_, PyComment>>() {
        return Ok(ek::Node::Comment(comment.content.clone()));
    }
    if let Ok(instruction) = value.extract::<PyRef<'_, PyProcessingInstruction>>() {
        return Ok(ek::Node::ProcessingInstruction {
            target: instruction.target.clone(),
            content: instruction.content.clone(),
        });
    }
    if let Ok(declaration) = value.extract::<PyRef<'_, PyXmlDeclaration>>() {
        return Ok(ek::Node::Declaration(ek::XmlDeclaration {
            raw: declaration.raw.clone(),
        }));
    }
    if let Ok(doctype) = value.extract::<PyRef<'_, PyDocType>>() {
        return Ok(ek::Node::DocType(doctype.content.clone()));
    }
    Err(PyTypeError::new_err(
        "expected a Node instance (Element, Text, CData, Comment, ProcessingInstruction, XmlDeclaration or DocType)",
    ))
}

fn children_from_py(value: Option<&Bound<'_, PyAny>>) -> PyResult<Vec<ek::Node>> {
    let Some(value) = value else {
        return Ok(Vec::new());
    };
    if value.is_none() {
        return Ok(Vec::new());
    }
    let bad = || PyTypeError::new_err("children must be a sequence of Node");
    let mut children = Vec::new();
    for item in value.try_iter().map_err(|_| bad())? {
        let item = item?;
        children.push(node_from_py(&item)?);
    }
    Ok(children)
}

// ---------------------------------------------------------------------------
// Document
// ---------------------------------------------------------------------------

/// A parsed SVG/XML document: prolog nodes, the root element, epilog nodes.
#[pyclass(name = "Document", module = "eikogram_svg", frozen)]
pub struct PyDocument {
    inner: ek::Document,
}

#[pymethods]
impl PyDocument {
    #[new]
    #[pyo3(signature = (prolog = None, root = None, epilog = None))]
    fn new(
        prolog: Option<&Bound<'_, PyAny>>,
        root: Option<&Bound<'_, PyAny>>,
        epilog: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Self> {
        let prolog = children_from_py(prolog)?;
        let root = match root {
            Some(value) if !value.is_none() => Some(element_from_py(value)?),
            _ => None,
        };
        let epilog = children_from_py(epilog)?;
        Ok(PyDocument {
            inner: ek::Document {
                prolog,
                root,
                epilog,
            },
        })
    }

    /// Decodes XML content into the SVG model.
    #[staticmethod]
    fn parse(content: &Bound<'_, PyAny>) -> PyResult<Self> {
        let content = text_arg(content, "content")?;
        ek::decode(&content)
            .map(|inner| PyDocument { inner })
            .map_err(error_to_py)
    }

    /// Nodes before the root element (declaration, DOCTYPE, comments, PIs,
    /// whitespace text).
    #[getter]
    fn prolog(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        self.inner
            .prolog
            .iter()
            .map(|node| node_to_py(py, node))
            .collect()
    }

    /// The root element (`svg` for SVG documents), if any.
    #[getter]
    fn root(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        match &self.inner.root {
            Some(root) => Ok(Some(element_to_py(py, root)?)),
            None => Ok(None),
        }
    }

    /// Nodes after the root element (comments, PIs, whitespace text).
    #[getter]
    fn epilog(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        self.inner
            .epilog
            .iter()
            .map(|node| node_to_py(py, node))
            .collect()
    }

    /// Serializes the document with the given profile: `"ruby_xml"` (default)
    /// or `"emfsvg_svg_builder"`.
    #[pyo3(signature = (profile = "ruby_xml"))]
    fn serialize(&self, profile: &str) -> PyResult<String> {
        let profile = parse_serialize_profile(profile)?;
        Ok(ek::serialize(&self.inner, profile))
    }

    /// Depth-first iteration over every element in the document.
    fn elements(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        self.inner
            .elements()
            .map(|element| element_to_py(py, element))
            .collect()
    }

    fn __repr__(&self) -> String {
        let root = match &self.inner.root {
            Some(root) => format!("{:?}", root.name),
            None => "None".to_string(),
        };
        format!(
            "Document(prolog={}, root={}, epilog={})",
            self.inner.prolog.len(),
            root,
            self.inner.epilog.len()
        )
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyDocument>>()
            .is_ok_and(|other| self.inner == other.inner)
    }
}

// ---------------------------------------------------------------------------
// Top-level functions
// ---------------------------------------------------------------------------

/// Decodes XML content (str or UTF-8 bytes) into the SVG model.
///
/// Raises `XmlError` on malformed XML and `NoRootError` when the content has
/// no root element. Both subclass `SvgError`, which subclasses `ValueError`.
#[pyfunction]
fn decode(content: &Bound<'_, PyAny>) -> PyResult<PyDocument> {
    let content = text_arg(content, "content")?;
    ek::decode(&content)
        .map(|inner| PyDocument { inner })
        .map_err(error_to_py)
}

/// Serializes the document with the given profile: `"ruby_xml"` (default) or
/// `"emfsvg_svg_builder"`.
#[pyfunction]
#[pyo3(signature = (document, profile = "ruby_xml"))]
fn serialize(document: PyRef<'_, PyDocument>, profile: &str) -> PyResult<String> {
    let profile = parse_serialize_profile(profile)?;
    Ok(ek::serialize(&document.inner, profile))
}

/// The Ruby `document.to_xml` surface: the recorded declaration (verbatim),
/// the prolog nodes, the root subtree and the epilog nodes.
#[pyfunction]
fn serialize_document(document: PyRef<'_, PyDocument>) -> String {
    ek::serialize_document(&document.inner)
}

/// Decode and serialize in one step: XML content -> model -> bytes.
#[pyfunction]
#[pyo3(signature = (content, profile = "ruby_xml"))]
fn roundtrip(content: &Bound<'_, PyAny>, profile: &str) -> PyResult<String> {
    let content = text_arg(content, "content")?;
    let profile = parse_serialize_profile(profile)?;
    ek::roundtrip(&content, profile).map_err(error_to_py)
}

// ---------------------------------------------------------------------------
// Transform pipeline: SvgTransform and SvgTransformPipeline
// ---------------------------------------------------------------------------

fn binding_request_from_args(
    bind: Option<&Bound<'_, PyAny>>,
    unbind: Option<&Bound<'_, PyAny>>,
    remap: Option<&Bound<'_, PyAny>>,
) -> PyResult<ek::namespace_binding::BindingRequest> {
    let bind = pairs_arg(bind, "bind")?;
    let unbind = string_list_arg(unbind, "unbind")?;
    let remap = pairs_arg(remap, "remap")?;
    let bind_refs: Vec<(&str, &str)> = bind
        .iter()
        .map(|(prefix, uri)| (prefix.as_str(), uri.as_str()))
        .collect();
    let unbind_refs: Vec<&str> = unbind.iter().map(String::as_str).collect();
    let remap_refs: Vec<(&str, &str)> = remap
        .iter()
        .map(|(uri, prefix)| (uri.as_str(), prefix.as_str()))
        .collect();
    ek::namespace_binding::BindingRequest::new(&bind_refs, &unbind_refs, &remap_refs)
        .map_err(error_to_py)
}

/// An immutable, named operation at a serialized XML boundary.
///
/// Build one with `SvgTransform.graft_into(host_content)`,
/// `SvgTransform.disambiguate(index, duplicate_ids)`,
/// `SvgTransform.suffix_classes(index)` or
/// `SvgTransform.bind_namespaces(bind, unbind, remap)`, then apply it with
/// `apply(content)` or compose it in a `SvgTransformPipeline`.
#[pyclass(name = "SvgTransform", module = "eikogram_svg", frozen)]
pub struct PySvgTransform {
    inner: ek::SvgTransform,
}

#[pymethods]
impl PySvgTransform {
    /// Captures a host document for the graft step, validating it up front.
    ///
    /// Raises `ParsingError` when the host XML is malformed or rootless.
    #[staticmethod]
    fn graft_into(host_content: &Bound<'_, PyAny>) -> PyResult<Self> {
        let host_content = text_arg(host_content, "host_content")?;
        ek::SvgTransform::graft_into(&host_content)
            .map(|inner| PySvgTransform { inner })
            .map_err(error_to_py)
    }

    /// Builds the disambiguation step: ids in `duplicate_ids` get the suffix
    /// `_inject_<index>`.
    #[staticmethod]
    #[pyo3(signature = (index, duplicate_ids = None))]
    fn disambiguate(index: usize, duplicate_ids: Option<&Bound<'_, PyAny>>) -> PyResult<Self> {
        let duplicate_ids = duplicate_ids_arg(duplicate_ids)?;
        Ok(PySvgTransform {
            inner: ek::SvgTransform::disambiguate(index, duplicate_ids),
        })
    }

    /// Builds the class-suffixing step: class lists and CSS class selectors
    /// get the suffix `_inject_<index>`.
    #[staticmethod]
    fn suffix_classes(index: usize) -> Self {
        PySvgTransform {
            inner: ek::SvgTransform::suffix_classes(index),
        }
    }

    /// Builds the namespace-binding step.
    ///
    /// `bind` maps prefix -> namespace URI; `unbind` lists prefixes to
    /// remove; `remap` maps namespace URI -> new prefix (an empty prefix is
    /// the default namespace).
    #[staticmethod]
    #[pyo3(signature = (bind = None, unbind = None, remap = None))]
    fn bind_namespaces(
        bind: Option<&Bound<'_, PyAny>>,
        unbind: Option<&Bound<'_, PyAny>>,
        remap: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Self> {
        let request = binding_request_from_args(bind, unbind, remap)?;
        Ok(PySvgTransform {
            inner: ek::SvgTransform::BindNamespaces { request },
        })
    }

    /// The step name: `"graft_into"`, `"disambiguate"`, `"suffix_classes"`
    /// or `"bind_namespaces"`.
    #[getter]
    fn name(&self) -> &'static str {
        let step = match &self.inner {
            ek::SvgTransform::GraftInto { .. } => ek::transform::StepName::GraftInto,
            ek::SvgTransform::Disambiguate { .. } => ek::transform::StepName::Disambiguate,
            ek::SvgTransform::SuffixClasses { .. } => ek::transform::StepName::SuffixClasses,
            ek::SvgTransform::BindNamespaces { .. } => ek::transform::StepName::BindNamespaces,
        };
        step.name()
    }

    /// Applies the step at the serialized boundary.
    fn apply(&self, content: &Bound<'_, PyAny>) -> PyResult<String> {
        let content = text_arg(content, "content")?;
        self.inner.apply(&content).map_err(error_to_py)
    }

    fn __repr__(&self) -> String {
        format!("SvgTransform(name='{}')", self.name())
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PySvgTransform>>()
            .is_ok_and(|other| self.inner == other.inner)
    }
}

/// The pipeline: only the whole-document `"graft"` and the selected-SVG
/// `"svg_cleanup"` / `"graft_then_svg_cleanup"` profiles are executable;
/// sequence validation happens on construction, scope validation before any
/// step runs.
#[pyclass(name = "SvgTransformPipeline", module = "eikogram_svg", frozen)]
pub struct PySvgTransformPipeline {
    inner: ek::SvgTransformPipeline,
}

fn transform_steps_from_py(steps: &[PyRef<'_, PySvgTransform>]) -> Vec<ek::SvgTransform> {
    steps.iter().map(|step| step.inner.clone()).collect()
}

#[pymethods]
impl PySvgTransformPipeline {
    #[new]
    fn new(steps: Vec<PyRef<'_, PySvgTransform>>) -> PyResult<Self> {
        let steps = transform_steps_from_py(&steps);
        ek::SvgTransformPipeline::new(steps)
            .map(|inner| PySvgTransformPipeline { inner })
            .map_err(error_to_py)
    }

    /// Returns a new pipeline extended with more steps, re-validating the
    /// combined sequence.
    fn then(&self, additions: Vec<PyRef<'_, PySvgTransform>>) -> PyResult<Self> {
        let additions = transform_steps_from_py(&additions);
        self.inner
            .clone()
            .then(additions)
            .map(|inner| PySvgTransformPipeline { inner })
            .map_err(error_to_py)
    }

    /// The executable profile when the sequence is complete: `"graft"`,
    /// `"svg_cleanup"` or `"graft_then_svg_cleanup"`; `None` for a prefix.
    #[getter]
    fn profile(&self) -> Option<String> {
        self.inner.profile().map(|profile| profile.to_string())
    }

    /// The captured steps.
    #[getter]
    fn steps(&self) -> Vec<PySvgTransform> {
        self.inner
            .steps()
            .iter()
            .map(|step| PySvgTransform {
                inner: step.clone(),
            })
            .collect()
    }

    /// Executes the pipeline on serialized content.
    ///
    /// Raises `TransformError` for an incomplete profile or a scope mismatch,
    /// and `ParsingError` for malformed input.
    fn call(&self, content: &Bound<'_, PyAny>) -> PyResult<String> {
        let content = text_arg(content, "content")?;
        self.inner.call(&content).map_err(error_to_py)
    }

    fn __repr__(&self) -> String {
        let profile = match self.profile() {
            Some(profile) => format!("'{profile}'"),
            None => "None".to_string(),
        };
        format!(
            "SvgTransformPipeline(steps={}, profile={profile})",
            self.inner.steps().len()
        )
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PySvgTransformPipeline>>()
            .is_ok_and(|other| self.inner == other.inner)
    }
}

// ---------------------------------------------------------------------------
// datauri
// ---------------------------------------------------------------------------

/// A parsed data URI (`data:<mimetype>[;charset=...];base64,<data>`).
#[pyclass(name = "Datauri", module = "eikogram_svg.datauri", frozen)]
pub struct PyDatauri {
    inner: ek::datauri::Datauri,
}

#[pymethods]
impl PyDatauri {
    /// Parses a data URI.
    ///
    /// Raises `ConversionError` when the string is not a base64 data URI.
    #[staticmethod]
    fn parse(uri: &str) -> PyResult<Self> {
        ek::datauri::Datauri::parse(uri)
            .map(|inner| PyDatauri { inner })
            .map_err(error_to_py)
    }

    /// The mimetype parameter.
    #[getter]
    fn mime(&self) -> &str {
        self.inner.mime()
    }

    /// True when the mimetype is `image/svg+xml`.
    #[getter]
    fn is_svg(&self) -> bool {
        self.inner.is_svg()
    }

    /// Decodes the base64 payload as UTF-8 text.
    ///
    /// Raises `ConversionError` on invalid base64 or non-UTF-8 payloads.
    fn content(&self) -> PyResult<String> {
        self.inner.content().map_err(error_to_py)
    }

    /// Decodes the payload as SVG content; non-SVG mime types are rejected.
    ///
    /// Raises `ConversionError` on non-SVG mime types and invalid payloads.
    fn svg_content(&self) -> PyResult<String> {
        self.inner.svg_content().map_err(error_to_py)
    }

    fn __repr__(&self) -> String {
        format!(
            "Datauri(mime={:?}, is_svg={})",
            self.inner.mime(),
            if self.inner.is_svg() { "True" } else { "False" }
        )
    }
}

#[pyfunction]
#[pyo3(name = "svg_content")]
fn datauri_svg_content(uri: &str) -> PyResult<String> {
    ek::datauri::svg_content(uri).map_err(error_to_py)
}

/// `Base64.strict_encode64`: standard alphabet, padded, no wrapping.
///
/// `data` is `bytes` (or `bytearray`) or a `str`, encoded as UTF-8.
#[pyfunction]
fn strict_encode64(data: &Bound<'_, PyAny>) -> PyResult<String> {
    let bytes = bytes_arg(data, "data")?;
    Ok(ek::datauri::strict_encode64(&bytes))
}

/// `Base64.strict_decode64`: standard alphabet, padding required, no
/// whitespace tolerated. Returns the decoded `bytes`, or `None` when the
/// input is not valid strict base64.
#[pyfunction]
fn strict_decode64(data: &str) -> Option<Vec<u8>> {
    ek::datauri::strict_decode64(data)
}

// ---------------------------------------------------------------------------
// input_policy
// ---------------------------------------------------------------------------

#[pyfunction]
#[pyo3(name = "validate")]
fn input_policy_validate(content: &Bound<'_, PyAny>) -> PyResult<()> {
    let content = text_arg(content, "content")?;
    ek::input_policy::validate(&content).map_err(error_to_py)
}

#[pyfunction]
#[pyo3(name = "ensure_allowed")]
fn input_policy_ensure_allowed(content: &Bound<'_, PyAny>) -> PyResult<()> {
    let content = text_arg(content, "content")?;
    ek::input_policy::ensure_allowed(&content).map_err(error_to_py)
}

#[pyfunction]
#[pyo3(name = "forbidden")]
fn input_policy_forbidden(data: &Bound<'_, PyAny>) -> PyResult<bool> {
    let bytes = bytes_arg(data, "data")?;
    Ok(ek::input_policy::forbidden(&bytes))
}

#[pyfunction]
#[pyo3(name = "sniff_svg")]
fn input_policy_sniff_svg(data: &Bound<'_, PyAny>) -> PyResult<bool> {
    let bytes = bytes_arg(data, "data")?;
    Ok(ek::input_policy::sniff_svg(&bytes).is_some())
}

// ---------------------------------------------------------------------------
// namespace
// ---------------------------------------------------------------------------

/// An in-scope namespace declaration set.
#[pyclass(name = "NamespaceScope", module = "eikogram_svg.namespace")]
pub struct PyNamespaceScope {
    inner: ek::namespace::NamespaceScope,
}

#[pymethods]
impl PyNamespaceScope {
    #[new]
    fn new() -> Self {
        PyNamespaceScope {
            inner: ek::namespace::NamespaceScope::default(),
        }
    }

    /// Declares `prefix` (empty string = default namespace) bound to `uri`.
    /// An empty `uri` undeclares the prefix.
    fn declare(&mut self, prefix: &str, uri: &str) {
        self.inner.declare(prefix, uri);
    }

    /// Resolves `prefix` in this scope; `None` when unbound or undeclared.
    fn resolve(&self, prefix: &str) -> Option<String> {
        self.inner.resolve(prefix).map(str::to_string)
    }

    /// True when this scope mentions the prefix (including an explicit
    /// `xmlns:p=""` undeclaration).
    fn mentions(&self, prefix: &str) -> bool {
        self.inner.mentions(prefix)
    }

    fn __repr__(&self) -> String {
        "NamespaceScope()".to_string()
    }
}

#[pyfunction]
fn split_qname(name: &str) -> (Option<String>, String) {
    let (prefix, local) = ek::namespace::split_qname(name);
    (prefix.map(str::to_string), local.to_string())
}

#[pyfunction]
fn namespace_declaration(name: &str, value: &str) -> Option<(String, String)> {
    ek::namespace::namespace_declaration(name, value)
}

#[pyfunction]
fn validate_prefixes(document: PyRef<'_, PyDocument>) -> PyResult<()> {
    ek::namespace::validate_prefixes(&document.inner).map_err(error_to_py)
}

#[pyfunction]
fn resolve_prefix(scopes: Vec<PyRef<'_, PyNamespaceScope>>, prefix: &str) -> Option<String> {
    let scopes: Vec<ek::namespace::NamespaceScope> =
        scopes.iter().map(|scope| scope.inner.clone()).collect();
    ek::namespace::resolve_prefix(&scopes, prefix).map(str::to_string)
}

// ---------------------------------------------------------------------------
// namespace_binding
// ---------------------------------------------------------------------------

/// A validated bind/unbind/remap request.
#[pyclass(
    name = "BindingRequest",
    module = "eikogram_svg.namespace_binding",
    frozen
)]
pub struct PyBindingRequest {
    inner: ek::namespace_binding::BindingRequest,
}

#[pymethods]
impl PyBindingRequest {
    #[new]
    #[pyo3(signature = (bind = None, unbind = None, remap = None))]
    fn new(
        bind: Option<&Bound<'_, PyAny>>,
        unbind: Option<&Bound<'_, PyAny>>,
        remap: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Self> {
        let inner = binding_request_from_args(bind, unbind, remap)?;
        Ok(PyBindingRequest { inner })
    }

    /// The requested bindings: prefix -> namespace URI.
    #[getter]
    fn bind<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        pairs_to_dict(py, &self.inner.bind)
    }

    /// The prefixes requested for unbinding.
    #[getter]
    fn unbind(&self) -> Vec<String> {
        self.inner.unbind.clone()
    }

    /// The requested remaps: namespace URI -> new prefix.
    #[getter]
    fn remap<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        pairs_to_dict(py, &self.inner.remap)
    }

    fn __repr__(&self) -> String {
        format!(
            "BindingRequest(bind={}, unbind={}, remap={})",
            self.inner.bind.len(),
            self.inner.unbind.len(),
            self.inner.remap.len()
        )
    }
}

#[pyfunction]
#[pyo3(name = "rewrite")]
#[pyo3(signature = (content, bind = None, unbind = None, remap = None))]
fn namespace_binding_rewrite(
    content: &Bound<'_, PyAny>,
    bind: Option<&Bound<'_, PyAny>>,
    unbind: Option<&Bound<'_, PyAny>>,
    remap: Option<&Bound<'_, PyAny>>,
) -> PyResult<String> {
    let content = text_arg(content, "content")?;
    let request = binding_request_from_args(bind, unbind, remap)?;
    ek::namespace_binding::rewrite(&content, &request).map_err(error_to_py)
}

// ---------------------------------------------------------------------------
// id_disambiguator
// ---------------------------------------------------------------------------

#[pyfunction]
fn duplicate_ids(contents: &Bound<'_, PyAny>) -> PyResult<HashMap<String, usize>> {
    let bad = || PyTypeError::new_err("contents must be a sequence of str or bytes");
    let mut texts = Vec::new();
    for item in contents.try_iter().map_err(|_| bad())? {
        let item = item?;
        texts.push(text_arg(&item, "content")?);
    }
    let references: Vec<&str> = texts.iter().map(String::as_str).collect();
    ek::id_disambiguator::duplicate_ids(&references).map_err(error_to_py)
}

#[pyfunction]
#[pyo3(name = "rewrite")]
fn id_disambiguator_rewrite(
    content: &Bound<'_, PyAny>,
    suffix: &str,
    duplicate_ids: Option<&Bound<'_, PyAny>>,
) -> PyResult<String> {
    let content = text_arg(content, "content")?;
    let duplicate_ids = duplicate_ids_arg(duplicate_ids)?;
    ek::id_disambiguator::rewrite(&content, suffix, &duplicate_ids).map_err(error_to_py)
}

// ---------------------------------------------------------------------------
// class_suffixer
// ---------------------------------------------------------------------------

#[pyfunction]
#[pyo3(name = "rewrite")]
fn class_suffixer_rewrite(content: &Bound<'_, PyAny>, suffix: &str) -> PyResult<String> {
    let content = text_arg(content, "content")?;
    ek::class_suffixer::rewrite(&content, suffix).map_err(error_to_py)
}

// ---------------------------------------------------------------------------
// graft
// ---------------------------------------------------------------------------

/// Replaces the host document's root content with the processed document's
/// root children and returns the recombined serialized document; the host
/// envelope is retained byte-for-byte.
#[pyfunction]
fn replace_root_content(
    host_content: &Bound<'_, PyAny>,
    processed_content: &Bound<'_, PyAny>,
) -> PyResult<String> {
    let host_content = text_arg(host_content, "host_content")?;
    let processed_content = text_arg(processed_content, "processed_content")?;
    ek::graft::replace_root_content(&host_content, &processed_content).map_err(error_to_py)
}

// ---------------------------------------------------------------------------
// scan
// ---------------------------------------------------------------------------

#[pyfunction]
fn root_offset(content: &Bound<'_, PyAny>) -> PyResult<Option<usize>> {
    let content = text_arg(content, "content")?;
    Ok(ek::scan::root_offset(&content))
}

#[pyfunction]
fn trailing_envelope(content: &Bound<'_, PyAny>) -> PyResult<String> {
    let content = text_arg(content, "content")?;
    Ok(ek::scan::trailing_envelope(&content).to_string())
}

// ---------------------------------------------------------------------------
// svg_document
// ---------------------------------------------------------------------------

/// A processed SVG document (within XML): two-stage ID suffixing, link
/// remapping and processing-instruction removal.
#[pyclass(name = "SvgDocument", module = "eikogram_svg.svg_document")]
pub struct PySvgDocument {
    inner: ek::svg_document::SvgDocument,
}

#[pymethods]
impl PySvgDocument {
    /// Decodes SVG content.
    #[new]
    fn new(content: &Bound<'_, PyAny>) -> PyResult<Self> {
        let content = text_arg(content, "content")?;
        ek::svg_document::SvgDocument::new(&content)
            .map(|inner| PySvgDocument { inner })
            .map_err(error_to_py)
    }

    /// The processed SVG content as XML (`root.to_xml`).
    #[getter]
    fn content(&self) -> String {
        self.inner.content()
    }

    /// The current document model.
    #[getter]
    fn document(&self) -> PyDocument {
        PyDocument {
            inner: self.inner.document().clone(),
        }
    }

    /// Applies the namespace processing: remap internal links to their
    /// targets, apply the optional id suffix (cross-document uniqueness),
    /// apply the index suffix (nine-digit zero-padded), and remove
    /// processing instructions.
    #[pyo3(signature = (index_suffix, links = None, base_dir = ".", id_suffix = None))]
    fn namespace(
        &mut self,
        index_suffix: usize,
        links: Option<&Bound<'_, PyAny>>,
        base_dir: &str,
        id_suffix: Option<&str>,
    ) -> PyResult<()> {
        let links = pairs_arg(links, "links")?;
        self.inner
            .namespace(index_suffix, &links, base_dir, id_suffix)
            .map_err(error_to_py)
    }

    /// Remaps internal SVG links (`<a>` in the SVG namespace) to their
    /// target definitions.
    #[pyo3(signature = (links, base_dir = "."))]
    fn remap_links(&mut self, links: Option<&Bound<'_, PyAny>>, base_dir: &str) -> PyResult<()> {
        let links = pairs_arg(links, "links")?;
        self.inner.remap_links(&links, base_dir);
        Ok(())
    }

    /// Applies the nine-digit zero-padded index suffix to all SVG IDs.
    fn apply_index_suffix(&mut self, index: usize) -> PyResult<()> {
        self.inner.apply_index_suffix(index).map_err(error_to_py)
    }

    /// Removes every processing-instruction node in the document.
    fn remove_processing_instructions(&mut self) {
        self.inner.remove_processing_instructions();
    }

    fn __repr__(&self) -> String {
        let root = match &self.inner.document().root {
            Some(root) => format!("{:?}", root.name),
            None => "None".to_string(),
        };
        format!("SvgDocument(root={root})")
    }
}

/// Updates ID references in a CSS style string: `#id` references and
/// `[id = 'id']` selector forms gain the underscore suffix.
#[pyfunction]
fn update_ids_css_string(style: &str, ids: Vec<String>, suffix: &str) -> String {
    ek::svg_document::update_ids_css_string(style, &ids, suffix)
}

// ---------------------------------------------------------------------------
// svg_mapping
// ---------------------------------------------------------------------------

/// Processes SVG mapping in XML documents: extracts SVG from image tags or
/// inline `<svg>` elements, processes `<target>` elements to build link
/// mappings, applies ID suffixes, simplifies svgmap structure, and writes
/// the result back into the caller's document when one was supplied.
#[pyclass(name = "SvgMapping", module = "eikogram_svg.svg_mapping")]
pub struct PySvgMapping {
    inner: ek::svg_mapping::SvgMapping,
}

#[pymethods]
impl PySvgMapping {
    /// Builds a mapping over an XML string.
    #[new]
    #[pyo3(signature = (xml, base_dir = ".", id_suffix = None))]
    fn new(xml: &Bound<'_, PyAny>, base_dir: &str, id_suffix: Option<&str>) -> PyResult<Self> {
        let xml = text_arg(xml, "xml")?;
        ek::svg_mapping::SvgMapping::from_xml(&xml, Path::new(base_dir), id_suffix)
            .map(|inner| PySvgMapping { inner })
            .map_err(error_to_py)
    }

    /// Builds a mapping over a caller-owned document: `call` writes the
    /// processed tree back into the caller document.
    #[staticmethod]
    #[pyo3(signature = (caller, base_dir = ".", id_suffix = None))]
    fn from_caller_document(
        caller: PyRef<'_, PyDocument>,
        base_dir: &str,
        id_suffix: Option<&str>,
    ) -> PyResult<Self> {
        ek::svg_mapping::SvgMapping::from_caller_document(
            caller.inner.clone(),
            Path::new(base_dir),
            id_suffix,
        )
        .map(|inner| PySvgMapping { inner })
        .map_err(error_to_py)
    }

    /// Processes all svgmap elements and writes back into the caller's
    /// document when one was supplied. Returns the processed document.
    fn call(&mut self) -> PyResult<PyDocument> {
        let document = self.inner.call().map_err(error_to_py)?;
        Ok(PyDocument {
            inner: document.clone(),
        })
    }

    /// Processes and returns the XML string (the Ruby `to_xml`).
    // Mirrors the core's mutating `SvgMapping::to_xml(&mut self)`.
    #[allow(clippy::wrong_self_convention)]
    fn to_xml(&mut self) -> PyResult<String> {
        self.inner.to_xml().map_err(error_to_py)
    }

    /// The caller document after `call` wrote the processed root children
    /// back into it, if a caller document was supplied.
    #[getter]
    fn caller_document(&self) -> Option<PyDocument> {
        self.inner.caller_document().map(|document| PyDocument {
            inner: document.clone(),
        })
    }

    /// Moves the processed document's root children under the caller
    /// document's root.
    fn write_back(&mut self) {
        self.inner.write_back();
    }

    fn __repr__(&self) -> String {
        "SvgMapping()".to_string()
    }
}

/// Expands a relative path against a base directory.
#[pyfunction]
fn expand_path(value: &str, base: &str) -> String {
    ek::svg_mapping::expand_path(value, base)
}

// ---------------------------------------------------------------------------
// css
// ---------------------------------------------------------------------------

fn token_kind_name(kind: ek::css::TokenKind) -> &'static str {
    match kind {
        ek::css::TokenKind::Ident => "ident",
        ek::css::TokenKind::Function => "function",
        ek::css::TokenKind::AtKeyword => "at_keyword",
        ek::css::TokenKind::Hash => "hash",
        ek::css::TokenKind::Delim => "delim",
        ek::css::TokenKind::Whitespace => "whitespace",
        ek::css::TokenKind::Comment => "comment",
        ek::css::TokenKind::Colon => "colon",
        ek::css::TokenKind::Semicolon => "semicolon",
        ek::css::TokenKind::Comma => "comma",
        ek::css::TokenKind::String => "string",
        ek::css::TokenKind::Number => "number",
        ek::css::TokenKind::Percentage => "percentage",
        ek::css::TokenKind::Dimension => "dimension",
        ek::css::TokenKind::SimpleBlock => "simple_block",
        ek::css::TokenKind::Other => "other",
    }
}

/// A crass-shaped CSS token.
#[pyclass(name = "Token", module = "eikogram_svg.css", frozen)]
pub struct PyToken {
    inner: ek::css::Token,
}

fn tokens_to_py(py: Python<'_>, tokens: &[ek::css::Token]) -> PyResult<Vec<Py<PyAny>>> {
    tokens
        .iter()
        .map(|token| {
            Ok(Py::new(
                py,
                PyToken {
                    inner: token.clone(),
                },
            )?
            .into_any())
        })
        .collect()
}

#[pymethods]
impl PyToken {
    /// The token kind (`"ident"`, `"function"`, `"at_keyword"`, ...).
    #[getter]
    fn kind(&self) -> &'static str {
        token_kind_name(self.inner.kind)
    }

    /// The position in the CSS-normalized stream.
    #[getter]
    fn pos(&self) -> usize {
        self.inner.pos
    }

    /// The exact normalized source slice.
    #[getter]
    fn raw(&self) -> &str {
        &self.inner.raw
    }

    /// The decoded value (CSS escapes resolved).
    #[getter]
    fn value(&self) -> &str {
        &self.inner.value
    }

    /// Function name (without `(`) or at-keyword name (without `@`).
    #[getter]
    fn name(&self) -> Option<&str> {
        self.inner.name.as_deref()
    }

    /// Inner tokens of a function or simple block.
    #[getter]
    fn tokens(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        tokens_to_py(py, &self.inner.tokens)
    }

    /// For simple blocks, the opening character.
    #[getter]
    fn start(&self) -> Option<String> {
        self.inner.start.map(|c| c.to_string())
    }

    /// True for whitespace and comment tokens.
    fn is_trivia(&self) -> bool {
        self.inner.is_trivia()
    }

    fn __repr__(&self) -> String {
        format!("Token(kind='{}', raw={:?})", self.kind(), self.inner.raw)
    }

    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other
            .extract::<PyRef<'_, PyToken>>()
            .is_ok_and(|other| self.inner == other.inner)
    }
}

/// A parsed CSS rule: a qualified rule or an at-rule.
#[pyclass(name = "Rule", module = "eikogram_svg.css", frozen)]
pub struct PyRule {
    inner: ek::css::Rule,
}

#[pymethods]
impl PyRule {
    /// The rule kind: `"qualified"` or `"at_rule"`.
    #[getter]
    fn kind(&self) -> &'static str {
        match &self.inner {
            ek::css::Rule::Qualified { .. } => "qualified",
            ek::css::Rule::AtRule { .. } => "at_rule",
        }
    }

    /// The at-rule name (without `@`); `None` for a qualified rule.
    #[getter]
    fn name(&self) -> Option<&str> {
        match &self.inner {
            ek::css::Rule::AtRule { name, .. } => Some(name),
            ek::css::Rule::Qualified { .. } => None,
        }
    }

    /// The rule prelude tokens.
    #[getter]
    fn prelude(&self, py: Python<'_>) -> PyResult<Vec<Py<PyAny>>> {
        match &self.inner {
            ek::css::Rule::Qualified { prelude, .. } | ek::css::Rule::AtRule { prelude, .. } => {
                tokens_to_py(py, prelude)
            }
        }
    }

    /// The rule block tokens, if any.
    #[getter]
    fn block(&self, py: Python<'_>) -> PyResult<Option<Vec<Py<PyAny>>>> {
        match &self.inner {
            ek::css::Rule::Qualified { block, .. } => Ok(Some(tokens_to_py(py, block)?)),
            ek::css::Rule::AtRule { block, .. } => block
                .as_ref()
                .map(|block| tokens_to_py(py, block))
                .transpose(),
        }
    }

    fn __repr__(&self) -> String {
        match &self.inner {
            ek::css::Rule::Qualified { .. } => "Rule(kind='qualified')".to_string(),
            ek::css::Rule::AtRule { name, .. } => format!("Rule(kind='at_rule', name={name:?})"),
        }
    }
}

/// Applies CSS syntax-level preprocessing: CRLF/CR/FF become LF.
#[pyfunction]
fn preprocess(css: &str) -> String {
    ek::css::preprocess(css)
}

/// Tokenizes a CSS stream (crass token model).
#[pyfunction]
fn tokenize(py: Python<'_>, css: &str) -> PyResult<Vec<Py<PyAny>>> {
    tokens_to_py(py, &ek::css::tokenize(css))
}

/// Parses top-level CSS rules (qualified rules and at-rules).
#[pyfunction]
fn parse_rules(py: Python<'_>, css: &str) -> PyResult<Vec<Py<PyAny>>> {
    ek::css::parse_rules(css)
        .iter()
        .map(|rule| {
            Ok(Py::new(
                py,
                PyRule {
                    inner: rule.clone(),
                },
            )?
            .into_any())
        })
        .collect()
}

// ---------------------------------------------------------------------------
// mutation
// ---------------------------------------------------------------------------

#[pyfunction]
#[pyo3(name = "elements")]
fn mutation_elements(py: Python<'_>, element: PyRef<'_, PyElement>) -> PyResult<Vec<Py<PyAny>>> {
    let mut collected = Vec::new();
    ek::mutation::elements(&element.inner, &mut collected);
    collected
        .iter()
        .map(|element| element_to_py(py, element))
        .collect()
}

#[pyfunction]
fn document_elements(py: Python<'_>, document: PyRef<'_, PyDocument>) -> PyResult<Vec<Py<PyAny>>> {
    ek::mutation::document_elements_ref(&document.inner)
        .iter()
        .map(|element| element_to_py(py, element))
        .collect()
}

#[pyfunction]
fn replace_root_children(
    document: PyRef<'_, PyDocument>,
    children: Option<&Bound<'_, PyAny>>,
) -> PyResult<PyDocument> {
    let mut document = document.inner.clone();
    let children = children_from_py(children)?;
    ek::mutation::replace_root_children(&mut document, children);
    Ok(PyDocument { inner: document })
}

#[pyfunction]
fn write_back(
    caller: PyRef<'_, PyDocument>,
    processed: PyRef<'_, PyDocument>,
) -> PyResult<PyDocument> {
    let mut document = caller.inner.clone();
    ek::mutation::write_back(&mut document, &processed.inner);
    Ok(PyDocument { inner: document })
}

#[pyfunction]
#[pyo3(signature = (element, local_name, namespace_uri = None))]
fn is_named(element: PyRef<'_, PyElement>, local_name: &str, namespace_uri: Option<&str>) -> bool {
    ek::mutation::is_named(&element.inner, namespace_uri, local_name)
}

// ---------------------------------------------------------------------------
// Module assembly
// ---------------------------------------------------------------------------

fn add_submodule<'py>(parent: &Bound<'py, PyModule>, name: &str) -> PyResult<Bound<'py, PyModule>> {
    let py = parent.py();
    let full_name = format!("eikogram_svg.{name}");
    let submodule = PyModule::new(py, &full_name)?;
    parent.add_submodule(&submodule)?;
    // Register the module under the package path so
    // `import eikogram_svg.<name>` resolves to the same object.
    py.import("sys")?
        .getattr("modules")?
        .set_item(&full_name, &submodule)?;
    Ok(submodule)
}

fn add_datauri(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_class::<PyDatauri>()?;
    submodule.add_function(wrap_pyfunction!(datauri_svg_content, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(strict_encode64, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(strict_decode64, submodule)?)?;
    submodule.add(
        "__all__",
        vec![
            "Datauri",
            "strict_decode64",
            "strict_encode64",
            "svg_content",
        ],
    )?;
    Ok(())
}

fn add_input_policy(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_function(wrap_pyfunction!(input_policy_validate, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(input_policy_ensure_allowed, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(input_policy_forbidden, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(input_policy_sniff_svg, submodule)?)?;
    submodule.add(
        "__all__",
        vec!["ensure_allowed", "forbidden", "sniff_svg", "validate"],
    )?;
    Ok(())
}

fn add_namespace(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add("SVG_NAMESPACE_URI", ek::namespace::SVG_NAMESPACE_URI)?;
    submodule.add("XML_NAMESPACE_URI", ek::namespace::XML_NAMESPACE_URI)?;
    submodule.add("XMLNS_NAMESPACE_URI", ek::namespace::XMLNS_NAMESPACE_URI)?;
    submodule.add_class::<PyNamespaceScope>()?;
    submodule.add_function(wrap_pyfunction!(split_qname, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(namespace_declaration, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(validate_prefixes, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(resolve_prefix, submodule)?)?;
    submodule.add(
        "__all__",
        vec![
            "NamespaceScope",
            "SVG_NAMESPACE_URI",
            "XMLNS_NAMESPACE_URI",
            "XML_NAMESPACE_URI",
            "namespace_declaration",
            "resolve_prefix",
            "split_qname",
            "validate_prefixes",
        ],
    )?;
    Ok(())
}

fn add_namespace_binding(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_class::<PyBindingRequest>()?;
    submodule.add_function(wrap_pyfunction!(namespace_binding_rewrite, submodule)?)?;
    submodule.add("__all__", vec!["BindingRequest", "rewrite"])?;
    Ok(())
}

fn add_id_disambiguator(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_function(wrap_pyfunction!(duplicate_ids, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(id_disambiguator_rewrite, submodule)?)?;
    submodule.add("__all__", vec!["duplicate_ids", "rewrite"])?;
    Ok(())
}

fn add_class_suffixer(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_function(wrap_pyfunction!(class_suffixer_rewrite, submodule)?)?;
    submodule.add("__all__", vec!["rewrite"])?;
    Ok(())
}

fn add_graft(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_function(wrap_pyfunction!(replace_root_content, submodule)?)?;
    submodule.add("__all__", vec!["replace_root_content"])?;
    Ok(())
}

fn add_scan(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_function(wrap_pyfunction!(root_offset, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(trailing_envelope, submodule)?)?;
    submodule.add("__all__", vec!["root_offset", "trailing_envelope"])?;
    Ok(())
}

fn add_svg_document(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_class::<PySvgDocument>()?;
    submodule.add_function(wrap_pyfunction!(update_ids_css_string, submodule)?)?;
    submodule.add("__all__", vec!["SvgDocument", "update_ids_css_string"])?;
    Ok(())
}

fn add_svg_mapping(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_class::<PySvgMapping>()?;
    submodule.add_function(wrap_pyfunction!(expand_path, submodule)?)?;
    submodule.add("__all__", vec!["SvgMapping", "expand_path"])?;
    Ok(())
}

fn add_transform(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_class::<PySvgTransform>()?;
    submodule.add_class::<PySvgTransformPipeline>()?;
    submodule.add("__all__", vec!["SvgTransform", "SvgTransformPipeline"])?;
    Ok(())
}

fn add_css(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_class::<PyToken>()?;
    submodule.add_class::<PyRule>()?;
    submodule.add_function(wrap_pyfunction!(preprocess, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(tokenize, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(parse_rules, submodule)?)?;
    submodule.add(
        "__all__",
        vec!["Rule", "Token", "parse_rules", "preprocess", "tokenize"],
    )?;
    Ok(())
}

fn add_mutation(submodule: &Bound<'_, PyModule>) -> PyResult<()> {
    submodule.add_function(wrap_pyfunction!(mutation_elements, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(document_elements, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(replace_root_children, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(write_back, submodule)?)?;
    submodule.add_function(wrap_pyfunction!(is_named, submodule)?)?;
    submodule.add(
        "__all__",
        vec![
            "document_elements",
            "elements",
            "is_named",
            "replace_root_children",
            "write_back",
        ],
    )?;
    Ok(())
}

/// Python bindings for the eikogram-svg SVG model.
#[pymodule]
fn eikogram_svg(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let py = module.py();

    module.add("__version__", env!("CARGO_PKG_VERSION"))?;

    // Exceptions
    module.add("SvgError", py.get_type::<SvgError>())?;
    module.add("XmlError", py.get_type::<XmlError>())?;
    module.add("NoRootError", py.get_type::<NoRootError>())?;
    module.add("ParsingError", py.get_type::<ParsingError>())?;
    module.add("TransformError", py.get_type::<TransformError>())?;
    module.add("ConversionError", py.get_type::<ConversionError>())?;
    module.add(
        "ForbiddenExternalReferenceError",
        py.get_type::<ForbiddenExternalReferenceError>(),
    )?;

    // DOM model
    module.add_class::<PyNode>()?;
    module.add_class::<PyAttribute>()?;
    module.add_class::<PyElement>()?;
    module.add_class::<PyText>()?;
    module.add_class::<PyCData>()?;
    module.add_class::<PyComment>()?;
    module.add_class::<PyProcessingInstruction>()?;
    module.add_class::<PyXmlDeclaration>()?;
    module.add_class::<PyDocType>()?;
    module.add_class::<PyDocument>()?;

    // Transform pipeline (also re-exported at the package root)
    module.add_class::<PySvgTransform>()?;
    module.add_class::<PySvgTransformPipeline>()?;

    // Top-level functions
    module.add_function(wrap_pyfunction!(decode, module)?)?;
    module.add_function(wrap_pyfunction!(serialize, module)?)?;
    module.add_function(wrap_pyfunction!(serialize_document, module)?)?;
    module.add_function(wrap_pyfunction!(roundtrip, module)?)?;

    // Submodules mirroring the core crate's modules
    let datauri = add_submodule(module, "datauri")?;
    add_datauri(&datauri)?;
    let input_policy = add_submodule(module, "input_policy")?;
    add_input_policy(&input_policy)?;
    let namespace = add_submodule(module, "namespace")?;
    add_namespace(&namespace)?;
    let namespace_binding = add_submodule(module, "namespace_binding")?;
    add_namespace_binding(&namespace_binding)?;
    let id_disambiguator = add_submodule(module, "id_disambiguator")?;
    add_id_disambiguator(&id_disambiguator)?;
    let class_suffixer = add_submodule(module, "class_suffixer")?;
    add_class_suffixer(&class_suffixer)?;
    let graft = add_submodule(module, "graft")?;
    add_graft(&graft)?;
    let scan = add_submodule(module, "scan")?;
    add_scan(&scan)?;
    let svg_document = add_submodule(module, "svg_document")?;
    add_svg_document(&svg_document)?;
    let svg_mapping = add_submodule(module, "svg_mapping")?;
    add_svg_mapping(&svg_mapping)?;
    let transform = add_submodule(module, "transform")?;
    add_transform(&transform)?;
    let css = add_submodule(module, "css")?;
    add_css(&css)?;
    let mutation = add_submodule(module, "mutation")?;
    add_mutation(&mutation)?;

    // maturin's generated package wrapper re-exports through `import *`,
    // which follows `__all__` — keep `__version__` in it so
    // `eikogram_svg.__version__` is visible. Set it last: PyO3 appends every
    // name added through `PyModule::add` to an existing list-valued `__all__`.
    module.add(
        "__all__",
        vec![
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
        ],
    )?;
    Ok(())
}
