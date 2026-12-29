import json
import re
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from formweave.engineering import calculate
from formweave.engineering.plate import verify_plate
from formweave.ir import Design, parameters
from formweave.knowledge import DATA, EXAMPLES, lookup, sample
from formweave.plugins.base import Adapter, Session
from formweave.plugins.solidworks import SolidWorks, expression, template
from formweave.server import cad_capabilities, cad_validate


def test_all_topics_and_legacy_examples():
    assert len(list((DATA / "references").glob("*.md"))) == 26
    assert len(list((DATA / "examples").glob("*.json"))) == 8
    assert not any(e["topic"].startswith("plugins/") for e in lookup()["topics"])
    for row in lookup(target="solidworks")["topics"]:
        assert lookup(row["topic"], "solidworks")["content"]
        assert not row["topic"].startswith("plugins/fusion")
    for p in (DATA / "examples").glob("*.json"):
        job = Design.model_validate_json(p.read_text())
        result = cad_validate("solidworks", job)
        if p.stem in ("assembly", "enclosure"):
            assert result["missing"] and not result["valid"]
        else:
            assert result["valid"]
    with pytest.raises(ValueError):
        lookup("../../LICENSE")


@pytest.mark.parametrize("case", [p.stem for p in EXAMPLES.glob("*.json")])
def test_examples(case):
    job = Design(**sample(case))
    for target in ("solidworks", "fusion"):
        assert cad_validate(target, job)["valid"]


def test_discovery():
    sw = cad_capabilities("solidworks")
    assert "equations" in sw["extensions"] and "timeline" not in sw["extensions"]
    assert "timeline" in cad_capabilities("fusion")["extensions"]
    assert expression("gap - 2 * margin") == '"gap" - 2 * "margin"'


@pytest.mark.parametrize(
    "expr",
    [
        "bad_name",
        "plate_length + 3",
        "plate_length / 0",
        "abs(plate_length)",
        "p",
        "plate_width * hole_margin",
        "plate_length ** 2",
    ],
)
def test_expression_errors(expr):
    job = Design(**sample("mounting-plate"))
    job.parameters["p"] = expr
    with pytest.raises(ValueError):
        parameters(job)


def test_conversions():
    job = Design(**sample("mounting-plate"))
    job.parameters["plate_length"] = {"value": 12, "unit": "cm"}
    job.parameters["gap"] = {"value": 1, "unit": "in"}
    assert parameters(job)["hole_spacing_x"] == (100, "length")
    assert parameters(job)["gap"] == (25.4, "length")


def test_preflight_no_launch():
    sw = SolidWorks()
    job = Design.model_validate_json((DATA / "examples/enclosure.json").read_text())
    assert sw.build(job)["state"] == "rejected" and sw.app is None
    job = Design(**sample("mounting-plate"))
    job.parameters["plate_width"] = 8
    with pytest.raises(ValueError):
        sw.build(job)
    assert sw.app is None


def test_template_choice(monkeypatch, tmp_path):
    class App:
        def GetUserPreferenceStringValue(self, k):
            return ""

    monkeypatch.delenv("FORMWEAVE_SW_TEMPLATE", raising=False)
    monkeypatch.setenv("ProgramData", str(tmp_path))
    folder = tmp_path / "SOLIDWORKS" / "SOLIDWORKS 2026" / "templates"
    folder.mkdir(parents=True)
    (folder / "gb_part.prtdot").touch()
    assert template(App(), 34).endswith("gb_part.prtdot")
    (folder / "other.prtdot").touch()
    with pytest.raises(RuntimeError):
        template(App(), 34)


def test_recipe_robustness():
    job = sample("mounting-plate")
    job.pop("name")
    result = calculate(
        "robustness_test",
        dict(job=job, cases=[{"parameter": "plate_length", "value_mm": 160}]),
    )
    assert result["cases"][0]["plates"]["base"]["size_mm"][0] == 160


def test_knowledge_math():
    for topic in ["transmission", "structural-design", "lightweighting"]:
        text = lookup("references/" + topic + ".md")["content"]
        for raw in re.findall(r"```json\n(.*?)\n```", text, re.S):
            assert calculate("mechanics", json.loads(raw))["items"]
    assert calculate("acceptance", {"rows": []})["status"] == "unverified"
    assert calculate(
        "design_plan", {"parts": [{"id": "motor", "kind": "buy", "quantity": 2}]}
    )["bom"] == {"motor": 2}
    assert calculate("design_intent", {"parts": 1})["recommended"] == "part"
    for v, expected in [(10, 7), (2, -1)]:
        hole = dict(kind="hole", id="H", depth=8, diameter=6, edge_distance=v)
        row = calculate("dfm", dict(process="cnc", features=[hole]))["features"]["H"]
        assert row["metrics"]["radial_web_mm"] == expected
        assert bool(row["findings"]) == (v == 2)


class Broken(Adapter):
    name = "test"
    counter = 0

    def create(self, job):
        return Session("test", job)

    def guard(self):
        pass

    def execute(self, *args):
        self.counter += 1
        raise TimeoutError("result unknown")


def test_interruption_not_replayed():
    adapter = Broken()
    reply = adapter.build(Design(**sample("mounting-plate")))
    assert reply["state"] == "interrupted" and adapter.counter == 1
    with pytest.raises(ValueError):
        adapter.update("wrong", "plate_length", 42)


def test_plate_roundoff_and_repeated_holes():
    import math

    plan = cad_validate("solidworks", Design(**sample("mounting-plate")))["plates"][
        "base"
    ]
    body = {"bounds_mm": [[0, 0, 0], plan["size_mm"]], "volume_mm3": plan["volume_mm3"]}

    def face(x, y, r):
        return {
            "geometry": "Cylinder",
            "origin_mm": [x, y, 0],
            "radius_mm": r,
            "area_mm2": 2 * math.pi * r * 8,
        }

    faces = [face(x, y, 5) for x in (5, 115) for y in (5, 75)] + [
        face(x, y, 3) for x, y in plan["hole_centers_mm"]
    ]
    faces[-1]["origin_mm"][0] -= 1e-12
    assert verify_plate(plan, body, faces)["matches"]
    faces[-1] = faces[-2]
    assert not verify_plate(plan, body, faces)["matches"]


async def test_stdio():
    async with (
        stdio_client(
            StdioServerParameters(command=sys.executable, args=["-m", "formweave"])
        ) as io,
        ClientSession(*io) as client,
    ):
        await client.initialize()
        assert len((await client.list_tools()).tools) >= 10
        assert (await client.list_resources()).resources
        job = (
            await client.call_tool("cad_example", {"name": "mounting-plate"})
        ).structuredContent
        reply = await client.call_tool(
            "cad_validate", {"target": "solidworks", "design": job}
        )
        assert reply.structuredContent["parameters"]["hole_spacing_x"] == 100
        bad = await client.call_tool(
            "cad_update",
            {
                "target": "solidworks",
                "document_id": "wrong",
                "parameter": "x",
                "value": 1,
            },
        )
        assert bad.isError


def test_invalid_coordinates_and_unknown_variants():
    job = Design(**sample("shaft"))
    job.steps[1]["start"] = [0, True]
    with pytest.raises(ValueError, match="coordinate"):
        cad_validate("solidworks", job)
    job = Design(**sample("boolean-cut"))
    job.steps[-1]["keep"] = True
    assert not cad_validate("solidworks", job)["valid"]
    job = Design(**sample("array"))
    job.steps[-1]["second_axis"] = "X"
    assert not cad_validate("solidworks", job)["valid"]


def test_sw_configuration_guard_and_existing_paths(tmp_path):
    from types import SimpleNamespace as NS

    sw = SolidWorks()
    sw.model = NS(ConfigurationManager=NS(ActiveConfiguration=NS(Name="second")))
    sw.app = NS(ActiveDoc=object(), GetProcessID=lambda: 42, IsSame=lambda a, b: 1)
    sw.pid = 42
    sw.session = Session("abc", Design(**sample("shaft")), config="first")
    with pytest.raises(RuntimeError, match="configuration changed"):
        sw.update("abc", "tail", 60)
    existing = tmp_path / "existing.SLDPRT"
    existing.write_bytes(b"keep")
    with pytest.raises(ValueError, match="new absolute"):
        sw.extension("save_part", path=str(existing))
    assert existing.read_bytes() == b"keep"


def test_design_decisions_and_checks():
    job = sample("mounting-plate")
    assert calculate("design_audit", {"job": job})["compatible"]
    assert calculate("dependency_graph", {"parameters": job["parameters"]})[
        "dependencies"
    ]["hole_spacing_x"] == ["hole_margin", "plate_length"]
    assert (
        calculate("motion_sweep", {"values": [1, 2, 3], "minimum": 0, "maximum": 4})[
            "samples"
        ]
        == 3
    )
    with pytest.raises(ValueError):
        calculate("motion_sweep", {"values": [-1, 2], "minimum": 0})
    s = calculate(
        "skeleton",
        {
            "parameters": {"span": 40},
            "spans": [{"name": "Ref", "parameter": "span", "axis": "x"}],
        },
    )
    assert len(s["job"]["steps"]) == 5
