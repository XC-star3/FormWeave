import asyncio
import xml.etree.ElementTree as ET
from types import SimpleNamespace as NS
from zipfile import ZipFile

import pytest

from formweave.ir import Design
from formweave.knowledge import DATA, EXAMPLES, sample
from formweave.plugins.inventor import Inventor
from formweave.plugins.inventor.advanced import write_3mf
from formweave.plugins.inventor.common import expression, new_path
from formweave.recipes import prepare_recipe
from formweave.server import cad_capabilities
from formweave.tasks import Jobs


@pytest.mark.parametrize(
    "path", list((DATA / "examples").glob("*.json")) + list(EXAMPLES.glob("*.json"))
)
def test_all_recipes_offline(path):
    a = Inventor()
    rows, report = a.preflight(Design.model_validate_json(path.read_text()))
    assert rows and report["valid"] and not report["missing"]
    assert a.app is None


def test_api_surface():
    scope = cad_capabilities("inventor")
    assert "feature.revolve" in scope["operations"]
    assert "export.step" in scope["extensions"]
    assert "export.f3d" not in scope["extensions"]
    assert "motion_sweep.run" in scope["extensions"]
    assert "motion_sweep.run" not in cad_capabilities("solidworks")["extensions"]
    assert expression(25.4) == "25.4 mm" and expression("diameter") == "diameter"


def test_reject_before_com():
    a = Inventor()
    design = Design(**sample("array"))
    design.steps[-1]["second_axis"] = "X"
    assert a.build(design)["state"] == "rejected"
    assert a.app is None


def test_existing_file_protected(tmp_path):
    path = tmp_path / "disk.ipt"
    path.write_bytes(b"keep")
    with pytest.raises(ValueError):
        new_path(path, ".ipt")
    assert path.read_bytes() == b"keep"


def test_guard_switched_state():
    a = Inventor()
    a.doc = NS(InternalName="I", FullFileName="P", ModelStateName="M")
    a.app = NS(ActiveDocument=a.doc)
    a.session = NS(config="M")
    a.guard()
    a.doc.ModelStateName = "OTHER"
    with pytest.raises(RuntimeError, match="model state"):
        a.guard()
    a.app.ActiveDocument = NS(InternalName="II")
    with pytest.raises(RuntimeError, match="document changed"):
        a.guard()


def test_mesh_mm_and_indices(tmp_path):
    body = NS(
        CalculateFacets=lambda tol: (
            4,
            4,
            (0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1),
            (),
            (1, 3, 2, 1, 2, 4, 2, 3, 4, 3, 1, 4),
        )
    )
    out = tmp_path / "mesh.3mf"
    write_3mf([body], out)
    model = ET.fromstring(ZipFile(out).read("3D/3dmodel.model"))
    assert model.attrib["unit"] == "millimeter"
    assert float(model.findall(".//{*}vertex")[1].attrib["x"]) == 10
    assert model.findall(".//{*}triangle")[0].attrib == dict(v1="0", v2="2", v3="1")
    with pytest.raises(ValueError):
        write_3mf([body], out)


def test_round_stock():
    stock = prepare_recipe(
        "round_stock",
        dict(diameter=80, length=12, pcd=50, count=6, hole_diameter=5, bore=20),
    )
    assert Inventor().preflight(stock)[1]["valid"]
    with pytest.raises(ValueError):
        prepare_recipe(
            "round_stock",
            dict(diameter=80, length=12, pcd=50, count=6, hole_diameter=15, bore=40),
        )


async def test_cancel_control():
    class FakeRuntime:
        async def run(self, target, method, job, stop, progress):
            assert stop.is_set()
            return {"state": "cancelled"}

    jobs = Jobs()
    record = jobs.start(FakeRuntime(), "inventor", Design(**sample("array")))
    key = record["task_id"]
    token = jobs.query("takeover", key, record["takeover_token"])["takeover_token"]
    with pytest.raises(ValueError):
        jobs.query("cancel", key, record["takeover_token"])
    jobs.query("cancel", key, token)
    await asyncio.sleep(0)
    assert jobs.query("get", key)["state"] == "cancelled"


def test_full_inventory_and_limits():
    from formweave.engineering.catalog import OPS
    from formweave.plugins.inventor.migration import routes

    data = routes()
    assert len(data) == 208
    assert {row["operation"] for row in data} == {
        t + "." + a for t, g in OPS.items() for a in g
    }
    assert routes("export.f3d")[0]["scope"] == "Fusion 专属"
    assert routes("transform.scale")[0]["scope"] == "替代流程"


def test_joint_planning():
    from formweave.engineering import calculate

    item = {"kind": "center", "first_geometry": "shaft", "second_geometry": "bore"}
    assert (
        calculate(
            "assembly_constraint",
            {"first": "rotor", "second": "base", "constraints": [item]},
        )["execution"]
        == "manual"
    )


def test_bad_preflight_has_no_side_effects():
    job = Design.model_validate_json((DATA / "examples/assembly.json").read_text())
    job.intent = "part"
    a = Inventor()
    assert a.build(job)["state"] == "rejected" and not a.app


async def test_registered_mcp_inventory():
    from formweave.server import mcp

    names = {tool.name for tool in await mcp.list_tools()}
    assert {
        "cad_import",
        "cad_attach",
        "cad_apply",
        "cad_submit",
        "cad_task",
        "cad_robustness",
        "cad_activate",
        "cad_reopen",
        "cad_recipe",
        "cad_migration",
    } <= names
    assert Jobs().query("list") == {"tasks": []}
