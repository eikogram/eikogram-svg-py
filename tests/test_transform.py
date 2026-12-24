"""The transform pipeline: SvgTransform, SvgTransformPipeline and the profiles."""

from __future__ import annotations

import pytest

import eikogram_svg
from eikogram_svg import SvgTransform, SvgTransformPipeline

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" id="shape">'
    "<style>.label { fill: red }</style>"
    '<g class="label"/></svg>'
)


def cleanup(index: int = 1, ids: dict[str, int] | None = None) -> SvgTransformPipeline:
    return SvgTransformPipeline(
        [
            SvgTransform.disambiguate(index, ids if ids is not None else {"shape": 2}),
            SvgTransform.suffix_classes(index),
            SvgTransform.bind_namespaces(
                bind={"link": "http://www.w3.org/1999/xlink"},
                unbind=["xlink", "unused"],
                remap={"http://www.w3.org/1999/xlink": "link"},
            ),
        ]
    )


def test_transform_step_names_and_repr():
    graft = SvgTransform.graft_into("<svg/>")
    disambiguate = SvgTransform.disambiguate(1, {"shape": 2})
    suffix = SvgTransform.suffix_classes(1)
    namespaces = SvgTransform.bind_namespaces(bind={"link": "http://www.w3.org/1999/xlink"})
    assert graft.name == "graft_into"
    assert disambiguate.name == "disambiguate"
    assert suffix.name == "suffix_classes"
    assert namespaces.name == "bind_namespaces"
    assert repr(suffix) == "SvgTransform(name='suffix_classes')"
    assert disambiguate == SvgTransform.disambiguate(1, {"shape": 2})
    assert suffix != SvgTransform.suffix_classes(2)


def test_disambiguate_defaults_to_no_duplicates():
    step = SvgTransform.disambiguate(3)
    result = step.apply(SVG)
    assert 'id="shape"' in result
    assert 'class="label"' in result


def test_exposes_only_the_three_executable_profiles():
    assert cleanup().profile == "svg_cleanup"
    assert len(cleanup().steps) == 3
    assert SvgTransformPipeline([SvgTransform.graft_into("<svg/>")]).profile == "graft"
    pipeline = SvgTransformPipeline(
        [
            SvgTransform.graft_into("<svg/>"),
            SvgTransform.disambiguate(1, {}),
            SvgTransform.suffix_classes(1),
            SvgTransform.bind_namespaces(),
        ]
    )
    assert pipeline.profile == "graft_then_svg_cleanup"
    assert repr(cleanup()) == (
        "SvgTransformPipeline(steps=3, profile='svg_cleanup')"
    )
    assert repr(SvgTransformPipeline([SvgTransform.disambiguate(1)])) == (
        "SvgTransformPipeline(steps=1, profile=None)"
    )


def test_builds_new_values_without_extending_the_original_prefix():
    prefix = SvgTransformPipeline(
        [
            SvgTransform.disambiguate(1, {"shape": 2}),
            SvgTransform.suffix_classes(1),
        ]
    )
    pipeline = prefix.then(
        [SvgTransform.bind_namespaces(bind={"xlink": "http://www.w3.org/1999/xlink"})]
    )
    assert len(prefix.steps) == 2
    assert len(pipeline.steps) == 3
    assert prefix.profile is None
    assert pipeline.profile == "svg_cleanup"


def test_steps_getter_returns_fresh_copies():
    pipeline = cleanup()
    steps = pipeline.steps
    steps.clear()
    assert len(pipeline.steps) == 3


def test_rejects_invalid_sequences():
    disambiguate = SvgTransform.disambiguate(1, {"shape": 2})
    suffix = SvgTransform.suffix_classes(1)
    namespaces = SvgTransform.bind_namespaces()
    # empty
    with pytest.raises(eikogram_svg.TransformError, match="invalid step sequence"):
        SvgTransformPipeline([])
    # skipped
    with pytest.raises(eikogram_svg.TransformError, match="invalid step sequence"):
        SvgTransformPipeline([disambiguate, namespaces])
    # duplicate
    with pytest.raises(eikogram_svg.TransformError):
        SvgTransformPipeline([disambiguate, disambiguate])
    # reversed
    with pytest.raises(eikogram_svg.TransformError):
        SvgTransformPipeline([suffix, disambiguate])
    # non-leading graft
    with pytest.raises(eikogram_svg.TransformError):
        cleanup().then([SvgTransform.graft_into("<svg/>")])


def test_rejects_incomplete_prefixes_before_parsing_input():
    one_step = SvgTransformPipeline([SvgTransform.disambiguate(1, {"shape": 2})])
    with pytest.raises(eikogram_svg.TransformError, match="incomplete profile"):
        one_step.call("broken XML")
    two_steps = SvgTransformPipeline(
        [SvgTransform.disambiguate(1, {"shape": 2}), SvgTransform.suffix_classes(1)]
    )
    with pytest.raises(eikogram_svg.TransformError, match="incomplete profile"):
        two_steps.call("broken XML")


def test_cleanup_uses_the_same_positional_suffix():
    result = cleanup().call(SVG)
    document = eikogram_svg.decode(result)
    root = document.root
    assert root.attribute("id") == "shape_inject_1"
    g = [element for element in document.elements() if element.name == "g"][0]
    assert g.attribute("class") == "label_inject_1"
    style = [element for element in document.elements() if element.name == "style"][0]
    assert ".label_inject_1" in style.children[0].text


def test_rejects_complete_host_input_for_a_per_svg_cleanup():
    with pytest.raises(eikogram_svg.TransformError, match="execution-scope mismatch"):
        cleanup().call("<host><svg/><svg/></host>")


def test_rejects_all_step_execution_with_a_non_svg_host_capture():
    graft = SvgTransform.graft_into("<host><svg/></host>")
    pipeline = SvgTransformPipeline([graft]).then(
        [
            SvgTransform.disambiguate(1, {"shape": 2}),
            SvgTransform.suffix_classes(1),
            SvgTransform.bind_namespaces(),
        ]
    )
    with pytest.raises(eikogram_svg.TransformError, match="requires an SVG host root"):
        pipeline.call(SVG)


def test_captures_host_text_independently_and_preserves_host_metadata():
    host = '<svg xmlns="http://www.w3.org/2000/svg" data-host="retained"><old/></svg>'
    pipeline = SvgTransformPipeline(
        [
            SvgTransform.graft_into(host),
            SvgTransform.disambiguate(1, {"shape": 2}),
            SvgTransform.suffix_classes(1),
            SvgTransform.bind_namespaces(
                bind={"xlink": "http://www.w3.org/1999/xlink"}
            ),
        ]
    )
    assert pipeline.profile == "graft_then_svg_cleanup"
    result = pipeline.call(SVG)
    document = eikogram_svg.decode(result)
    root = document.root
    assert root.attribute("data-host") == "retained"
    names = [element.name for element in document.elements()]
    assert "old" not in names
    g = [element for element in document.elements() if element.name == "g"][0]
    assert g.attribute("class") == "label_inject_1"
    assert 'xmlns:xlink="http://www.w3.org/1999/xlink"' in result


def test_whole_document_graft_profile():
    host = '<host retained="yes"><old/></host>'
    pipeline = SvgTransformPipeline([SvgTransform.graft_into(host)])
    result = pipeline.call("<mapped><svg/><svg/></mapped>")
    document = eikogram_svg.decode(result)
    assert document.root.name == "host"
    assert document.root.attribute("retained") == "yes"
    assert [element.name for element in document.elements()].count("svg") == 2


def test_graft_into_rejects_malformed_hosts():
    with pytest.raises(eikogram_svg.ParsingError, match="invalid host_content XML"):
        SvgTransform.graft_into("<svg>")
    with pytest.raises(eikogram_svg.ParsingError, match="invalid host_content XML"):
        SvgTransform.graft_into("<!--only-->")


def test_call_propagates_malformed_input_as_parsing_error():
    with pytest.raises(eikogram_svg.ParsingError, match="invalid content XML"):
        cleanup().call("<svg>")


def test_apply_works_on_bytes_and_str():
    step = SvgTransform.suffix_classes(0)
    assert step.apply(SVG.encode("utf-8")) == step.apply(SVG)


def test_namespace_request_validation():
    with pytest.raises(eikogram_svg.TransformError, match="invalid or reserved prefix"):
        SvgTransform.bind_namespaces(bind={"xml": "http://x"})
    with pytest.raises(eikogram_svg.TransformError, match="incompatible requested bindings"):
        SvgTransform.bind_namespaces(bind=[("a", "urn:a"), ("a", "urn:b")])
    # remap validates like bind
    with pytest.raises(eikogram_svg.TransformError, match="expected nonempty namespace URI"):
        SvgTransform.bind_namespaces(remap={"": "a"})


def test_namespace_binding_step_accepts_pairs():
    step = SvgTransform.bind_namespaces(
        bind=[("link", "http://www.w3.org/1999/xlink")],
        unbind=["xlink"],
        remap=[("http://www.w3.org/1999/xlink", "link")],
    )
    source = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink">'
        '<a xlink:href="#x"/></svg>'
    )
    result = step.apply(source)
    assert "xmlns:link=" in result
    assert "link:href=" in result
