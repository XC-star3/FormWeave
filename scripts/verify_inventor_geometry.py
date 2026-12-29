"""Reproducible native sketch and feature probes on disposable Inventor documents."""

import json
from datetime import datetime
from pathlib import Path

from formweave.ir import Design
from formweave.knowledge import DATA
from formweave.plugins.inventor import Inventor
from formweave.plugins.inventor.common import items


def run():
    out = Path("artifacts/inventor") / datetime.now().strftime(
        "geometry-%Y%m%d-%H%M%S.json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    results = {}

    def probe(name, fn):
        try:
            fn()
            results[name] = "ok"
        except Exception as exc:
            results[name] = str(exc)[:240]
            print("FAIL", name, results[name], flush=True)
        out.write_text(
            json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8"
        )

    a = Inventor()
    a.connect(False)
    try:
        a.new_document("part")

        def sketch_test(kind):
            s = a.start("XY")

            def geometry(what, **params):
                return a.execute("sketch_geometry", what, dict(params, sketch=s))[
                    "entities"
                ][0]["token"]

            def line(start, end):
                return geometry("line", start=start, end=end)

            def circle(x, y, r):
                return geometry("circle", center=[x, y], radius=r)

            if kind == "arc":
                geometry("arc", start=[10, 10], through=[12, 15], end=[15, 10])
            elif kind == "spline":
                geometry("spline", points=[[10, 10], [15, 17], [24, 13]])
            elif kind == "angle":
                a.dimension(
                    s,
                    "angle",
                    dict(
                        entities=[line([10, 10], [20, 11]), line([10, 10], [12, 20])],
                        text=[17, 15],
                        value=45,
                    ),
                )
            elif kind == "radius":
                a.dimension(
                    s,
                    "radius",
                    dict(entities=[circle(10, 10, 5)], text=[16, 16], value=6),
                )
            else:
                if kind == "coincident":
                    entities = [
                        geometry("point", point=[16, 14]),
                        line([10, 10], [28, 11]),
                    ]
                elif kind == "concentric":
                    entities = [circle(10, 10, 5), circle(10, 12, 2)]
                elif kind == "tangent":
                    entities = [line([12, 6], [30, 7]), circle(15, 10, 3)]
                elif kind == "midpoint":
                    entities = [
                        geometry("point", point=[18, 12]),
                        line([12, 6], [30, 7]),
                    ]
                elif kind == "symmetric":
                    entities = [
                        geometry("point", point=[12, 12]),
                        geometry("point", point=[31, 11]),
                        line([20, 8], [20, 22]),
                    ]
                elif kind == "smooth":
                    crv = geometry("spline", points=[[10, 10], [15, 17], [24, 13]])
                    entities = [crv, line(crv.EndSketchPoint, [32, 8])]
                else:
                    entities = [line([10, 10], [13, 20])]
                    if kind not in ("vertical", "fixed"):
                        entities.append(line([22, 11], [30, 13]))
                a.constraint(s, kind, {"entities": entities})
            assert a.doc.Update2(False) and s.ConstraintStatus != 51715

        for k in (
            "arc",
            "spline",
            "angle",
            "radius",
            "coincident",
            "vertical",
            "parallel",
            "perpendicular",
            "tangent",
            "concentric",
            "equal",
            "midpoint",
            "symmetric",
            "collinear",
            "fixed",
            "smooth",
        ):
            prefix = (
                "sketch_geometry"
                if k in ("arc", "spline")
                else "dimensions"
                if k in ("angle", "radius")
                else "constraints"
            )
            probe(prefix + "." + k, lambda: sketch_test(k))
        probe(
            "construction.point",
            lambda: a.execute("construction", "point", {"point": [1, 2, 3]}),
        )
        probe(
            "construction.axis",
            lambda: a.execute(
                "construction", "axis", {"start": [2, 2, 1], "end": [5, 5, 6]}
            ),
        )

        def sweep():
            path = a.start("XZ")
            segment = path.SketchLines.AddByTwoPoints(a.point([0, 0]), a.point([0, 30]))
            profile = a.start("XY")
            profile.SketchCircles.AddByCenterRadius(a.point([0, 0]), 0.3)
            a.execute("feature", "sweep", {"sketch": profile, "path": segment})

        probe("feature.sweep", sweep)
        other = Inventor(a.app)
        other.new_document("part")
        try:

            def activate():
                a.doc.Activate()
                a.guard()

            probe("document.activate", activate)
        finally:
            other.doc.Close(True)
    finally:
        if a.session and not a.doc.FullFileName:
            a.doc.Close(True)
    a = Inventor()
    a.connect(False)
    try:
        a.new_document("part")
        s = a.start("XY")
        s.SketchCircles.AddByCenterRadius(a.point([15, 0]), 0.5)
        f = a.extrude(s, 18)
        body = f.SurfaceBodies.Item(1)
        probe(
            "pattern.mirror",
            lambda: a.execute("pattern", "mirror", {"plane": "YZ", "entities": [f]}),
        )
        plane = a.cd.WorkPlanes.AddByPlaneAndOffset(a.planes["XY"], "5 mm", False)
        probe(
            "split.face",
            lambda: a.execute("split", "face", {"target": body, "tool": plane}),
        )
        face = next(fc for fc in items(body.Faces) if fc.SurfaceType == 5891)
        probe(
            "thread.create",
            lambda: a.execute(
                "thread",
                "create",
                {
                    "face": face,
                    "internal": False,
                    "standard": "ISO Metric profile",
                    "designation": "M10x1.5",
                    "class": "6g",
                },
            ),
        )
    finally:
        if a.session and not a.doc.FullFileName:
            a.doc.Close(True)
    a = Inventor()
    a.connect(False)
    try:
        job = Design.model_validate_json((DATA / "examples/assembly.json").read_text())
        assert a.build(job)["state"] == "completed"
        probe(
            "occurrence.ground_to_parent",
            lambda: a.extension(
                "occurrence.ground_to_parent", occurrence="Base", grounded=True
            ),
        )

        def link():
            asm = a.assembly
            for source in ("Base", "Rotor"):
                part = asm.parts[source]
                occ = asm.cd.Occurrences.AddByComponentDefinition(
                    part.cd, asm.transform([60, 0, 0])
                )
                occ.Name = source + "2"
                occ.Grounded = source == "Base"
            asm.joint(
                dict(
                    first="Base2",
                    second="Rotor2",
                    name="Pivot2",
                    axis="Z",
                    point=[60, 0, 0],
                    kind="revolute",
                )
            )
            a.extension(
                "motion_link.create",
                first="Pivot",
                second="Pivot2",
                value_one=2,
                value_two=1,
                reverse=True,
                name="ratio",
            )
            a.extension("motion.set", joint="Pivot", value=30)
            actual = a.extension("motion.get", joint="Pivot2")["value"]
            assert abs(actual + 15) < 0.001, actual

        probe("motion_link.create", link)
    finally:
        if a.session and not a.doc.FullFileName:
            a.doc.Close(True)
    print(out, sum(v == "ok" for v in results.values()), len(results), flush=True)
    return results


if __name__ == "__main__":
    run()
