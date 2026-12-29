"""Autodesk Inventor. All COM objects live in the target's single STA worker."""

from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from ..base import BASIC, Adapter, Session
from .advanced import OPERATIONS_EXTRA
from .common import (
    ASSEMBLY,
    AXES,
    FULL,
    NEG,
    OPERATIONS,
    PART,
    PLANES,
    POS,
    UP_TO_DATE,
    expression,
    items,
    new_path,
    require,
    xyz,
)
from .local import LOCAL
from .tools import EXTENSIONS


class Inventor(Adapter):
    name = "inventor"
    assembly = None
    operations = BASIC | set(
        """sketch_geometry.arc sketch_geometry.spline sketch_geometry.polygon
    constraints.parallel constraints.perpendicular constraints.tangent constraints.concentric
    constraints.equal constraints.midpoint constraints.symmetric constraints.collinear constraints.fixed
    dimensions.radius dimensions.angle construction.axis construction.point
    feature.loft feature.sweep modify.shell hole.blind hole.counterbore hole.countersink pattern.mirror""".split()
    )
    operations |= set(
        "component.create component.list component.instance component.rename occurrence.get occurrence.ground occurrence.position occurrence.ground_to_parent joint.create joint.list motion.get motion.set motion.limits interference.check".split()
    )
    extensions = {
        "features": {
            "access": "read",
            "description": "Native part feature health",
            "parameters": {},
        },
        "parameters": {
            "access": "read",
            "description": "User and model parameters, units and expressions",
            "parameters": {},
        },
        "save_part": {
            "access": "write",
            "description": "Save an unsaved Inventor part to a new path",
            "parameters": {"path": "absolute .ipt path"},
        },
        "mass_properties": {
            "access": "read",
            "description": "Native mass, volume, center of mass and material",
            "parameters": {},
        },
    }

    def __init__(self, app=None):
        self.app = None
        if app is not None:
            self.attach(app)

    def attach(self, app):
        import win32com.client as wc

        self.wc = wc
        self.app = wc.gencache.EnsureDispatch(app)
        self.tg = self.app.TransientGeometry
        self.to = self.app.TransientObjects

    def connect(self, launch):
        if self.app is not None:
            return
        if os.name != "nt":
            raise RuntimeError("Inventor requires Windows")
        try:
            import pythoncom
            import win32com.client as wc
        except ImportError as exc:
            raise RuntimeError("Install the inventor extra") from exc
        try:
            app = wc.Dispatch(
                pythoncom.GetActiveObject("Inventor.Application").QueryInterface(
                    pythoncom.IID_IDispatch
                )
            )
        except pythoncom.com_error:
            if not launch:
                raise RuntimeError("Inventor is not connected")
            app = wc.DispatchEx("Inventor.Application")
            if os.getenv("FORMWEAVE_INVENTOR_BACKGROUND") != "1":
                app.Visible = True
        self.attach(app)

    def status(self):
        self.connect(False)
        doc = self.app.ActiveDocument
        return {
            "version": self.app.SoftwareVersion.DisplayVersion,
            "active": doc.DisplayName if doc else None,
            "documents": self.app.Documents.Count,
        }

    def guard(self):
        current = self.app.ActiveDocument
        if (
            current is None
            or current.InternalName != self.doc.InternalName
            or current.FullFileName != self.doc.FullFileName
        ):
            raise RuntimeError("Inventor active document changed")
        if self.session.config and self.doc.ModelStateName != self.session.config:
            raise RuntimeError("Inventor model state changed")

    def bind(self, doc, job):
        self.doc = self.wc.CastTo(doc, "PartDocument")
        self.cd = self.doc.ComponentDefinition
        self.fs = self.cd.Features
        self.params = self.cd.Parameters.UserParameters
        self.sketches = {}
        self.points = {}
        self.origins = {}
        self.planes = {k: self.cd.WorkPlanes.Item(i) for k, i in PLANES.items()}
        self.axes = {k: self.cd.WorkAxes.Item(i) for k, i in AXES.items()}
        self.bindings = {}
        return Session(
            "iv:" + uuid4().hex,
            job,
            self.doc,
            getattr(self.doc, "ModelStateName", None),
        )

    def create(self, job):
        self.connect(True)
        if job.intent in ("hybrid", "assembly"):
            from .assembly import Assembly

            self.assembly = Assembly(self, job)
            self.doc = self.assembly.doc
            return self.assembly.session
        template = os.environ.get(
            "FORMWEAVE_INVENTOR_TEMPLATE"
        ) or self.app.FileManager.GetTemplateFile(PART)
        return self.bind(self.app.Documents.Add(PART, template, True), job)

    def import_file(self, path):

        path = Path(path)
        if (
            not path.is_absolute()
            or not path.is_file()
            or path.suffix.lower()
            not in (".ipt", ".iam", ".stp", ".step", ".igs", ".iges", ".sat")
        ):
            raise ValueError(
                "Select a local native part, assembly, STEP, SAT or IGES file"
            )
        self.connect(True)
        if path.suffix.lower() in (".ipt", ".iam"):
            doc = self.app.Documents.Open(str(path), True)
            require(
                Path(doc.FullFileName).resolve() == path.resolve(),
                "Different native file opened",
            )
        else:
            from .tools import FORMATS

            fmt = {
                ".step": "step",
                ".stp": "step",
                ".igs": "iges",
                ".iges": "iges",
                ".sat": "sat",
            }[path.suffix.lower()]
            translator = self.wc.CastTo(
                self.app.ApplicationAddIns.ItemById("{" + FORMATS[fmt] + "}"),
                "TranslatorAddIn",
            )
            medium = self.to.CreateDataMedium()
            medium.FileName = str(path)
            context = self.to.CreateTranslationContext()
            context.Type = 13059
            options = self.to.CreateNameValueMap()
            translator.HasOpenOptions(medium, context, options)
            doc = translator.Open(medium, context, options)
            require(doc is not None, "No imported document")
            if not doc.Views.Count:
                doc.Views.Add()
            doc.Activate()
        return self.register_document(doc)

    def register_document(self, doc):
        from ...ir import Design

        require(
            doc.DocumentType in (PART, ASSEMBLY), "Only parts and assemblies supported"
        )
        job = Design.model_construct(
            steps=[],
            parameters={},
            intent="assembly" if doc.DocumentType == ASSEMBLY else "part",
        )
        self.values = {}
        self.results = {}
        if doc.DocumentType == ASSEMBLY:
            from .assembly import Assembly

            self.assembly = Assembly(self, job, doc)
            self.doc = self.assembly.doc
            self.session = self.assembly.session
        else:
            self.session = self.bind(doc, job)
            for param in items(self.params):
                unit = param.Units
                if not param.DrivenBy.Count and unit in (
                    "mm",
                    "cm",
                    "in",
                    "deg",
                    "ul",
                    "",
                ):
                    scale = {
                        "mm": 10,
                        "cm": 1,
                        "in": 1 / 2.54,
                        "deg": 180 / 3.141592653589793,
                        "ul": 1,
                        "": 1,
                    }[unit]
                    unit = "" if unit == "ul" else unit
                    self.bindings[param.Name] = unit
                    job.parameters[param.Name] = {
                        "unit": unit,
                        "value": param.Value * scale,
                    }
        return self.inspect(self.session.doc)

    def attach_active(self, expected_name):
        self.connect(False)
        doc = self.app.ActiveDocument
        require(
            doc is not None and doc.DisplayName == expected_name,
            "Active Inventor document changed. Check cad_status.",
        )
        return self.register_document(doc)

    def new_document(self, kind):
        self.connect(True)
        typ = {"part": PART, "assembly": ASSEMBLY}[kind]
        return self.register_document(
            self.app.Documents.Add(typ, self.app.FileManager.GetTemplateFile(typ), True)
        )

    def reopen(self, path, job):
        path = Path(path)
        if (
            not path.is_absolute()
            or not path.is_file()
            or path.suffix.lower() not in (".ipt", ".iam")
        ):
            raise ValueError("Expected an existing absolute .ipt or .iam path")
        rows, report = self.preflight(job)
        if not report["valid"]:
            return {"state": "rejected", "preflight": report}
        self.connect(True)
        doc = self.app.Documents.Open(str(path), True)
        require(Path(doc.FullFileName).resolve() == path.resolve(), "Unexpected file")
        if doc.DocumentType == ASSEMBLY:
            from .assembly import Assembly

            self.assembly = Assembly(self, job, doc)
            self.doc = self.assembly.doc
            self.session = self.assembly.session
            self.values = report["parameters"]
            self.results = {}
            return self.inspect(self.session.doc)
        self.session = self.bind(doc, job)
        self.values = report["parameters"]
        self.results = {}
        for _, t, _, p in rows:
            if t == "parameters":
                self.params.Item(p["name"])
                self.bindings[p["name"]] = p["unit"]
        return self.inspect(self.session.doc)

    def update(self, doc, name, value):
        self.check(doc)
        if self.assembly:
            return super().update(doc, name, value)
        previous = self.session.job
        tx = self.app.TransactionManager.StartTransaction(self.doc, "FormWeave " + name)
        try:
            result = super().update(doc, name, value)
            require(result["healthy"], "Unhealthy model after update")
            tx_id = tx.Id
        except Exception:
            self.session.job = previous
            tx.Abort()
            self.values = self.preflight(previous)[1]["parameters"]
            raise
        tx.End()
        self.__dict__.setdefault("_transactions", {})[tx_id] = (
            previous,
            self.session.job,
        )
        return result

    def finish_build(self):
        require(self.doc.Update2(False), "Final Inventor rebuild failed")

    def change(self, name, value, unit):
        if self.assembly:
            require(
                self.assembly.managed, "Edit reopened assembly source parts explicitly"
            )
            return self.assembly.change(name, value, unit)
        param = self.params.Item(name)
        if param.DrivenBy.Count:
            raise ValueError("Parameter is now driven by another parameter")
        param.Expression = expression(value, unit)
        require(self.doc.Update2(False), "Inventor rebuild failed")

    def collection(self, objects, kind="Object"):
        c = getattr(self.to, "Create" + kind + "Collection")()
        for ob in objects:
            c.Add(ob)
        return c

    def point(self, xy):
        if not isinstance(xy, list):
            return xy
        return self.tg.CreatePoint2d(*(self.number(v) / 10 for v in xy))

    def start(self, plane, name=None):
        base = self.planes[plane] if isinstance(plane, str) else plane
        sk = self.cd.Sketches.Add(base, False)
        if name:
            sk.Name = name
        self.sketches[sk.Name] = sk
        self.points[sk.Name] = {}
        return sk

    def origin(self, sk):
        if sk.Name not in self.origins:
            self.origins[sk.Name] = self.wc.CastTo(
                sk.AddByProjectingEntity(self.cd.WorkPoints.Item(1)), "SketchPoint"
            )
            self.points[sk.Name][(0.0, 0.0)] = self.origins[sk.Name]
        return self.origins[sk.Name]

    def distance(self, sk, a, b, axis, pos, value, driving=True):
        dim = sk.DimensionConstraints.AddTwoPointDistance(
            a,
            b,
            {"x": 19201, "y": 19202, "aligned": 19203}[axis],
            self.point(pos),
            not driving,
        )
        if value is not None:
            dim.Parameter.Expression = expression(value)
        return dim

    def extrude(self, sk, depth, op="new", negative=False):
        return self.fs.ExtrudeFeatures.AddByDistanceExtent(
            sk.Profiles.AddForSolid(),
            expression(depth),
            NEG if negative else POS,
            OPERATIONS[op],
        )

    def hole(self, points, kind, p):
        group = self.fs.HoleFeatures
        placement = group.CreateSketchPlacementDefinition(self.collection(points))
        args = (placement, expression(p["diameter"]))
        direction = NEG if p.get("negative") else POS
        if kind == "blind":
            return group.AddDrilledByDistanceExtent(
                *args, expression(p["depth"]), direction, True
            )
        if kind == "counterbore" and "depth" in p:
            return group.AddCBoreByDistanceExtent(
                *args,
                expression(p["depth"]),
                direction,
                expression(p["outer"]),
                expression(p["recess"]),
                True,
            )
        if kind == "countersink" and "depth" in p:
            return group.AddCSinkByDistanceExtent(
                *args,
                expression(p["depth"]),
                direction,
                expression(p["outer"]),
                expression(p["angle"], "deg"),
                True,
            )
        if kind == "counterbore":
            return group.AddCBoreByThroughAllExtent(
                *args, direction, expression(p["outer"]), expression(p["recess"])
            )
        if kind == "countersink":
            return group.AddCSinkByThroughAllExtent(
                *args, direction, expression(p["outer"]), expression(p["angle"], "deg")
            )
        return group.AddDrilledByThroughAllExtent(*args, direction)

    def plate(self, p):
        L, W, T = (p[k] for k in ("length", "width", "thickness"))
        length_mm, w = self.number(L), self.number(W)
        sk = self.start("XY")
        o = self.origin(sk)
        sides = sk.SketchLines.AddAsTwoPointRectangle(o, self.point([length_mm, w]))
        corner = self.wc.CastTo(sides.Item(2), "SketchLine").EndSketchPoint
        self.distance(sk, o, corner, "x", [length_mm / 2, -5], L)
        self.distance(sk, o, corner, "y", [-5, w / 2], W)
        body = self.extrude(sk, T).SurfaceBodies.Item(1)
        if "hole_diameter" in p:
            plane = self.cd.WorkPlanes.AddByPlaneAndOffset(
                self.planes["XY"], expression(T), False
            )
            plane.Visible = False
            hs = self.start(plane)
            o = self.origin(hs)
            pts = []
            m = p["hole_margin"]
            margin = self.number(m)
            for right, top in [
                (False, False),
                (False, True),
                (True, False),
                (True, True),
            ]:
                x, y = (
                    length_mm - margin if right else margin,
                    w - margin if top else margin,
                )
                pt = hs.SketchPoints.Add(self.point([x, y]), True)
                for axis, far, size, pos in (
                    ("x", right, L, [x / 2, y + 2]),
                    ("y", top, W, [x + 2, y / 2]),
                ):
                    formula = expression(m)
                    if far:
                        formula = expression(size) + " - " + formula
                    self.distance(hs, o, pt, axis, pos, formula)
                pts.append(pt)
            self.hole(pts, "through", {"diameter": p["hole_diameter"]})
        if "corner_radius" in p:
            edges = self.select(
                {
                    "entity": "edge",
                    "body": body,
                    "filter": {"parallel_to": "Z"},
                    "expected_count": 4,
                }
            )
            self.fs.FilletFeatures.AddSimple(
                self.collection(edges, "Edge"), expression(p["corner_radius"])
            )
        return {"token": body}

    def select(self, sel):
        if isinstance(sel, list):
            return sel
        face = sel["entity"] == "face"
        pool = sel["body"].Faces if face else sel["body"].Edges
        q = sel.get("filter", {})
        if set(q) - {"geometry", "radius", "parallel_to", "normal"}:
            raise ValueError("Unknown geometry selector")
        if not face and "normal" in q or face and "parallel_to" in q:
            raise ValueError("Invalid filter for entity kind")
        found = []
        for item in items(pool):
            g = item.Geometry
            if "parallel_to" in q:
                if (
                    item.GeometryType != 5123
                    or abs(getattr(g.Direction, q["parallel_to"])) < 0.99999
                ):
                    continue
            if "geometry" in q:
                typ = {"circle": 5124, "line": 5123, "plane": 5890, "cylinder": 5891}[
                    q["geometry"].lower()
                ]
                if (item.SurfaceType if face else item.GeometryType) != typ:
                    continue
            if "radius" in q and abs(g.Radius * 10 - self.number(q["radius"])) > 0.0001:
                continue
            if "normal" in q:
                normal = xyz(g.Normal, -1 if item.IsParamReversed else 1)
                if sum(x * y for x, y in zip(normal, q["normal"])) < 0.99999:
                    continue
            found.append(item)
        require(
            len(found) == sel.get("expected_count", 1),
            f"Expected {sel.get('expected_count', 1)} selections, found {len(found)}",
        )
        return found

    def measure(self, body):
        box = body.PreciseRangeBox
        cylinders = []
        for face in items(body.Faces):
            if face.SurfaceType == 5891:
                g = face.Geometry
                cylinders.append(
                    {
                        "geometry": "Cylinder",
                        "axis": xyz(g.AxisVector, 1),
                        "radius_mm": g.Radius * 10,
                        "origin_mm": xyz(g.BasePoint),
                        "area_mm2": face.Evaluator.Area * 100,
                    }
                )
        return {
            "name": body.Name,
            "volume_mm3": body.Volume(0.0001) * 1000,
            "bounds_mm": [xyz(box.MinPoint), xyz(box.MaxPoint)],
            "cylinders": cylinders,
        }

    def read(self):
        if self.assembly:
            return self.assembly.read()
        features = self.extension("features")
        status = [s.ConstraintStatus for s in items(self.cd.Sketches)]
        return {
            "title": self.doc.DisplayName,
            "healthy": all(row["health"] == UP_TO_DATE for row in features)
            and not self.doc.RequiresUpdate
            and 51715 not in status,
            "fully_constrained": bool(status) and all(v == FULL for v in status),
            "sketch_status": status,
            "features": features,
            "bodies": [self.measure(b) for b in items(self.cd.SurfaceBodies)],
            "parameters_mm": {
                key: self.params.Item(key).Value * 10
                for key, u in self.bindings.items()
                if u in ("mm", "cm", "in")
            },
        }

    def extension(self, name, /, **params):
        from .local import LOCAL, handle
        from .tools import EXTENSIONS, dispatch

        if name == "mass_properties" and self.assembly:
            return dispatch(self, name, params)
        if name in LOCAL:
            return handle(self, name, params)
        if name in EXTENSIONS:
            return dispatch(self, name, params)
        if self.assembly:
            raise ValueError("This operation requires an Inventor part")
        if name == "features":
            return [{"name": f.Name, "health": f.HealthStatus} for f in items(self.fs)]
        if name == "parameters":
            return [
                {
                    "name": p.Name,
                    "expression": p.Expression,
                    "unit": p.Units,
                    "internal_value": p.Value,
                }
                for p in items(self.cd.Parameters)
            ]
        if name == "mass_properties":
            props = self.cd.MassProperties
            return {
                "mass_kg": props.Mass,
                "volume_mm3": props.Volume * 1000,
                "area_mm2": props.Area * 100,
                "center_mm": xyz(props.CenterOfMass),
                "material": self.doc.ActiveMaterial.DisplayName,
            }
        if name == "save_part":
            path = new_path(params["path"], ".ipt")
            require(not self.doc.FullFileName, "Only unsaved parts may be saved")
            self.guard()
            self.doc.SaveAs(str(path), False)
            require(path.exists(), "Save outcome unknown")
            return {"path": str(path)}
        raise ValueError("Unsupported Inventor operation")

    def execute(self, t, a, p):
        if self.assembly:
            return self.assembly.execute(t, a, p)
        if t == "parameters":
            self.bindings[p["name"]] = p["unit"]
            return self.params.AddByExpression(
                p["name"], expression(p["value"], p["unit"]), p["unit"] or 11265
            )
        if t == "plate":
            return self.plate(p)
        return self.operation(t, a, p)

    def sketch(self, value):
        return self.sketches[value] if isinstance(value, str) else value

    def geometry(self, sk, a, p):
        cache = self.points[sk.Name]

        def coord(xy):
            if not isinstance(xy, list):
                return xy
            key = tuple(self.number(v) for v in xy)
            if key == (0, 0):
                return self.origin(sk)
            return cache.get(key) or self.point(xy)

        if a == "point":
            entities = [sk.SketchPoints.Add(self.point(p["point"]), True)]
        elif a == "line":
            line = sk.SketchLines.AddByTwoPoints(coord(p["start"]), coord(p["end"]))
            entities = [line]
            if all(isinstance(p[k], list) for k in ("start", "end")):
                if p["start"][0] == p["end"][0]:
                    sk.GeometricConstraints.AddVertical(line)
                elif p["start"][1] == p["end"][1]:
                    sk.GeometricConstraints.AddHorizontal(line)
            for name, pt in [
                ("start", line.StartSketchPoint),
                ("end", line.EndSketchPoint),
            ]:
                if isinstance(p[name], list):
                    cache[tuple(self.number(v) for v in p[name])] = pt
        elif a == "slot":
            entities = items(
                sk.AddStraightSlotByCenterToCenter(
                    coord(p["start"]), coord(p["end"]), self.number(p["width"]) / 10
                )
            )
        elif a == "rectangle":
            entities = [
                self.wc.CastTo(ob, "SketchLine")
                for ob in items(
                    sk.SketchLines.AddAsTwoPointRectangle(
                        coord(p["start"]), coord(p["end"])
                    )
                )
            ]
        elif a == "circle":
            center = coord(p["center"])
            circle = sk.SketchCircles.AddByCenterRadius(
                center, self.number(p["radius"]) / 10
            )
            if hasattr(center, "Geometry"):
                sk.GeometricConstraints.AddCoincident(circle.CenterSketchPoint, center)
            entities = [circle]
        elif a == "arc":
            entities = [
                sk.SketchArcs.AddByThreePoints(
                    coord(p["start"]), self.point(p["through"]), coord(p["end"])
                )
            ]
        elif a == "spline":
            entities = [
                sk.SketchSplines.Add(self.collection([coord(v) for v in p["points"]]))
            ]
        elif a == "polygon":
            center = coord(p["center"])
            g = center.Geometry if hasattr(center, "Geometry") else center
            outer = self.tg.CreatePoint2d(g.X + self.number(p["radius"]) / 10, g.Y)
            entities = [
                self.wc.CastTo(x, "SketchLine")
                for x in items(
                    sk.SketchLines.AddAsPolygon(p["sides"], center, outer, True)
                )
            ]
        else:
            raise ValueError(a)
        out = []
        for ent in entities:
            if p.get("construction"):
                ent.Construction = True
            row = {"token": ent}
            for prop in ("StartSketchPoint", "EndSketchPoint", "CenterSketchPoint"):
                if hasattr(ent, prop):
                    row[prop[0].lower() + prop[1:]] = getattr(ent, prop)
            out.append(row)
        return {"entities": out}

    def dimension(self, sk, a, p):
        args = p["entities"]
        driven = not p.get("driving", True)
        if a == "distance":
            d = self.distance(
                sk,
                *args,
                p.get("orientation", "aligned"),
                p["text"],
                p.get("value"),
                not driven,
            )
        else:
            fn = {
                "angle": "AddTwoLineAngle",
                "radius": "AddRadius",
                "diameter": "AddDiameter",
            }[a]
            d = getattr(sk.DimensionConstraints, fn)(
                *args, self.point(p["text"]), driven
            )
            if "value" in p:
                d.Parameter.Expression = expression(
                    p["value"], "deg" if a == "angle" else "mm"
                )
        return {"name": d.Parameter.Name, "expression": d.Parameter.Expression}

    def construction(self, a, p):
        if a == "plane":
            base = (
                self.planes[p["plane"]] if isinstance(p["plane"], str) else p["plane"]
            )
            plane = self.cd.WorkPlanes.AddByPlaneAndOffset(
                base, expression(p["distance"]), False
            )
            plane.Visible = False
            return {"token": plane}

        def work(v):
            if not isinstance(v, list):
                return v
            return self.cd.WorkPoints.AddFixed(
                self.tg.CreatePoint(*(self.number(i) / 10 for i in v))
            )

        return {
            "token": work(p["point"])
            if a == "point"
            else self.cd.WorkAxes.AddByTwoPoints(work(p["start"]), work(p["end"]))
        }

    def constraint(self, sk, a, p):
        entities = p["entities"]
        group = sk.GeometricConstraints
        if a == "fixed":
            for e in entities:
                group.AddGround(e)
        else:
            method = {
                "equal": "EqualLength"
                if entities[0].Type == 83896064
                else "EqualRadius",
                "symmetric": "Symmetry",
                "midpoint": "Midpoint",
            }.get(a, a.title())
            getattr(group, "Add" + method)(*entities)
        return {"status": sk.ConstraintStatus}

    def pattern(self, a, p):
        features = self.collection(p["entities"])
        if a == "mirror":
            base = (
                self.planes[p["plane"]] if isinstance(p["plane"], str) else p["plane"]
            )
            return self.fs.MirrorFeatures.Add(features, base, False)
        axis = self.axes[p["axis"]]
        n = expression(p["count"], "")
        if a == "circular":
            return self.fs.CircularPatternFeatures.Add(
                features, axis, True, n, expression(p.get("angle", 360), "deg"), True
            )
        group = self.fs.RectangularPatternFeatures
        pattern = group.CreateDefinition(
            features, axis, True, n, expression(p["spacing"]), 33537
        )
        if "second_axis" in p:
            pattern.YDirectionEntity = self.axes[p["second_axis"]]
            pattern.NaturalYDirection = True
            pattern.YSpacing = expression(p["second_spacing"])
            pattern.YCount = int(self.number(p["second_count"]))
        f = group.AddByDefinition(pattern)
        if isinstance(p.get("second_count"), str):
            f.YCount.Expression = p["second_count"]
            require(self.doc.Update2(False), "Pattern rebuild failed")
        return f

    def operation(self, t, a, p):
        if t == "construction":
            return self.construction(a, p)
        if t == "sketch" and a == "create":
            sk = self.start(p.get("plane", "XY"), p.get("name"))
            return {"token": sk}
        if t in ("sketch", "sketch_geometry", "constraints", "dimensions"):
            sk = self.sketch(p["sketch"])
            if t == "sketch":
                return {"points": [{"token": self.origin(sk)}]}
            if t == "sketch_geometry":
                return self.geometry(sk, a, p)
            if t == "constraints":
                return self.constraint(sk, a, p)
            return self.dimension(sk, a, p)
        op = p.get("operation_type", "new")
        from .advanced import OPERATIONS_EXTRA, advanced

        if t + "." + a in OPERATIONS_EXTRA:
            f = advanced(self, t, a, p)
        elif t == "feature":
            if a == "extrude":
                f = self.extrude(
                    self.sketch(p["sketch"]),
                    p["distance"],
                    op,
                    p.get("negative", False),
                )
            elif a == "revolve":
                profile = self.sketch(p["sketch"]).Profiles.AddForSolid()
                axis = self.axes[p["axis"]] if isinstance(p["axis"], str) else p["axis"]
                if "angle" in p:
                    f = self.fs.RevolveFeatures.AddByAngle(
                        profile,
                        axis,
                        expression(p["angle"], "deg"),
                        POS,
                        OPERATIONS[op],
                    )
                else:
                    f = self.fs.RevolveFeatures.AddFull(profile, axis, OPERATIONS[op])
            elif a == "loft":
                sections = self.collection(
                    [
                        self.sketch(section["sketch"]).Profiles.AddForSolid()
                        for section in p["sections"]
                    ]
                )
                f = self.fs.LoftFeatures.Add(
                    self.fs.LoftFeatures.CreateLoftDefinition(sections, OPERATIONS[op])
                )
            elif a == "sweep":
                path = self.fs.CreatePath(p["path"])
                f = self.fs.SweepFeatures.AddUsingPath(
                    self.sketch(p["sketch"]).Profiles.AddForSolid(),
                    path,
                    OPERATIONS[op],
                )
            else:
                raise ValueError(a)
        elif t == "hole":
            if self.cd.SurfaceBodies.Count != 1:
                raise ValueError("A through-cut requires one unambiguous target body")
            if (
                p.get("participants")
                and p["participants"][0].Name != self.cd.SurfaceBodies.Item(1).Name
            ):
                raise ValueError("Unexpected participant body")
            f = self.hole(p["points"], a, p)
        elif t == "modify":
            selected = self.select(p["entities"])
            if a == "fillet":
                f = self.fs.FilletFeatures.AddSimple(
                    self.collection(selected, "Edge"), expression(p["radius"])
                )
            elif a == "chamfer":
                f = self.fs.ChamferFeatures.AddUsingDistance(
                    self.collection(selected, "Edge"), expression(p["distance"]), False
                )
            elif a == "shell":
                shells = self.fs.ShellFeatures
                f = shells.Add(
                    shells.CreateShellDefinition(
                        self.collection(selected, "Face"),
                        expression(p["thickness"]),
                        41217,
                    )
                )
            else:
                raise ValueError(a)
        elif t == "boolean":
            f = self.fs.CombineFeatures.Add(
                p["target"],
                self.collection(p["tools"]),
                OPERATIONS[a],
                p.get("keep", False),
            )
        elif t == "pattern":
            f = self.pattern(a, p)
        else:
            raise ValueError("Unsupported operation: " + t + "." + a)
        if p.get("name"):
            f.Name = p["name"]
        require(f.HealthStatus == UP_TO_DATE, f"{t}.{a} health {f.HealthStatus}")
        return {"token": f, "bodies": [{"token": b} for b in items(f.SurfaceBodies)]}

    def apply(self, doc, design):
        """Append a validated sequence to a registered part as one native transaction."""
        self.check(doc)
        if self.assembly or design.intent != "part":
            raise ValueError("Apply targets part documents only")
        from ...engineering.workflows import substitute

        rows, report = self.preflight(design)
        if not report["valid"]:
            return {"state": "rejected", "preflight": report}
        if set(design.parameters) & {p.Name for p in items(self.cd.Parameters)}:
            raise ValueError("Use cad_update for existing parameter names")
        captured = {
            k: dict(getattr(self, k))
            for k in ("values", "sketches", "points", "origins", "bindings", "results")
        }
        previous = self.session.job
        new_job = previous.model_copy(deep=True)
        new_job.parameters.update(design.parameters)
        new_job.steps.extend(design.steps)
        combined = self.preflight(new_job)[1]
        if not combined["valid"]:
            return {"state": "rejected", "preflight": combined}
        tx = self.app.TransactionManager.StartTransaction(self.doc, "FormWeave append")
        local = {}
        try:
            self.values.update(report["parameters"])
            for key, t, action, args in rows:
                self.guard()
                local[key] = self.execute(t, action, substitute(args, local))
            self.finish_build()
            self.session.job = new_job
            self.results.update(local)
            result = self.inspect(doc)
            require(result["healthy"], "Unhealthy feature after append")
        except Exception:
            tx.Abort()
            self.session.job = previous
            for k, v in captured.items():
                setattr(self, k, v)
            raise
        tx.End()
        return result

    def preflight(self, job):
        if not job.steps:
            from ...ir import parameters

            return [], {
                "valid": True,
                "parameters": {k: v for k, (v, _) in parameters(job).items()},
                "plates": {},
                "missing": [],
            }
        rows, report = super().preflight(job)
        for key, t, a, p in rows:
            reason = None
            if job.intent == "part" and t in {
                "component",
                "occurrence",
                "joint",
                "motion",
                "interference",
            }:
                reason = "Use hybrid or assembly intent"
            if (
                job.intent != "part"
                and t
                not in {
                    "parameters",
                    "component",
                    "occurrence",
                    "joint",
                    "motion",
                    "interference",
                }
                and "component" not in p
            ):
                reason = "Select an assembly component"
            if t == "thread" and p.get("modeled"):
                reason = "Inventor native thread is cosmetic"
            if t == "joint" and a == "create" and p["kind"] == "pin_slot":
                reason = "Pin-slot joint requires a custom mate assembly"
            if t == "transform" and p.get("destination"):
                reason = "Copy within the same part only"
            if (
                t == "feature"
                and a == "revolve"
                and isinstance(p["axis"], str)
                and not p["axis"].startswith("@")
                and p["axis"] not in AXES
            ):
                reason = "Unknown revolution axis"
            if t == "pattern" and "second_axis" in p and p["axis"] == p["second_axis"]:
                reason = "Specify distinct pattern axes"
            if t == "transform" and a == "move" and len(p["offset"]) != 3:
                reason = "Use a three-dimensional offset"
            if t == "feature" and p.get("index", 0) != 0:
                reason = "Only a single solid profile is supported"
            if (
                t == "pattern"
                and a != "mirror"
                and (p["axis"] not in AXES or p.get("second_axis", "X") not in AXES)
            ):
                reason = "Specify a principal pattern axis"
            if t == "modify" and isinstance(p["entities"], dict):
                if set(p["entities"].get("filter", {})) - {
                    "geometry",
                    "radius",
                    "parallel_to",
                    "normal",
                }:
                    reason = "Unsupported Inventor selector"
            if t == "hole" and "participants" in p and len(p["participants"]) > 1:
                reason = "One target body is supported for a native hole feature"
            if reason:
                report["missing"].append(
                    {"step": key, "operation": t + "." + a, "reason": reason}
                )
        report["valid"] = report["valid"] and not report["missing"]
        return rows, report


Inventor.operations |= OPERATIONS_EXTRA
Inventor.extensions.update(EXTENSIONS)
Inventor.extensions.update(LOCAL)
