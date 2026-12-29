"""Create native test parts through the real stdio server in a fresh folder."""

import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from verify_solidworks import measure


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

        target = "inventor"
        assert (
            "motion_sweep.run"
            in (await call("capabilities", target=target))["extensions"]
        )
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
                params={"path": str(folder / (case + ".ipt"))},
            )
            if case == "mounting-plate":
                await call("extension", **key, operation="view.iso")
                await call(
                    "extension",
                    **key,
                    operation="export.3mf",
                    params={"path": str(folder / "plate.3mf")},
                )
                for action, params in [
                    (
                        "capture.get",
                        {
                            "width": 1280,
                            "height": 800,
                            "path": str(folder / "plate.png"),
                        },
                    ),
                    ("export.step", {"path": str(folder / "plate.step")}),
                    ("export.stl", {"path": str(folder / "plate.stl")}),
                    ("export.dxf", {"path": str(folder / "plate.dxf"), "sketch": 1}),
                ]:
                    await call("extension", **key, operation=action, params=params)
            await call("extension", **key, operation="close_saved")
            print(case, rows[-1], flush=True)
            (folder / "report.json").write_text(
                json.dumps(report, indent=2), encoding="utf8"
            )
        design = await call("example", name="mounting-plate")
        opened = await call(
            "reopen",
            target=target,
            path=str(folder / "mounting-plate.ipt"),
            design=design,
        )
        measure("mounting-plate", opened)
        await call(
            "extension",
            target=target,
            document_id=opened["document_id"],
            operation="close_saved",
        )
        for case in ("cube", "enclosure", "bracket", "bushing", "assembly"):
            design = (await call("knowledge", topic=f"examples/{case}.json"))["content"]
            data = await call("build", target=target, design=design)
            assert data["state"] == "completed", data
            key = {"target": target, "document_id": data["document_id"]}

            async def ext(op, **params):
                return await call("extension", **key, operation=op, params=params)

            if case == "assembly":
                bom = await ext("bom.list")
                assert bom["bom"] == {"Base": 1, "Rotor": 1}, bom
                motion = await ext(
                    "motion_sweep.run",
                    joint="Pivot",
                    values=[0, 35, 90],
                    occurrences=["Base", "Rotor"],
                )
                assert motion["restored"] and all(
                    not r["interference"] for r in motion["samples"]
                )
                await ext("save_assembly", path=str(folder / "assembly.iam"))
                report[case] = {"bom": bom, "motion": motion, "joints": data["joints"]}
            else:
                await ext("save_part", path=str(folder / f"{case}.ipt"))
                report[case] = {
                    "volume_mm3": data["bodies"][0]["volume_mm3"],
                    "features": data["features"],
                }
            print(case, report[case], flush=True)
            (folder / "report.json").write_text(
                json.dumps(report, indent=2), encoding="utf8"
            )
            await ext("close_saved")
        reopened = await call(
            "reopen", target=target, path=str(folder / "assembly.iam"), design=design
        )
        key = {"target": target, "document_id": reopened["document_id"]}
        assert (await ext("bom.list"))["bom"] == {"Base": 1, "Rotor": 1}
        report["assembly"]["reopened"] = True
        await ext("close_saved")
        (folder / "report.json").write_text(
            json.dumps(report, indent=2), encoding="utf8"
        )
    return report


if __name__ == "__main__":
    dest = Path("artifacts/inventor") / datetime.now().strftime("%Y%m%d-%H%M%S")
    print(dest.resolve(), flush=True)
    asyncio.run(run(dest.resolve()))
