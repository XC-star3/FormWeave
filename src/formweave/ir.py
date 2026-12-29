"""CAD IR v1. Numeric coordinates are mm. Named parameters carry their units."""

import ast
import math
import operator
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .engineering import design, dfm, plate
from .engineering.catalog import validate
from .engineering.workflows import compile_batch, ordered_parameters


class Design(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    version: Literal["1.0"] = "1.0"
    name: str = Field(default="Part", min_length=1, max_length=128)
    units: Literal["mm", "cm", "in"] = "mm"
    intent: Literal["part", "assembly", "hybrid"] = "part"
    parameters: dict = Field(default_factory=dict, max_length=100)
    steps: list[dict] = Field(min_length=1, max_length=100)
    strict: bool = False
    exceptions: dict[str, str] = Field(default_factory=dict)
    review: dict | None = None


UNITS = {
    "mm": ("length", 1),
    "cm": ("length", 10),
    "in": ("length", 25.4),
    "deg": ("angle", 1),
    "": ("scalar", 1),
}
MATH = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def evaluate(expr, known):
    if len(expr) > 512:
        raise ValueError("Parameter expression too long")
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Invalid expression") from exc
    if sum(1 for _ in ast.walk(tree)) > 120:
        raise ValueError("Expression too complex")

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return float(node.value), "scalar"
        if isinstance(node, ast.Name) and node.id in known:
            return known[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            x, u = visit(node.operand)
            return (-x if isinstance(node.op, ast.USub) else x), u
        if isinstance(node, ast.BinOp) and type(node.op) in MATH:
            a, u = visit(node.left)
            b, v = visit(node.right)
            if isinstance(node.op, (ast.Add, ast.Sub)):
                if u != v:
                    raise ValueError("Incompatible units in sum")
            elif isinstance(node.op, ast.Mult):
                if u != "scalar" and v != "scalar":
                    raise ValueError("Expected a scalar factor")
                if u == "scalar":
                    u = v
            else:
                if b == 0:
                    raise ValueError("Division by zero")
                if u == v:
                    u = "scalar"
                elif v != "scalar":
                    raise ValueError("Incompatible units in ratio")
            return MATH[type(node.op)](a, b), u
        raise ValueError("Unknown parameter or unsupported expression: " + expr)

    return visit(tree.body)


def parameters(job):
    values = {}
    for name in ordered_parameters(job.parameters):
        raw = job.parameters[name]
        spec = raw if isinstance(raw, dict) else {"value": raw}
        unit = spec.get("unit", job.units)
        if unit not in UNITS:
            raise ValueError("Unknown unit: " + str(unit))
        kind, scale = UNITS[unit]
        value = spec["value"]
        if type(value) in (int, float):
            x = float(value) * scale
        elif isinstance(value, str):
            x, derived = evaluate(value, values)
            if derived == "scalar" and not any(c.isalpha() for c in value):
                x *= scale
            elif derived != kind:
                raise ValueError("Expression unit mismatch: " + name)
        else:
            raise ValueError("Expected scalar or expression: " + name)
        if not math.isfinite(x):
            raise ValueError("Nonfinite parameter: " + name)
        values[name] = (x, kind)
    return values


def compile_design(job, operations):
    job = job if isinstance(job, Design) else Design.model_validate(job)
    data = job.model_dump(exclude_none=True, exclude_defaults=True)
    validate("batch", "check", data)
    params = parameters(job)
    rows = compile_batch(data)
    missing = []
    lengths = {n: x for n, (x, u) in params.items() if u == "length"}
    for key, t, a, p in rows:
        op = t + "." + a
        if t in ("sketch_geometry", "dimensions"):
            for field in ("start", "end", "center", "point", "text"):
                if field not in p:
                    continue
                point = p[field]
                if isinstance(point, str) and point.startswith("@"):
                    continue
                if not isinstance(point, list) or len(point) != 2:
                    raise ValueError(
                        f"{key}.{field} needs a 2D coordinate or point reference"
                    )
                for v in point:
                    if isinstance(v, str) and v in params and params[v][1] == "length":
                        continue
                    if type(v) not in (int, float) or not math.isfinite(v):
                        raise ValueError(f"Invalid coordinate: {key}.{field}")
        if op not in operations:
            missing.append({"step": key, "operation": op})
        if t == "parameters" and not key.startswith("$"):
            raise ValueError("Declare all parameters in parameters")
        for name in (
            "distance",
            "radius",
            "diameter",
            "width",
            "length",
            "thickness",
            "hole_margin",
            "outer",
            "recess",
            "hole_diameter",
            "corner_radius",
            "spacing",
            "second_spacing",
            "depth",
            "count",
            "second_count",
            "angle",
            "value",
        ):
            if name not in p or t == "parameters":
                continue
            v = p[name]
            kind = (
                "scalar"
                if name.endswith("count")
                else "angle"
                if name == "angle" or (t, a) == ("dimensions", "angle")
                else "length"
            )
            if isinstance(v, str) and not v.startswith("@"):
                if v not in params or params[v][1] != kind:
                    raise ValueError(f"{key}.{name} requires {kind} parameter")
                v = params[v][0]
            if type(v) not in (int, float):
                raise ValueError(f"Invalid dimension {key}.{name}")
            if not math.isfinite(v):
                raise ValueError("Nonfinite dimension")
            if kind == "scalar" and (not float(v).is_integer() or not 2 <= v <= 10000):
                raise ValueError("Invalid pattern count")
            if name != "value" and t not in ("construction", "transform") and v <= 0:
                raise ValueError("Expected positive " + name)
    audit = design.review_steps(
        rows, job.intent, strict=job.strict, exceptions=job.exceptions
    )
    report = {
        "valid": not missing and audit["compatible"],
        "missing": missing,
        "audit": audit,
        "parameters": {k: x for k, (x, _) in params.items()},
        "plates": plate.preflight(rows, lengths),
        "review": dfm.evaluate(job.review, lengths) if job.review else None,
        "steps": [{"id": k, "operation": t + "." + a} for k, t, a, _ in rows],
    }
    return rows, report
