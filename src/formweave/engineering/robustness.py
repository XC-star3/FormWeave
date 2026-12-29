"""Rebuild a recipe in a new unsaved design. Never edit the source document."""

import math

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from . import dfm
from .design import check_job
from .plate import preflight
from .workflows import compile_batch, literal_lengths


class Trial(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    parameter: str = Field(min_length=1)
    value_mm: FiniteFloat
    # Optional independent measurement of a single body in local component space.
    expected_size_mm: tuple[FiniteFloat, FiniteFloat, FiniteFloat] | None = Field(
        default=None, strict=False
    )
    component: str | None = Field(default=None, min_length=1)


def prepare(p):
    job = p["job"]
    audit = check_job(job)
    steps = compile_batch(job)
    if job.get("background") or any(t == "export" for _, t, _, _ in steps):
        raise ValueError("Test jobs must be synchronous and cannot export")
    if job.get("intent") == "assembly" or not audit["compatible"]:
        raise ValueError("Use a self-contained part or hybrid recipe")
    values = literal_lengths(job)
    preflight(steps, values)
    if "review" in job:
        dfm.evaluate(job["review"], values)
    trials = [Trial.model_validate(item) for item in p["cases"]]
    plans = []
    for trial in trials:
        if trial.expected_size_mm and min(trial.expected_size_mm) <= 0:
            raise ValueError("Expected positive body dimensions")
        if trial.parameter not in values or math.isclose(
            trial.value_mm, values[trial.parameter], abs_tol=1e-6
        ):
            raise ValueError("Change a declared, independent literal length parameter")
        if any(
            t == "parameters"
            and not key.startswith("$")
            and a in ("set", "create", "update")
            and args["name"] == trial.parameter
            for key, t, a, args in steps
        ):
            raise ValueError("Test parameter is reassigned by the recipe")
        dims = dict(values, **{trial.parameter: trial.value_mm})
        plan = {
            "parameter": trial.parameter,
            "value_mm": trial.value_mm,
            "plates": preflight(steps, dims),
        }
        if job.get("review") is not None:
            plan["review"] = dfm.evaluate(job["review"], dims)
        plans.append(plan)
    return {
        "audit": audit,
        "cases": plans,
        "scope": "Preflight only. No CAD writes.",
    }
