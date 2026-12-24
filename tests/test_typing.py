"""PEP 561 type information: the stubs and py.typed marker ship with the package."""

from __future__ import annotations

import importlib.resources
import re
import types

import eikogram_svg


def test_package_ships_pep561_type_information():
    package = importlib.resources.files("eikogram_svg")
    assert (package / "py.typed").is_file()
    stub = (package / "__init__.pyi").read_text(encoding="utf-8")
    assert "__version__: str" in stub
    for name in eikogram_svg.__all__:
        if name == "__version__":
            continue
        exported = getattr(eikogram_svg, name)
        if isinstance(exported, types.ModuleType):
            assert re.search(
                rf"^from \. import {name} as {name}\b", stub, re.M
            ), f"submodule {name} missing from the stub"
            assert (package / f"{name}.pyi").is_file(), f"{name}.pyi missing"
        elif name[0].isupper():
            defined = re.search(rf"^class {name}\b", stub, re.M)
            reexported = re.search(
                rf"^from \.transform import {name} as {name}\b", stub, re.M
            )
            assert defined or reexported, f"{name} missing from the stub"
        else:
            assert re.search(rf"^def {name}\b", stub, re.M), (
                f"{name} missing from the stub"
            )


def test_submodule_stubs_declare_their_members():
    package = importlib.resources.files("eikogram_svg")
    for name in eikogram_svg.__all__:
        exported = getattr(eikogram_svg, name)
        if not isinstance(exported, types.ModuleType):
            continue
        stub = (package / f"{name}.pyi").read_text(encoding="utf-8")
        for member in exported.__all__:
            value = getattr(exported, member)
            if isinstance(value, type):
                assert re.search(rf"^class {member}\b", stub, re.M), (
                    f"{name}.{member} missing from {name}.pyi"
                )
            elif callable(value):
                assert re.search(rf"^def {member}\b", stub, re.M), (
                    f"{name}.{member} missing from {name}.pyi"
                )
            else:
                assert re.search(rf"^{member}\b", stub, re.M), (
                    f"{name}.{member} missing from {name}.pyi"
                )
