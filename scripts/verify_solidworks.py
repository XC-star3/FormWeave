"""Create native test parts through the real stdio server in a fresh folder."""

import asyncio
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def measure(case, data, parameter=None):
    assert data.get("state") == "completed", data
    assert data["healthy"] and len(data["bodies"]) == 1
    b = data["bodies"][0]
    if case == "mounting-plate":
        assert data["fully_constrained"] and data["plate"]["matches"]
    if case == "flange":
        points = [
            f["origin_mm"][:2]
            for f in b["cylinders"]
            if math.isclose(f["radius_mm"], 3, abs_tol=0.001)
        ]
        count = 8 if parameter else 6
        assert len(points) == count and data["fully_constrained"]
        assert all(abs(math.hypot(*pt) - 30) < 0.01 for pt in points)
        angles = sorted(math.degrees(math.atan2(y, x)) for x, y in points)
        assert all(abs(v - u - 360 / count) < 0.01 for u, v in zip(angles, angles[1:]))
    if case == "shaft":
        assert data["fully_constrained"]
        assert abs(b["bounds_mm"][1][1] - (12 if parameter else 10)) < 0.01
    if case.startswith("boolean-"):
        expected = {"join": 1500, "cut": 500, "intersect": 500}[case.split("-")[1]]
        assert abs(b["volume_mm3"] - expected) < 0.1
        assert (
            abs(b["bounds_mm"][0][0] - (5 if case == "boolean-intersect" else 0)) < 0.01
        )
    if case == "array":
        pts = {
            (round(c["origin_mm"][0], 3), round(c["origin_mm"][1], 3))
            for c in b["cylinders"]
        }
        nx, ny, sx, sy = parameter or (3, 2, 20, 20)
        assert pts == {
            (20 + i * sx, 20 + j * sy) for i in range(nx) for j in range(ny)
        }, pts
    return {
        "volume_mm3": b["volume_mm3"],
        "bounds_mm": b["bounds_mm"],
        "cylinders": len(b["cylinders"]),
        "sketch_status": data["sketch_status"],
    }


async def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "formweave"], env=dict(os.environ)
    )
    report = {}
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()

        async def call(tool, **kwargs):
            reply = await client.call_tool("cad_" + tool, kwargs)
            if reply.isError:
                raise RuntimeError(reply.content[0].text)
            return reply.structuredContent

        target = "solidworks"
        assert "equations" in (await call("capabilities", target=target))["extensions"]
        previous = None
        for case in (
            "mounting-plate",
            "flange",
            "shaft",
            "array",
            "boolean-join",
            "boolean-cut",
            "boolean-intersect",
        ):
            design = await call("example", name=case)
            assert (await call("validate", target=target, design=design))["valid"]
            data = await call("build", target=target, design=design)
            key = {"target": target, "document_id": data["document_id"]}
            if previous:
                mismatch = await client.call_tool("cad_inspect", previous)
                assert mismatch.isError, "Inactive document must be rejected"
            previous = key
            report[case] = rows = [measure(case, data)]
            edits = {
                "mounting-plate": [
                    ("plate_length", 160, None),
                    ("plate_thickness", 10, None),
                    ("hole_diameter", 8, None),
                    ("plate_length", 120, None),
                    ("plate_thickness", 8, None),
                    ("hole_diameter", 6, None),
                ],
                "flange": [("bolt_count", 8, True), ("bolt_count", 6, None)],
                "shaft": [("head_radius", 12, True), ("head_radius", 10, None)],
                "array": [
                    ("columns", 4, (4, 2, 20, 20)),
                    ("rows", 3, (4, 3, 20, 20)),
                    ("step_x", 15, (4, 3, 15, 20)),
                    ("step_y", 15, (4, 3, 15, 15)),
                    ("columns", 3, (3, 3, 15, 15)),
                    ("rows", 2, (3, 2, 15, 15)),
                    ("step_x", 20, (3, 2, 20, 15)),
                    ("step_y", 20, None),
                ],
            }
            for name, value, expected in edits.get(case, []):
                changed = await call("update", **key, parameter=name, value=value)
                rows.append(
                    {
                        "parameter": name,
                        "value": value,
                        **measure(case, changed, expected),
                    }
                )
            measure(case, await call("inspect", **key))
            await call(
                "extension",
                **key,
                operation="save_part",
                params={"path": str(folder / (case + ".SLDPRT"))},
            )
            print(case, rows[-1], flush=True)
            (folder / "report.json").write_text(
                json.dumps(report, indent=2), encoding="utf8"
            )
    return report


if __name__ == "__main__":
    dest = Path("artifacts/solidworks") / datetime.now().strftime("%Y%m%d-%H%M%S")
    print(dest.resolve(), flush=True)
    asyncio.run(run(dest.resolve()))
