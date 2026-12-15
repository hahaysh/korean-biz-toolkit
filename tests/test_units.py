"""Unit conversion."""

from __future__ import annotations

import pytest

from korean_biz_toolkit.units import UnitError, convert_unit, list_units


def test_square_meters_to_pyeong() -> None:
    out = convert_unit(84, "m2", "pyeong")
    assert out["output"]["value"] == pytest.approx(25.41, abs=1e-2)
    assert out["kind"] == "area"


def test_pyeong_to_square_meters() -> None:
    out = convert_unit(1, "pyeong", "m2")
    assert out["output"]["value"] == pytest.approx(3.305785, abs=1e-6)


def test_area_exact_fraction() -> None:
    # 400/121 m² per pyeong: 121 pyeong = 400 m²
    assert convert_unit(121, "pyeong", "m2")["output"]["value"] == pytest.approx(400)


def test_korean_aliases() -> None:
    assert convert_unit(25.4, "평", "㎡")["output"]["value"] == pytest.approx(83.96, abs=1e-2)
    assert convert_unit(1, "근", "g")["output"]["value"] == pytest.approx(600)
    assert convert_unit(1, "말", "L")["output"]["value"] == pytest.approx(18)
    assert convert_unit(1, "자", "cm")["output"]["value"] == pytest.approx(30.303, abs=1e-3)


def test_all_units_of_a_kind_when_to_is_omitted() -> None:
    out = convert_unit(100, "kg")
    units = {row["unit"] for row in out["outputs"]}
    assert {"g", "kg", "geun", "gwan", "don", "nyang"} <= units
    geun = next(row for row in out["outputs"] if row["unit"] == "geun")
    assert geun["value"] == pytest.approx(166.6666667, abs=1e-6)


def test_errors() -> None:
    with pytest.raises(UnitError):
        convert_unit(1, "kg", "L")
    with pytest.raises(UnitError):
        convert_unit(1, "평", "평양")
    with pytest.raises(UnitError):
        convert_unit("1", "kg")  # type: ignore[arg-type]


def test_catalog() -> None:
    catalog = list_units()
    assert len(catalog["units"]) >= 20
    area = list_units("area")
    assert {row["symbol"] for row in area["units"]} == {"m2", "pyeong", "jeongbo", "danbo"}
    assert all(row["note"] for row in area["units"] if row["symbol"] == "pyeong")
