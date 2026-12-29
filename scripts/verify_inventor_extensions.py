"""Exercise native Inventor operations only on newly created, disposable test documents."""

import json
from datetime import datetime
from pathlib import Path

from formweave.ir import Design
from formweave.knowledge import DATA, sample
from formweave.plugins.inventor import Inventor
from formweave.plugins.inventor.common import items


def run():
    root = Path("artifacts/inventor") / datetime.now().strftime(
        "extensions-%Y%m%d-%H%M%S"
    )
    root = root.resolve()
    root.mkdir(parents=True)
    report = {}
    print(root, flush=True)

    def probe(op, **params):
        try:
            value = a.extension(op, **params)
            json.dumps(value)
            report[op] = "ok"
            return value
        except Exception as exc:
            report[op] = str(exc)[:220]
            print(op, report[op], flush=True)
        finally:
            (root / "extensions.json").write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8"
            )

    def cleanup():
        if (
            a.session
            and a.app.ActiveDocument
            and a.doc.InternalName == a.app.ActiveDocument.InternalName
        ):
            a.doc.Close(True)

    a = Inventor()
    a.connect(False)
    try:
        res = a.build(Design(**sample("mounting-plate")))
        assert res["state"] == "completed", res
        for op in "design_intent.get design_audit.inspect document.list inspect.timeline inspect.licensing history.list timeline_audit.get".split():
            probe(op)
        for op in "front top left right back bottom fit".split():
            probe("view." + op)
        probe("view.focus", body=1)
        probe("visual_review.capture", directory=str(root), views=["front", "iso"])
        probe("measure.length", body=1, edge=1)
        probe("measure.volume", body=1)
        probe("properties.get", body=1)
        probe(
            "measure.angle",
            first={"body": 1, "kind": "face", "index": 3},
            second={"body": 1, "kind": "face", "index": 4},
        )
        probe(
            "parameter_group.create", values={"fw_span": 20, "fw_half": "fw_span / 2"}
        )
        snap = probe("snapshot.take")
        if snap:
            probe("snapshot.get", snapshot_id=snap["snapshot_id"])
            probe(
                "repair.parameter",
                name="plate_length",
                expected_expression=a.params.Item("plate_length").Expression,
                value=130,
            )
            probe(
                "compare.diff",
                before=snap["snapshot_id"],
                after=probe("snapshot.take")["snapshot_id"],
            )
        for key, kind in (
            ("appearance.material", "MaterialAssets"),
            ("appearance.appearance", "AppearanceAssets"),
        ):
            for lib in items(a.app.AssetLibraries):
                assets = getattr(lib, kind)
                if assets.Count > 1:
                    probe(key, library=lib.DisplayName, name=assets.Item(2).DisplayName)
                    break
        dest = str(root / "scratch.ipt")
        probe("save_part", path=dest)
        for op in ("files.get", "versions.get", "versions.list"):
            probe(op)
        probe("document.save", expected_path=dest)
        probe("save.save", expected_path=dest)
        probe("save.save_as", path=str(root / "copy.ipt"))
        probe("project_asset.new_folder", directory=str(root), name="sub")
        probe(
            "project_asset.copy", path=dest, destination=str(root / "sub" / "test.ipt")
        )
        for op in ("files.list", "folders.list", "folders.get"):
            probe(op, path=str(root))
        probe("files.search", path=str(root), query="scratch")
        probe("projects.search", query="Default")
        probe("project_asset.close_clean")
    finally:
        cleanup()
    a = Inventor()
    a.connect(False)
    try:
        res = a.build(
            Design.model_validate_json((DATA / "examples/assembly.json").read_text())
        )
        assert res["state"] == "completed", res
        for op in (
            "external_component.list",
            "assembly_overview.get",
            "component.list",
            "joint.list",
            "motion_link.list",
        ):
            probe(op)
        probe("occurrence.get", occurrence="Rotor")
        probe("occurrence.ground_to_parent", occurrence="Base", grounded=True)
        probe(
            "component_audit.inspect",
            plan={
                "parts": [
                    {"id": "Base", "kind": "make"},
                    {"id": "Rotor", "kind": "make"},
                ]
            },
        )
        probe("joint.update", joint="Pivot", kind="cylindrical")
        result = probe("external_component.insert", path=dest, offset=[200, 0, 0])
        if result:
            name = result["path"]
            probe("occurrence.position", occurrence=name, offset=[250, 0, 0])
            probe("external_component.update", occurrence=name)
            probe("component.instance", source=name, offset=[450, 0, 0])
            probe("component.rename", occurrence=name, name="Fixture")
            probe(
                "external_component.replace",
                occurrence="Fixture",
                path=str(root / "copy.ipt"),
            )
        probe("fastener.insert", path=dest, offsets=[[800, 0, 0]])
    finally:
        cleanup()
    a = Inventor()
    a.connect(False)
    try:
        res = a.build(Design(**sample("mounting-plate")))
        probe("modify.delete", target=3, confirm_name=a.fs.Item(3).Name)
        s = a.start("XY", "Project")
        probe(
            "projection.create",
            sketch=s.Name,
            entities=[{"body": 1, "kind": "edge", "index": 1}],
        )
        s = a.start("XY", "Constraint")
        line = s.SketchLines.AddByTwoPoints(a.point([12, 21]), a.point([15, 27]))
        index = next(
            i
            for i, obj in enumerate(items(s.SketchEntities), 1)
            if obj.Type == line.Type
        )
        probe(
            "sketch_solver.constrain", sketch=s.Name, kind="vertical", entities=[index]
        )
    finally:
        cleanup()
    print(
        "Passed", sum(v == "ok" for v in report.values()), "of", len(report), flush=True
    )
    return report


if __name__ == "__main__":
    run()
