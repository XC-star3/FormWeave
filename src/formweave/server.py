"""One local MCP entry point. No desktop process is started on import."""

import asyncio
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from .engineering import calculate
from .ir import Design
from .knowledge import EXAMPLES, lookup, sample
from .plugins import REGISTRY, Runtime
from .tasks import Jobs

mcp = FastMCP(
    "FormWeave",
    instructions="Use cad_validate before cad_build. Queries and checks work offline. Keep each returned document_id scoped to the target and current server session. Never repeat an uncertain write.",
)
runtime = Runtime()


def plugin(target):
    if target not in REGISTRY:
        raise ValueError(f"Unknown target. Choose {list(REGISTRY)}")
    return REGISTRY[target]()


@mcp.tool()
async def cad_status(target: str | None = None) -> dict[str, Any]:
    """Read connection state without creating documents or starting CAD."""
    targets = [target] if target else list(REGISTRY)
    return dict(
        zip(
            targets,
            await asyncio.gather(*(runtime.run(t, "status") for t in targets)),
            strict=True,
        )
    )


@mcp.tool()
def cad_capabilities(target: str) -> dict[str, Any]:
    """Discover declared operations and plugin-specific extensions for one target. Check runtime with cad_status."""
    return plugin(target).capabilities()


@mcp.tool()
def cad_knowledge(
    topic: str | None = None, query: str = "", target: str | None = None
) -> dict[str, Any]:
    """List, search, or read a complete knowledge topic. Select a target to include its native guidance."""
    if target is not None and target not in REGISTRY:
        raise ValueError("Unknown target")
    return lookup(topic, target, query)


@mcp.tool()
def cad_example(name: str | None = None) -> dict[str, Any]:
    """List native verification examples or obtain an editable CAD IR design by name."""
    return (
        sample(name)
        if name
        else {"examples": sorted(p.stem for p in EXAMPLES.glob("*.json"))}
    )


@mcp.tool()
def cad_engineering(
    operation: Literal[
        "mechanics",
        "dfm",
        "design_plan",
        "design_intent",
        "design_audit",
        "dependency_graph",
        "skeleton",
        "assembly_constraint",
        "motion_sweep",
        "robustness_test",
        "acceptance",
    ],
    params: dict,
) -> dict[str, Any]:
    """Offline engineering calculations and design reviews. Use cad_knowledge to find inputs and assumptions."""
    return calculate(operation, params)


@mcp.tool()
def cad_validate(target: str, design: Design) -> dict[str, Any]:
    """Check dimensions, dependency cycles, operation coverage and manufacturing inputs without writing."""
    return plugin(target).preflight(design)[1]


@mcp.tool()
async def cad_build(target: str, design: Design) -> dict[str, Any]:
    """Create a new unsaved native part. Check state, document_id and measured bodies before any update."""
    return await runtime.run(target, "build", design)


@mcp.tool()
async def cad_update(
    target: str, document_id: str, parameter: str, value: float
) -> dict[str, Any]:
    """Update one independent user parameter in its declared unit; rebuild and measure the identified document."""
    return await runtime.run(target, "update", document_id, parameter, value)


@mcp.tool()
async def cad_inspect(target: str, document_id: str) -> dict[str, Any]:
    """Read current geometry and feature health from an identified, active document."""
    return await runtime.run(target, "inspect", document_id)


@mcp.tool()
async def cad_extension(
    target: str, document_id: str, operation: str, params: dict | None = None
) -> dict[str, Any]:
    """Execute a discovered plugin action. save_part requires an explicit, new absolute file path."""
    result = await runtime.run(
        target, "extension", document_id, operation, params or {}
    )
    return result if isinstance(result, dict) else {"items": result}


@mcp.resource("formweave://knowledge/index")
def index() -> dict[str, Any]:
    return lookup()


@mcp.resource("formweave://schema/design")
def schema() -> dict[str, Any]:
    return Design.model_json_schema()


@mcp.prompt()
def design_review(target: str, task: str) -> str:
    return f"Design for {target}: {task}. Query relevant knowledge, confirm parameters and capabilities, validate the design and compare measured geometry with expected dimensions. Report unresolved evidence."


@mcp.tool()
async def cad_reopen(
    target: Literal["solidworks", "inventor"], path: str, design: Design
) -> dict[str, Any]:
    """Reopen an explicitly selected local IPT or SLDPRT with its design definition. Inspect before updates. Never saves changes."""
    return await runtime.run(target, "reopen", path, design)


@mcp.tool()
def cad_recipe(
    kind: Literal["skeleton", "round_stock"], params: dict
) -> dict[str, Any]:
    """Generate an editable skeleton or round stock design. Validate before building. Stock uses diameter, length and optional bore, pcd, hole_diameter and count in mm."""
    from .recipes import prepare_recipe

    return prepare_recipe(kind, params).model_dump(exclude_defaults=True)


@mcp.tool()
async def cad_robustness(
    target: str, design: Design, cases: list[dict]
) -> dict[str, Any]:
    """Test independent length changes in a new part, read actual geometry and restore the baseline. Stop on ambiguous writes."""
    import math

    from .ir import UNITS

    if not 1 <= len(cases) <= 12:
        raise ValueError("Use 1..12 trials")
    job = design.model_dump(exclude_defaults=True)
    calculate("robustness_test", {"job": job, "cases": cases})
    adapter = plugin(target)
    for row in cases:
        raw = design.parameters[row["parameter"]]
        unit = raw.get("unit", design.units) if isinstance(raw, dict) else design.units
        test = design.model_copy(deep=True)
        test.parameters[row["parameter"]] = {
            "value": row["value_mm"] / UNITS[unit][1],
            "unit": unit,
        }
        if not adapter.preflight(test)[1]["valid"]:
            raise ValueError("Trial preflight failed")
    initial = await runtime.run(target, "build", design)
    if initial["state"] != "completed":
        return initial
    doc = initial["document_id"]
    results = []
    for row in cases:
        name = row["parameter"]
        raw = design.parameters[name]
        spec = raw if isinstance(raw, dict) else {"value": raw}
        scale = UNITS[spec.get("unit", design.units)][1]
        actual = await runtime.run(target, "update", doc, name, row["value_mm"] / scale)
        bounds = [b["bounds_mm"] for b in actual["bodies"]]
        sizes = [[hi - lo for lo, hi in zip(*box)] for box in bounds]
        ok = actual["state"] == "completed"
        if "expected_size_mm" in row:
            ok = (
                ok
                and len(sizes) == 1
                and all(
                    abs(x - y) < 0.01
                    for x, y in zip(sizes[0], row["expected_size_mm"], strict=True)
                )
            )
        restored = await runtime.run(target, "update", doc, name, spec["value"])
        same = (
            restored["state"] == "completed"
            and len(initial["bodies"]) == len(restored["bodies"])
            and all(
                math.isclose(
                    b["volume_mm3"], c["volume_mm3"], rel_tol=1e-6, abs_tol=1e-5
                )
                for b, c in zip(initial["bodies"], restored["bodies"])
            )
        )
        results.append(
            {"parameter": name, "passed": ok, "size_mm": sizes, "restored": same}
        )
        if not same:
            break
    return {
        "document_id": doc,
        "cases": results,
        "passed": len(results) == len(cases)
        and all(v["passed"] and v["restored"] for v in results),
    }


jobs = Jobs()


@mcp.tool()
async def cad_submit(target: str, design: Design) -> dict[str, Any]:
    """Queue a validated native build. Hold the returned token to cancel or transfer control in this MCP session."""
    report = plugin(target).preflight(design)[1]
    if not report["valid"]:
        return {"state": "rejected", "preflight": report}
    return jobs.start(runtime, target, design)


@mcp.tool()
async def cad_task(
    action: Literal["list", "get", "cancel", "takeover"],
    task_id: str | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Inspect background jobs, request cancellation between steps, or rotate the session-local control token."""
    return jobs.query(action, task_id, token)


@mcp.tool()
async def cad_import(target: Literal["inventor"], path: str) -> dict[str, Any]:
    """Open an explicit IPT, IAM or exchange file as an independent document for inspection. No automatic save."""
    return await runtime.run(target, "import_file", path)


@mcp.tool()
async def cad_activate(target: Literal["inventor"], document_id: str) -> dict[str, Any]:
    """Activate a document managed by this server session and verify its identity."""
    return await runtime.run(target, "activate", document_id)


@mcp.tool()
async def cad_apply(
    target: Literal["inventor"], document_id: str, design: Design
) -> dict[str, Any]:
    """Append an independent, preflighted design sequence to the identified active Inventor part. Uses a native transaction. Use unique step and parameter names."""
    return await runtime.run(target, "apply", document_id, design)


@mcp.tool()
async def cad_attach(target: Literal["inventor"], expected_name: str) -> dict[str, Any]:
    """Register the active Inventor document by its exact display name from cad_status. Does not save or modify the model."""
    return await runtime.run(target, "attach_active", expected_name)


@mcp.tool()
async def cad_new(
    target: Literal["inventor"], kind: Literal["part", "assembly"] = "part"
) -> dict[str, Any]:
    """Create a blank Inventor part or assembly. Append part features with cad_apply or place existing parts with assembly_place.insert."""
    return await runtime.run(target, "new_document", kind)


@mcp.tool()
def cad_migration(query: str = "") -> dict[str, Any]:
    """Find the Inventor route, test evidence and limitations for a FormFusion operation. Search e.g. 'hole', 'assembly' or 'export'."""
    from .plugins.inventor.migration import routes

    items = routes(query.removeprefix("fusion_"))
    return {
        "source": "FormFusion e74b4f0",
        "target": "inventor",
        "count": len(items),
        "operations": items,
    }
