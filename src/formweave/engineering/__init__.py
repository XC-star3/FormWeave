"""Offline rules migrated from FormFusion. No desktop connection required."""

from . import acceptance, design, dfm, engineering, mechanics, robustness
from .catalog import validate

ACTIONS = {
    "mechanics": ("check", mechanics.evaluate),
    "dfm": ("check", dfm.evaluate),
    "design_plan": ("check", engineering.plan),
    "design_intent": ("plan", design.intent_plan),
    "design_audit": ("check", lambda p: design.check_job(p["job"])),
    "skeleton": ("plan", design.skeleton_job),
    "assembly_constraint": ("plan", design.constraint_plan),
    "dependency_graph": ("check", lambda p: design.graph(p["parameters"])),
    "motion_sweep": (
        "check",
        lambda p: engineering.check_limits(
            p["values"], p.get("minimum"), p.get("maximum")
        ),
    ),
    "robustness_test": ("check", robustness.prepare),
}


def calculate(operation, params):
    if operation == "acceptance":
        return acceptance.evaluate(**params)
    if operation not in ACTIONS:
        raise ValueError(f"Unknown engineering check: {operation}")
    action, fn = ACTIONS[operation]
    validate(operation, action, params)
    return fn(params)
