"""Adapted from XC-star3/FormFusion e74b4f0."""

import math

import pytest

from formweave.engineering.catalog import writes
from formweave.engineering.mechanics import evaluate
from formweave.engineering.workflows import compile_batch


def metrics(kind, **values):
    request = {"items": [dict(id="part", kind=kind, **values)]}
    return evaluate(request)["items"]["part"]["metrics"]


def test_pitch_geometry():
    teeth = dict(driver_teeth=12, driven_teeth=36)
    chain = metrics("chain", pitch_mm=6.35, **teeth)
    assert chain["speed_ratio_in_over_out_abs"] == 3
    assert chain["driver_pitch_diameter_mm"] * math.sin(math.pi / 12) == pytest.approx(
        6.35
    )
    spur = metrics("spur_pair", module_mm=1.5, driver_teeth=20, driven_teeth=40)
    assert spur == {
        "speed_ratio_in_over_out_abs": 2,
        "driver_pitch_diameter_mm": 30,
        "driven_pitch_diameter_mm": 60,
        "standard_center_mm": 45,
    }


def test_belt_uses_two_tangents_and_arcs():
    # Pitch radii 5 and 25 mm at 40 mm center distance give a 30° tangent.
    def belt(driver, driven):
        return metrics(
            "timing_belt",
            pitch_mm=math.pi,
            center_mm=40,
            driver_teeth=driver,
            driven_teeth=driven,
        )

    first, reverse = belt(10, 50), belt(50, 10)
    for row in (first, reverse):
        assert row["small_wrap_deg"] == pytest.approx(120)
        assert row["pitch_length_mm"] == pytest.approx(
            2 * math.sqrt(40**2 - 20**2) + math.pi * (5 * 2 + 25 * 4) / 3
        )
    assert first["speed_ratio_in_over_out_abs"] == 5
    assert reverse["speed_ratio_in_over_out_abs"] == 0.2


def test_mass_comparison_needs_matching_evidence():
    state = {"mass_kg": 1}
    same = metrics("mass_change", before=state, after=state)
    assert same == {"mass_saved_kg": 0, "mass_saved_pct": 0}
    for key in ("arm_mm", "stiffness_n_per_mm"):
        with pytest.raises(ValueError, match=key):
            metrics("mass_change", before={**state, key: 4}, after=state)
    for new_k in (10, 11):
        result = metrics(
            "mass_change",
            before=dict(mass_kg=1, arm_mm=-100, stiffness_n_per_mm=10),
            after=dict(mass_kg=0.8, arm_mm=0, stiffness_n_per_mm=new_k),
        )
        assert result["gravity_moment_before_nm"] == pytest.approx(-0.981)
        assert result["gravity_moment_after_nm"] == 0
        assert result["stiffness_loss_pct"] <= 0
        assert "saving_over_loss" not in result


@pytest.mark.parametrize(
    "change",
    [
        {"driver_teeth": True},
        {"driven_teeth": 12.5},
        {"pitch_mm": 0},
        {"pitch_mm": "5 mm"},
        {"center_mm": float("inf")},
        {"center_mm": 1},
        {"idler": True},
    ],
)
def test_reject_invalid_geometry(change):
    values = dict(driver_teeth=20, driven_teeth=30, pitch_mm=5, center_mm=80)
    with pytest.raises(ValueError):
        metrics("timing_belt", **(values | change))


def test_request_boundaries():
    row = dict(id="slot", kind="screw", pitch_mm=2, starts=2, turns=0)
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate({"items": [row, row]})
    for items in ([], [row] * 81, [dict(row, starts=0)], [dict(row, turns=1e308)]):
        with pytest.raises(ValueError):
            evaluate({"items": items})
    with pytest.raises(ValueError, match="Not a batch operation"):
        compile_batch({"steps": [{"operation": "mechanics.check", "items": [row]}]})
    assert not writes("mechanics", "check")
