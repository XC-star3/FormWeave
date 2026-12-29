"""Additional desktop checks, explicitly using the stdio client and a new output directory."""

import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    folder = Path(
        "artifacts/inventor", datetime.now().strftime("workflows-%Y%m%d-%H%M%S")
    ).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "formweave"], env=dict(os.environ)
    )
    print(folder, flush=True)
    report = {}
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()

        async def call(method, **args):
            result = await client.call_tool("cad_" + method, args)
            if result.isError:
                raise RuntimeError(result.content[0].text)
            return result.structuredContent

        target = "inventor"
        design = await call("example", name="mounting-plate")
        trial = await call(
            "robustness",
            target=target,
            design=design,
            cases=[
                {
                    "parameter": "plate_length",
                    "value_mm": 160,
                    "expected_size_mm": [160, 80, 8],
                }
            ],
        )
        assert trial["passed"], trial
        report["robustness"] = trial["cases"]
        key = {"target": target, "document_id": trial["document_id"]}

        async def ext(operation, **params):
            return await call("extension", operation=operation, params=params, **key)

        snapshot = await ext("snapshot.take")
        await call("update", **key, parameter="plate_length", value=160)
        delta = await ext("compare.delta", before=snapshot["snapshot_id"])
        assert delta["parameters_mm"]["after"]["plate_length"] == 160
        assert (await ext("history.undo"))["parameters_mm"]["plate_length"] == 120
        assert (await ext("history.redo"))["parameters_mm"]["plate_length"] == 160
        await call("update", **key, parameter="plate_length", value=120)
        report["snapshot_fields"] = sorted(delta)
        report["history"] = [120, 160, 120]
        report["geometry"] = await ext(
            "geometry.select",
            body=1,
            entity="face",
            filter={"geometry": "cylinder", "radius": 3},
            expected_count=4,
        )
        assert len(report["geometry"]["items"]) == 4
        report["mass"] = await ext("mass_properties")
        report["review"] = await ext(
            "dfm.inspect",
            review={
                "process": "cnc",
                "features": [
                    {
                        "id": "bore",
                        "kind": "hole",
                        "diameter": "$hole_diameter",
                        "depth": "$plate_thickness",
                        "edge_distance": "$hole_margin",
                    }
                ],
            },
        )
        assert report["review"]["features"]["bore"]["metrics"]["radial_web_mm"] == 7
        await ext("save_part", path=str(folder / "review.ipt"))
        await ext("close_saved")
        job = await call(
            "recipe",
            kind="round_stock",
            params={
                "diameter": 60,
                "length": 10,
                "bore": 20,
                "pcd": 40,
                "count": 6,
                "hole_diameter": 4,
            },
        )
        token = await call("submit", target=target, design=job)
        for _ in range(240):
            state = await call("task", action="get", task_id=token["task_id"])
            if state["state"] not in ("queued", "running"):
                break
            await asyncio.sleep(0.5)
        assert state["state"] == "completed", state
        key["document_id"] = state["result"]["document_id"]
        report["background_stock"] = {
            "steps": len(state["completed"]),
            "volume_mm3": state["result"]["bodies"][0]["volume_mm3"],
        }
        await ext("save_part", path=str(folder / "round-stock.ipt"))
        await ext("close_saved")
        report["connection"] = await call("status", target=target)
        (folder / "workflow-report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8"
        )
        print(report["background_stock"], report["connection"])


if __name__ == "__main__":
    asyncio.run(main())
