"""Analytic reference geometry and independent verification, in millimeters."""

import math

from .workflows import mm


def plan_plate(p, bindings):
    def length(k):
        v = p[k]
        if isinstance(v, str) and v in bindings:
            return bindings[v]
        return mm(v)

    L, W, T = [length(k) for k in ("length", "width", "thickness")]
    if min(L, W, T) <= 0:
        raise ValueError("Plate dimensions must be positive")
    R = length("corner_radius") if "corner_radius" in p else 0
    if "corner_radius" in p and not 0 < R < min(L, W) / 2:
        raise ValueError("Invalid corner radius")
    hole = margin = 0
    centers = []
    web = None
    if "hole_diameter" in p:
        margin, hole = length("hole_margin"), length("hole_diameter")
        # Signed distance to a rounded rectangle at a symmetric hole center.
        clearance = margin if margin >= R else R - math.sqrt(2) * (R - margin)
        web = clearance - hole / 2
        if hole <= 0 or web <= 1e-7 or hole >= min(L, W) - 2 * margin:
            raise ValueError(
                "Hole breaks through the rounded edge or overlaps another hole"
            )
        centers = [[x, y] for x in (margin, L - margin) for y in (margin, W - margin)]
    return {
        "size_mm": [L, W, T],
        "radius_mm": R,
        "hole_diameter_mm": hole,
        "hole_centers_mm": centers,
        "edge_web_mm": web,
        "volume_mm3": (L * W - (4 - math.pi) * R**2 - math.pi * hole**2) * T,
    }


def preflight(steps, bindings):
    expected = {}
    bindings = dict(bindings)
    for key, t, a, p in steps:
        if (
            t == "parameters"
            and not key.startswith("$")
            and a in ("create", "set", "update")
        ):
            bindings.pop(p["name"], None)
        if t != "plate":
            continue
        fields = (
            "length",
            "width",
            "thickness",
            "corner_radius",
            "hole_margin",
            "hole_diameter",
        )
        if any(
            isinstance(p.get(k), str)
            and (p[k].isidentifier() or p[k].startswith("@"))
            and p[k] not in bindings
            for k in fields
        ):
            expected[key] = {
                "deferred": "Resolve expressions or existing parameters in the selected CAD"
            }
        else:
            expected[key] = plan_plate(p, bindings)
    return expected


def verify_plate(plan, body, faces):
    lo, hi = body["bounds_mm"]
    size = [b - a for a, b in zip(lo, hi, strict=True)]

    def close(a, b):
        return math.isclose(a, b, abs_tol=1e-5, rel_tol=1e-6)

    centers = plan["hole_centers_mm"]
    holes = []
    lengths = []
    corners = []
    L, W, T = plan["size_mm"]
    R = plan["radius_mm"]
    expected_corners = [[x, y] for x in (R, L - R) for y in (R, W - R)] if R else []
    for face in faces:
        if face["geometry"] != "Cylinder":
            continue
        if "axis" in face and not close(abs(face["axis"][2]), 1):
            continue
        x, y = face["origin_mm"][:2]
        if close(face["radius_mm"], R) and any(
            close(x, u) and close(y, v) for u, v in expected_corners
        ):
            corners.append([x, y])
        if close(face["radius_mm"] * 2, plan["hole_diameter_mm"]) and any(
            close(x, u) and close(y, v) for u, v in centers
        ):
            holes.append([x, y])
            lengths.append(face["area_mm2"] / (2 * math.pi * face["radius_mm"]))

    def matches(measured, expected):
        remaining = list(measured)
        for x, y in expected:
            match = next(
                (
                    i
                    for i, (u, v) in enumerate(remaining)
                    if close(x, u) and close(y, v)
                ),
                None,
            )
            if match is None:
                return False
            remaining.pop(match)
        return not remaining

    holes.sort(key=lambda pt: (round(pt[0], 6), round(pt[1], 6)))
    checks = {
        "size": all(close(x, y) for x, y in zip(size, plan["size_mm"], strict=True)),
        "origin": all(close(x, 0) for x in lo),
        "volume": close(body["volume_mm3"], plan["volume_mm3"]),
        "holes": matches(holes, centers) and all(close(h, T) for h in lengths),
        "corners": matches(corners, expected_corners),
    }
    return {
        "matches": all(checks.values()),
        "checks": checks,
        "expected": plan,
        "measured": {
            "size_mm": size,
            "hole_centers_mm": holes,
            "hole_wall_heights_mm": sorted(lengths),
            "corner_centers_mm": sorted(corners),
            "volume_mm3": body["volume_mm3"],
        },
    }
