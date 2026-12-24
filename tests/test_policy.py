"""The input policy and the SVG-subset data URI handling."""

from __future__ import annotations

import pytest

import eikogram_svg
from eikogram_svg import datauri, input_policy

DECLARATION = '<!DOCTYPE svg [<!ENTITY secret SYSTEM "file:///secondary-secret">]>'


def test_validate_accepts_subsetless_doctypes():
    for source in (
        "<!DOCTYPE svg><svg/>",
        "<!DOCTYPE svg SYSTEM 'a[b]>c'><svg/>",
        (
            '<?xml version="1.0"?>'
            '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
            '"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'
            '<svg xmlns="http://www.w3.org/2000/svg" width="3" height="2"/>'
        ),
    ):
        assert input_policy.validate(source) is None
        assert input_policy.ensure_allowed(source) is None


def test_validate_rejects_internal_dtd_subsets():
    for dtd in (
        '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "x.dtd" [<!ENTITY a "b">]>',
        "<!DOCTYPE svg[]>",
        "<!DOCTYPE svg [",
        '<!DOCTYPE svg SYSTEM "a>b" [<!ENTITY a "b">]>',
    ):
        with pytest.raises(
            eikogram_svg.ForbiddenExternalReferenceError,
            match="XML DOCTYPE internal subsets are forbidden",
        ) as excinfo:
            input_policy.validate(f"{dtd}<svg/>")
        assert isinstance(excinfo.value, eikogram_svg.SvgError)
        assert isinstance(excinfo.value, ValueError)
    with pytest.raises(eikogram_svg.ForbiddenExternalReferenceError):
        input_policy.ensure_allowed(f"{DECLARATION}<svg/>")


def test_forbidden_scans_nul_stripped_bytes():
    assert input_policy.forbidden(f"{DECLARATION}<svg/>".encode("utf-8")) is True
    assert input_policy.forbidden(b"<!DOCTYPE svg><svg/>") is False
    assert input_policy.forbidden("<!DOCTYPE svg><svg/>") is False
    # literal declaration text inside comments, CDATA and PIs is not markup
    safe = (
        f"<!-- {DECLARATION} --><?note {DECLARATION}?>"
        f"<svg><![CDATA[{DECLARATION}]]></svg>"
    )
    assert input_policy.forbidden(safe) is False
    # NUL-padded UTF-16-style declarations are seen after NUL stripping
    padded = b"".join(
        bytes([byte, 0]) for byte in f"{DECLARATION}<svg/>".encode("utf-8")
    )
    assert input_policy.forbidden(padded) is True


def test_sniff_svg():
    assert input_policy.sniff_svg(b'<svg xmlns="x"/>') is True
    assert input_policy.sniff_svg('<svg xmlns="x"/>') is True
    assert input_policy.sniff_svg(b"") is False
    assert input_policy.sniff_svg(b"not svg at all") is False


def test_datauri_parse_and_decode():
    parsed = datauri.Datauri.parse(
        "data:image/svg+xml;charset=utf-8;base64,PHN2Zy8+"
    )
    assert parsed.mime == "image/svg+xml"
    assert parsed.is_svg is True
    assert parsed.content() == "<svg/>"
    assert parsed.svg_content() == "<svg/>"
    assert repr(parsed) == 'Datauri(mime="image/svg+xml", is_svg=True)'
    assert datauri.svg_content("data:image/svg+xml;base64,PHN2Zy8+") == "<svg/>"


def test_datauri_errors():
    with pytest.raises(eikogram_svg.ConversionError, match="Could not parse datauri"):
        datauri.Datauri.parse("123abc")
    with pytest.raises(eikogram_svg.ConversionError, match="Could not parse datauri"):
        datauri.Datauri.parse("data:image/svg+xml,no-semicolon")
    with pytest.raises(eikogram_svg.ConversionError, match="invalid base64"):
        datauri.Datauri.parse("data:image/svg+xml;base64,!!!").content()

    png = datauri.Datauri.parse("data:image/png;base64,AAAA")
    assert png.mime == "image/png"
    assert png.is_svg is False
    assert repr(png) == 'Datauri(mime="image/png", is_svg=False)'
    assert png.content() == "\x00\x00\x00"
    with pytest.raises(
        eikogram_svg.ConversionError, match="Could not detect image type 'image/png'"
    ):
        png.svg_content()
    with pytest.raises(eikogram_svg.ConversionError):
        datauri.svg_content("data:image/png;base64,AAAA")


def test_strict_base64_round_trip():
    encoded = datauri.strict_encode64(b"hello world")
    assert encoded == "aGVsbG8gd29ybGQ="
    assert datauri.strict_decode64(encoded) == b"hello world"
    # str is accepted and encoded as UTF-8
    assert datauri.strict_encode64("hello world") == encoded
    assert datauri.strict_decode64(datauri.strict_encode64("héllo")) == "héllo".encode()


def test_strict_decode64_rejects_bad_input():
    assert datauri.strict_decode64("not base64!") is None
    assert datauri.strict_decode64("aGVsbG8") is None  # missing padding
    assert datauri.strict_decode64("aGVs bG8=") is None  # whitespace rejected
    assert datauri.strict_decode64("") == b""
