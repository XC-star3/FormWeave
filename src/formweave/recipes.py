"""Translate reusable engineering recipes to the common design representation."""

from .engineering import calculate
from .ir import Design
from .knowledge import sample


def prepare_recipe(kind, params):
    if kind == "skeleton":
        return Design.model_validate(calculate("skeleton", params)["job"])
    if kind != "round_stock":
        raise ValueError("Unknown recipe")
    diameter = params["diameter"]
    length = params["length"]
    if not all(type(v) in (int, float) and v > 0 for v in (diameter, length)):
        raise ValueError("Positive diameter and length required")
    bolt = set(params) & {"pcd", "hole_diameter", "count"}
    if bolt and len(bolt) != 3:
        raise ValueError("Supply pcd, hole_diameter and count together")
    if set(params) - {
        "diameter",
        "length",
        "name",
        "bore",
        "pcd",
        "hole_diameter",
        "count",
    }:
        raise ValueError("Unknown stock fields")
    job = sample("flange")
    job["name"] = params.get("name", "RoundStock")
    job["parameters"].update(flange_od=diameter, flange_thickness=length)
    job["steps"][2]["radius"] = diameter / 2
    bore = params.get("bore", 0)
    if not 0 <= bore < diameter:
        raise ValueError("Invalid bore")
    if bolt:
        import math

        pcd, n, d = params["pcd"], params["count"], params["hole_diameter"]
        if (
            type(n) is not int
            or n < 2
            or not 0 < d < min(pcd - bore, diameter - pcd, pcd * math.sin(math.pi / n))
        ):
            raise ValueError("Bolt holes intersect a boundary or each other")
        job["parameters"].update(
            pitch_diameter=pcd, bolt_diameter=d, bolt_count={"value": n, "unit": ""}
        )
        next(s for s in job["steps"] if s.get("id") == "spoke")["end"] = [pcd / 2, 0]
    else:
        job["steps"] = job["steps"][:5]
        job["parameters"] = {
            k: v
            for k, v in job["parameters"].items()
            if k in ("flange_od", "flange_thickness")
        }
    if bore:
        job["parameters"]["bore_diameter"] = bore
        job["steps"].extend(
            [
                dict(id="bore_sketch", operation="sketch.create", name="Bore"),
                dict(
                    id="center",
                    operation="sketch.describe",
                    sketch="@bore_sketch.token",
                ),
                dict(
                    id="bore_circle",
                    operation="sketch_geometry.circle",
                    sketch="@bore_sketch.token",
                    center="@center.points.0.token",
                    radius=bore / 2,
                ),
                dict(
                    operation="dimensions.diameter",
                    entities=["@bore_circle.entities.0.token"],
                    sketch="@bore_sketch.token",
                    text=[bore, bore],
                    value="$bore_diameter",
                ),
                dict(
                    operation="feature.extrude",
                    sketch="@bore_sketch.token",
                    distance="$flange_thickness",
                    operation_type="cut",
                ),
            ]
        )
    return Design.model_validate(job)
