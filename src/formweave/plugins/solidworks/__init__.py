"""SOLIDWORKS native feature adapter. Keep all calls on one STA thread."""

from __future__ import annotations

import math
import os
import re
from pathlib import Path
from uuid import uuid4

from ..base import Adapter, Session

LIB = "{83A33D31-27C5-11CE-BFD4-00400513BB57}"
PROGID = "SldWorks.Application"


def meters(value):
    return float(value) / 1000.0


def expression(value, unit="mm"):
    if isinstance(value, str):
        return re.sub(r"\b[A-Za-z_]\w*\b", lambda m: '"' + m[0] + '"', value)
    return (
        f"{value:.15g}"
        + {"in": "in", "mm": "mm", "cm": "cm", "deg": "deg", "": ""}[unit]
    )


def require(obj, what):
    if obj is None or obj is False:
        raise RuntimeError("SOLIDWORKS rejected " + what)
    return obj


def template(app, major):
    specified = os.environ.get(
        "FORMWEAVE_SW_TEMPLATE"
    ) or app.GetUserPreferenceStringValue(8)
    if specified:
        path = Path(specified)
        if path.is_file() and path.suffix.lower() == ".prtdot":
            return str(path)
        raise RuntimeError("Invalid SOLIDWORKS part template: " + str(path))
    folder = (
        Path(os.environ.get("ProgramData", "C:/ProgramData"))
        / "SOLIDWORKS"
        / f"SOLIDWORKS {major + 1992}"
        / "templates"
    )
    candidates = list(folder.glob("*.prtdot"))
    if len(candidates) == 1:
        return str(candidates[0])
    raise RuntimeError("Set FORMWEAVE_SW_TEMPLATE to a single .prtdot file")


class SolidWorks(Adapter):
    name = "solidworks"
    extensions = {
        "save_part": {
            "access": "write",
            "description": "Save new part to a new absolute .SLDPRT path. Never overwrite.",
            "parameters": {"path": "absolute .SLDPRT path"},
        },
        "configurations": {
            "access": "read",
            "description": "List native configuration names and active configuration",
            "parameters": {},
        },
        "equations": {
            "access": "read",
            "description": "Read global variables and dimension equations",
            "parameters": {},
        },
        "features": {
            "access": "read",
            "description": "Read the native feature tree and error codes",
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
        rev = app.RevisionNumber
        major = int((rev() if callable(rev) else rev).split(".")[0])
        self.lib = wc.gencache.EnsureModule(LIB, 0, major, 0, bForDemand=True)
        self.app = self.cast(app, "ISldWorks")
        self.major = major
        self.pid = self.app.GetProcessID()

    def cast(self, obj, interface):
        if obj is None:
            raise RuntimeError(f"Missing {interface}")
        cls = self.wc.gencache.GetClassForCLSID(self.lib.NamesToIIDMap[interface])
        return cls(obj._oleobj_)

    def connect(self, launch):
        if self.app is not None:
            return
        if os.name != "nt":
            raise RuntimeError("SOLIDWORKS desktop requires Windows")
        import importlib.util

        if importlib.util.find_spec("win32com") is None:
            raise RuntimeError("Install FormWeave with the solidworks extra")
        import pythoncom
        import win32com.client as wc

        try:
            app = wc.GetActiveObject(PROGID)
        except pythoncom.com_error:
            if not launch:
                raise RuntimeError("SOLIDWORKS is not connected to this session")
            app = wc.DispatchEx(PROGID)
            if os.getenv("FORMWEAVE_SW_BACKGROUND") != "1":
                app.Visible = True
        self.attach(app)

    def status(self):
        self.connect(False)
        doc = self.app.ActiveDoc
        return {
            "version": self.app.RevisionNumber(),
            "pid": self.pid,
            "active": self.cast(doc, "IModelDoc2").GetTitle() if doc else None,
        }

    def guard(self):
        active = self.app.ActiveDoc
        if (
            self.pid != self.app.GetProcessID()
            or active is None
            or self.app.IsSame(self.model, active) != 1
        ):
            raise RuntimeError("SOLIDWORKS active document changed")
        if (
            self.model.ConfigurationManager.ActiveConfiguration.Name
            != self.session.config
        ):
            raise RuntimeError("SOLIDWORKS active configuration changed")

    def create(self, job):
        self.connect(True)
        path = template(self.app, self.major)
        doc = require(self.app.NewDocument(path, 0, 0.0, 0.0), "new part")
        self.model = self.cast(doc, "IModelDoc2")
        if self.model.GetConfigurationCount() != 1:
            raise ValueError("Use a single-configuration part")
        self.part = self.cast(doc, "IPartDoc")
        self.fm = self.model.FeatureManager
        self.sm = self.model.SketchManager
        self.eq = self.model.GetEquationMgr()
        self.plane = dict(
            zip(
                ("XY", "XZ", "YZ"),
                [f for f in self.features() if f.GetTypeName2() == "RefPlane"][:3],
                strict=True,
            )
        )
        self.sketches = {}
        self.active = None
        self.tracked = []
        self.bindings = {}
        self.sketch_info = []
        return Session(
            "sw:" + str(self.pid) + ":" + uuid4().hex,
            job,
            self.model,
            self.model.ConfigurationManager.ActiveConfiguration.Name,
        )

    def reopen(self, path, job):
        """Register an explicitly named part using its original definition, without rebuilding it."""
        path = Path(path)
        if (
            not path.is_absolute()
            or not path.is_file()
            or path.suffix.lower() != ".sldprt"
        ):
            raise ValueError("Expected an existing absolute .SLDPRT path")
        rows, report = self.preflight(job)
        if not report["valid"]:
            return {"state": "rejected", "preflight": report}
        self.connect(True)
        doc, errors, warnings = self.app.OpenDoc6(str(path), 1, 1, "", 0, 0)
        if errors or doc is None:
            raise RuntimeError(f"OpenDoc6 failed: {errors}, warnings: {warnings}")
        self.model = self.cast(doc, "IModelDoc2")
        if (
            self.model.GetType() != 1
            or Path(self.model.GetPathName()).resolve() != path.resolve()
        ):
            raise RuntimeError("SOLIDWORKS returned a different part")
        if self.model.GetConfigurationCount() != 1:
            raise ValueError("Use a single-configuration part")
        self.part = self.cast(doc, "IPartDoc")
        self.eq = self.model.GetEquationMgr()
        self.active = None
        self.tracked = list(self.features())
        self.sketch_info = [
            self.cast(f.GetSpecificFeature2(), "ISketch")
            for f in self.tracked
            if f.GetTypeName2() == "ProfileFeature"
        ]
        self.results = {}
        self.bindings = {}
        for key, t, _, p in rows:
            if t == "parameters":
                self.index(p["name"])
                self.bindings[p["name"]] = p["unit"]
        self.values = report["parameters"]
        self.session = Session(
            "sw:" + str(self.pid) + ":" + uuid4().hex,
            job,
            self.model,
            self.model.ConfigurationManager.ActiveConfiguration.Name,
        )
        result = self.inspect(self.session.doc)
        result["open_warnings"] = warnings
        return result

    def features(self):
        obj = self.model.FirstFeature()
        while obj is not None:
            f = self.cast(obj, "IFeature")
            yield f
            obj = f.GetNextFeature()

    def add_equation(self, left, right):
        text = f'"{left}" = {right}'
        idx = self.eq.Add2(-1, text, True)
        if idx < 0:
            raise RuntimeError("Invalid equation " + text)
        return idx

    def change(self, name, value, unit):
        idx = self.index(name)
        old = self.eq.Equation(idx).split("=", 1)[1].strip()
        if '"' in old:
            raise ValueError("The native equation now depends on another parameter")
        self.eq.SetEquation(idx, f'"{name}" = {expression(value, unit)}')
        self.eq.EvaluateAll()
        require(self.model.EditRebuild3(), "parameter rebuild")

    def index(self, name):
        for i in range(self.eq.GetCount()):
            if self.eq.Equation(i).split("=")[0].strip() == '"' + name + '"':
                return i
        raise ValueError("Missing SOLIDWORKS equation " + name)

    def dim(self, items, axis, position, value=None, formula=None):
        old = self.app.GetUserPreferenceToggle(10)
        try:
            if old:
                self.app.SetUserPreferenceToggle(10, False)
            self.model.ClearSelection2(True)
            for j, pt in enumerate(items):
                require(pt.Select4(bool(j), None), "dimension selection")
            method = {
                "x": "AddHorizontalDimension2",
                "y": "AddVerticalDimension2",
                "diameter": "AddDiameterDimension2",
                "aligned": "AddDimension2",
            }[axis]
            display = require(getattr(self.model, method)(*position, 0.0), method)
            d = self.cast(display, "IDisplayDimension").GetDimension2(0)
            if formula is not None or isinstance(value, str):
                self.add_equation(d.GetNameForSelection(), formula or expression(value))
            elif value is not None:
                d.SystemValue = meters(value)
            return d.GetNameForSelection()
        finally:
            if old:
                self.app.SetUserPreferenceToggle(10, True)
            self.model.ClearSelection2(True)

    def feature_dim(self, feature, value, index=1, unit="mm"):
        if not isinstance(value, str):
            return
        label = f"D{index}@{feature.Name}"
        require(self.model.Parameter(label), "find " + label)
        self.add_equation(label, expression(value, unit))

    def start(self, plane="XY", name=None):
        self.finish()
        self.model.ClearSelection2(True)
        require(self.plane[plane].Select2(False, 0), "sketch plane")
        self.sm.InsertSketch(True)
        self.active = require(self.sm.ActiveSketch, "sketch start")
        self.active_name = name or "Sketch_" + uuid4().hex[:8]
        self.datum = None
        self.sketch_info.append(self.active)
        return self.active_name

    def finish(self):
        if self.active is None:
            return
        self.model.ClearSelection2(True)
        self.sm.InsertSketch(True)
        sketch = next(
            f
            for f in reversed(list(self.features()))
            if f.GetTypeName2() == "ProfileFeature"
        )
        sketch.Name = self.active_name
        self.sketches[self.active_name] = sketch
        self.active = None

    def origin(self):
        if self.datum is None:
            self.datum = self.sm.CreatePoint(0.0, 0.0, 0.0)
            self.datum = self.cast(self.datum, "ISketchPoint")
            if self.datum.Status != 3:
                self.constrain([self.datum], "sgFIXED")
        return self.datum

    def constrain(self, items, kind):
        self.model.ClearSelection2(True)
        for j, item in enumerate(items):
            require(item.Select4(bool(j), None), "constraint selection")
        self.model.SketchAddConstraints(kind)
        self.model.ClearSelection2(True)

    def circle(self, x, y, radius):
        old_add_to_db = self.sm.AddToDB
        self.sm.AddToDB = True
        try:
            raw = require(self.sm.CreateCircleByRadius(x, y, 0.0, radius), "circle")
        finally:
            self.sm.AddToDB = old_add_to_db
        arc = self.cast(raw, "ISketchArc")
        return self.cast(raw, "ISketchSegment"), self.cast(
            arc.GetCenterPoint2(), "ISketchPoint"
        )

    def rectangle(self, x, y, x2, y2):
        lines = self.sm.CreateCornerRectangle(x, y, 0.0, x2, y2, 0.0)
        require(lines, "rectangle")
        return [self.cast(el, "ISketchSegment") for el in lines]

    def remember(self, feature, name=None):
        f = self.cast(require(feature, name or "feature"), "IFeature")
        if name:
            f.Name = name
        self.tracked.append(f)
        self.model.ClearSelection2(True)
        return f

    def extrude(self, sketch, distance, op="new", negative=False, name=None):
        self.finish()
        require(self.sketches[sketch].Select2(False, 0), "extrusion profile")
        depth = meters(self.number(distance))
        args = (
            True,
            False,
            negative,
            0,
            0,
            depth,
            0.0,
            False,
            False,
            False,
            False,
            0.0,
            0.0,
            False,
            False,
            False,
            False,
        )
        if op == "cut":
            obj = self.fm.FeatureCut4(
                *(True, False, not negative, *args[3:]),
                False,
                True,
                True,
                False,
                False,
                False,
                0,
                0.0,
                False,
                False,
            )
        else:
            obj = self.fm.FeatureExtrusion3(
                *args, op == "join", True, True, 0, 0.0, False
            )
        f = self.remember(obj, name)
        self.feature_dim(f, distance)
        return f

    def through(self, sketch, name=None, reverse=True):
        self.finish()
        require(self.sketches[sketch].Select2(False, 0), "through-cut profile")
        obj = self.fm.FeatureCut4(
            True,
            False,
            reverse,
            1,
            0,
            0.01,
            0.0,
            False,
            False,
            False,
            False,
            0.0,
            0.0,
            False,
            False,
            False,
            False,
            False,
            True,
            True,
            False,
            False,
            False,
            0,
            0.0,
            False,
            False,
        )
        return self.remember(obj, name)

    def bodies(self):
        return [self.cast(b, "IBody2") for b in self.part.GetBodies2(0, False) or ()]

    def array(self, items):
        import pythoncom

        return self.wc.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, items)

    def select(self, items, mark=0, append=False):
        data = self.cast(
            self.model.SelectionManager, "ISelectionMgr"
        ).CreateSelectData()
        data.Mark = mark
        count = self.model.Extension.MultiSelect2(self.array(items), append, data)
        if count != len(items):
            raise RuntimeError(f"Expected {len(items)} selections, received {count}")

    def edge_list(self, body, axis):
        i = "XYZ".index(axis)
        for raw in body.GetEdges():
            edge = self.cast(raw, "IEdge")
            curve = self.cast(edge.GetCurve(), "ICurve")
            if curve.IsLine() and abs(curve.LineParams[3 + i]) > 0.999999:
                yield raw

    def finish_edges(self, edges, value, kind):
        self.model.ClearSelection2(True)
        self.select(edges)
        distance = meters(self.number(value))
        if kind == "fillet":
            obj = self.fm.FeatureFillet3(
                195,
                distance,
                0.0,
                0.0,
                0,
                0,
                0,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
            )
        else:
            obj = self.fm.InsertFeatureChamfer(
                4, 1, distance, math.pi / 4, 0.0, 0.0, 0.0, 0.0
            )
        f = self.remember(obj)
        self.feature_dim(f, value)
        return f

    def plate(self, p):
        width, height, depth = [p[k] for k in ("length", "width", "thickness")]
        L, W = [meters(self.number(x)) for x in (width, height)]
        sketch = self.start(name="FW_Base")
        self.rectangle(0.0, 0.0, L, W)
        pts = [self.cast(o, "ISketchPoint") for o in self.active.GetSketchPoints2()]
        start = min(pts, key=lambda q: q.X + q.Y)
        end = max(pts, key=lambda q: q.X + q.Y)
        self.dim([start, end], "x", (L / 2, -0.01), width)
        self.dim([start, end], "y", (-0.01, W / 2), height)
        self.extrude(sketch, depth, name="FW_Extrude")
        if "hole_diameter" in p:
            d, margin = p["hole_diameter"], p["hole_margin"]
            r = meters(self.number(d)) / 2
            offset = meters(self.number(margin))
            holes = self.start(name="FW_Holes")
            origin = self.origin()
            for right, top in [
                (False, False),
                (True, False),
                (False, True),
                (True, True),
            ]:
                x, y = L - offset if right else offset, W - offset if top else offset
                circle, center = self.circle(x, y, r)
                for axis, far, size, pt in [
                    ("x", right, width, (x / 2, y + 0.004)),
                    ("y", top, height, (x + 0.004, y / 2)),
                ]:
                    formula = expression(margin)
                    if far:
                        formula = expression(size) + " - " + formula
                    self.dim([origin, center], axis, pt, formula=formula)
                self.dim([circle], "diameter", (x + r * 2, y + r * 2), d)
            self.through(holes, "FW_ThroughHoles")
        if "corner_radius" in p:
            edges = list(self.edge_list(self.bodies()[0], "Z"))
            if len(edges) != 4:
                raise RuntimeError(f"Expected four vertical edges, got {len(edges)}")
            self.finish_edges(edges, p["corner_radius"], "fillet")
        return {"token": self.bodies()[0].Name}

    def execute(self, t, a, p):
        if t == "parameters":
            name = p["name"]
            self.bindings[name] = p["unit"]
            return self.add_equation(name, expression(p["value"], p["unit"]))
        if t == "plate":
            return self.plate(p)
        return self.operation(t, a, p)

    def measure(self, body):
        bounds = []
        for sign in (-1, 1):
            xyz = []
            for i in range(3):
                vec = [0.0, 0.0, 0.0]
                vec[i] = sign
                result = body.GetExtremePoint(*vec)
                require(result[0], "extreme point")
                xyz.append(result[i + 1] * 1000)
            bounds.append(xyz)
        cylinders = []
        for raw in body.GetFaces():
            face = self.cast(raw, "IFace2")
            s = self.cast(face.GetSurface(), "ISurface")
            if s.IsCylinder():
                c = s.CylinderParams
                cylinders.append(
                    dict(
                        geometry="Cylinder",
                        origin_mm=[v * 1000 for v in c[:3]],
                        axis=list(c[3:6]),
                        radius_mm=c[6] * 1000,
                        area_mm2=face.GetArea() * 1e6,
                    )
                )
        return dict(
            name=body.Name,
            bounds_mm=bounds,
            volume_mm3=body.GetMassProperties(1.0)[3] * 1e9,
            cylinders=cylinders,
        )

    def extension(self, name, **params):
        if name == "save_part":
            path = Path(params["path"])
            if (
                not path.is_absolute()
                or path.suffix.lower() != ".sldprt"
                or path.exists()
                or not path.parent.is_dir()
            ):
                raise ValueError(
                    "Specify a new absolute .SLDPRT path in an existing folder"
                )
            if self.model.GetPathName():
                raise ValueError("Only new unsaved parts may be saved")
            self.guard()
            ok, errors, warnings = self.model.Extension.SaveAs(
                str(path), 0, 1, None, 0, 0
            )
            if not ok or errors or not path.is_file():
                raise RuntimeError(f"Verify save outcome: {errors}, {warnings}")
            return {"path": str(path), "warnings": warnings}
        if name == "configurations":
            return {
                "active": self.session.config,
                "names": list(self.model.GetConfigurationNames()),
            }
        if name == "equations":
            return [self.eq.Equation(i) for i in range(self.eq.GetCount())]
        if name == "features":
            return [
                {
                    "name": f.Name,
                    "kind": f.GetTypeName2(),
                    "error": f.GetErrorCode2()[0],
                }
                for f in self.features()
            ]
        raise ValueError("Unsupported extension")

    def read(self):
        errors = [
            (f.Name, f.GetErrorCode2()[0]) for f in self.tracked if f.GetErrorCode2()[0]
        ]
        status = [s.GetConstrainedStatus() for s in self.sketch_info]
        return {
            "healthy": not errors
            and not any(i in (4, 5, 6) for i in status)
            and self.active is None,
            "configuration": self.session.config,
            "title": self.model.GetTitle(),
            "errors": errors,
            "sketch_status": status,
            "fully_constrained": bool(status) and all(x == 3 for x in status),
            "parameters_mm": {
                n: self.eq.Value(self.index(n))
                * {
                    0: 1,
                    1: 10,
                    2: 1000,
                    3: 25.4,
                    4: 304.8,
                    5: 304.8,
                    6: 1e-7,
                    7: 1e-6,
                    8: 1e-3,
                    9: 0.0254,
                    10: 0.0000254,
                }[self.model.GetUnits()[0]]
                for n, u in self.bindings.items()
                if u in ("mm", "cm", "in")
            },
            "bodies": [self.measure(b) for b in self.bodies()],
        }

    def axis(self, axis):
        planes = {"X": ("XY", "XZ"), "Y": ("XY", "YZ"), "Z": ("XZ", "YZ")}[axis]
        self.model.ClearSelection2(True)
        for j, key in enumerate(planes):
            require(self.plane[key].Select2(bool(j), 0), "axis datum")
        require(self.model.InsertAxis2(True), "reference axis")
        self.model.ClearSelection2(True)
        return next(
            f for f in reversed(list(self.features())) if f.GetTypeName2() == "RefAxis"
        )

    def revolve(self, p):
        self.finish()
        axis = self.axis(p["axis"])
        require(self.sketches[p["sketch"]].Select2(False, 0), "revolve profile")
        require(axis.Select2(True, 16), "rotation axis")
        angle = p.get("angle", 360)
        obj = self.fm.FeatureRevolve2(
            True,
            True,
            False,
            False,
            False,
            False,
            0,
            0,
            math.radians(self.number(angle)),
            0.0,
            False,
            False,
            0.0,
            0.0,
            0,
            0.0,
            0.0,
            False,
            True,
            True,
        )
        f = self.remember(obj, p.get("name"))
        self.feature_dim(f, angle, unit="deg")
        return f

    def pattern(self, a, p):
        axes = [self.axis(p["axis"])]
        if "second_axis" in p:
            axes.append(self.axis(p["second_axis"]))
        for j, axis in enumerate(axes):
            require(axis.Select2(bool(j), 1 << j), "pattern axis")
        for feature in p["entities"]:
            require(feature.Select2(True, 4), "seed feature")
        n = int(self.number(p["count"]))
        if a == "circular":
            theta = math.radians(self.number(p.get("angle", 360)))
            obj = self.fm.FeatureCircularPattern4(
                n, theta, False, "", False, True, False
            )
        else:
            n2 = int(self.number(p.get("second_count", 1)))

            def flipped(axis, key):
                coords = self.cast(
                    axis.GetSpecificFeature2(), "IRefAxis"
                ).GetRefAxisParams()
                i = "XYZ".index(key)
                return coords[i + 3] < coords[i]

            obj = self.fm.FeatureLinearPattern3(
                n,
                meters(self.number(p["spacing"])),
                n2,
                meters(self.number(p.get("second_spacing", 1))),
                flipped(axes[0], p["axis"]),
                len(axes) > 1 and flipped(axes[1], p["second_axis"]),
                "",
                "",
                False,
                False,
            )
        f = self.remember(obj, p.get("name"))
        for idx, field in enumerate(
            ("count", "angle")
            if a == "circular"
            else ("count", "second_count", "spacing", "second_spacing"),
            1,
        ):
            if field in p:
                self.feature_dim(f, p[field], idx)
        return f

    def coords(self, pt):
        if isinstance(pt, (list, tuple)):
            return tuple(meters(self.number(x)) for x in pt[:2])
        return pt.X, pt.Y

    def entity(self, segment):
        row = {"token": segment}
        if segment.GetType() == 0:
            line = self.cast(segment, "ISketchLine")
            for field, point in [
                ("startSketchPoint", line.GetStartPoint2()),
                ("endSketchPoint", line.GetEndPoint2()),
            ]:
                row[field] = self.cast(point, "ISketchPoint")
        return row

    def geometry(self, a, p):
        if a == "point":
            x, y = self.coords(p["point"])
            point = self.cast(self.sm.CreatePoint(x, y, 0.0), "ISketchPoint")
            return {"entities": [{"token": point}]}
        if a == "circle":
            x, y = self.coords(p["center"])
            seg, center = self.circle(x, y, meters(self.number(p["radius"])))
            if not isinstance(p["center"], list):
                self.constrain([p["center"], center], "sgCOINCIDENT")
            elif x == y == 0:
                self.constrain([center], "sgFIXED")
            seg.ConstructionGeometry = p.get("construction", False)
            return {"entities": [{"token": seg, "centerSketchPoint": center}]}
        x, y = self.coords(p["start"])
        u, v = self.coords(p["end"])
        if a == "rectangle":
            segments = self.rectangle(x, y, u, v)
        else:
            seg = require(self.sm.CreateLine(x, y, 0.0, u, v, 0.0), "line")
            seg = self.cast(seg, "ISketchSegment")
            seg.ConstructionGeometry = p.get("construction", False)
            segments = [seg]
        return {"entities": [self.entity(el) for el in segments]}

    def body(self, name):
        return next(b for b in self.bodies() if b.Name == name)

    def modify(self, a, p):
        sel = p["entities"]
        if not isinstance(sel, dict) or sel.get("entity") != "edge":
            raise ValueError("Expected edge selector")
        body = self.body(sel["body"])
        query = sel.get("filter", {})
        if "parallel_to" in query:
            edges = list(self.edge_list(body, query["parallel_to"]))
        else:
            edges = []
            for raw in body.GetEdges():
                curve = self.cast(self.cast(raw, "IEdge").GetCurve(), "ICurve")
                if not curve.IsCircle():
                    continue
                if "radius" in query and not math.isclose(
                    curve.CircleParams[6] * 1000,
                    self.number(query["radius"]),
                    abs_tol=1e-5,
                ):
                    continue
                edges.append(raw)
        if len(edges) != sel.get("expected_count", 1):
            raise ValueError(f"Edge selection mismatch: {len(edges)}")
        return self.finish_edges(edges, p["radius" if a == "fillet" else "distance"], a)

    def operation(self, t, a, p):
        if t == "construction":
            self.finish()
            require(self.plane[p["plane"]].Select2(False, 0), "offset reference plane")
            obj = self.fm.InsertRefPlane(
                8, meters(self.number(p["distance"])), 0, 0.0, 0, 0.0
            )
            require(obj, "offset plane")
            plane = next(
                f
                for f in reversed(list(self.features()))
                if f.GetTypeName2() == "RefPlane"
            )
            self.feature_dim(plane, p["distance"])
            self.plane[plane.Name] = plane
            return {"token": plane.Name}
        if t == "sketch" and a == "create":
            return {"token": self.start(p.get("plane", "XY"), p.get("name"))}
        if t in ("sketch", "sketch_geometry", "constraints", "dimensions") and (
            self.active is None or p["sketch"] != self.active_name
        ):
            raise ValueError("Expected the active sketch reference")
        if t == "sketch":
            return {"points": [{"token": self.origin()}]}
        if t == "sketch_geometry":
            return self.geometry(a, p)
        if t == "constraints":
            self.constrain(
                p["entities"],
                {
                    "vertical": "sgVERTICAL2D",
                    "horizontal": "sgHORIZONTAL2D",
                    "coincident": "sgCOINCIDENT",
                }[a],
            )
            return {}
        if t == "dimensions":
            axis = "diameter" if a == "diameter" else p.get("orientation", "aligned")
            return {
                "name": self.dim(
                    p["entities"], axis, self.coords(p["text"]), p.get("value")
                )
            }
        if t in ("feature", "hole") and (
            t == "hole" or p.get("operation_type") in ("cut", "join")
        ):
            available = self.bodies()
            if len(available) != 1 or p.get("participants", [available[0].Name]) != [
                available[0].Name
            ]:
                raise ValueError(
                    "Select a single matching body. Use boolean operations for multi-body parts."
                )
        if t == "feature":
            if a == "extrude":
                f = self.extrude(
                    p["sketch"],
                    p["distance"],
                    p.get("operation_type", "new"),
                    p.get("negative", False),
                    p.get("name"),
                )
            else:
                f = self.revolve(p)
        elif t == "hole":
            for point in p["points"]:
                x, y = self.coords(point)
                seg, center = self.circle(x, y, meters(self.number(p["diameter"])) / 2)
                self.constrain([point, center], "sgCOINCIDENT")
                self.dim([seg], "diameter", (x + 0.01, y + 0.01), p["diameter"])
            f = self.through(self.active_name, p.get("name"), reverse=False)
        elif t == "pattern":
            f = self.pattern(a, p)
        elif t == "modify":
            f = self.modify(a, p)
        elif t == "boolean":
            target = self.body(p["target"])
            tools = [self.body(x) for x in p["tools"]]
            code = {"join": 15903, "cut": 15902, "intersect": 15901}[a]
            primary = target if a == "cut" else None
            obj = self.fm.InsertCombineFeature(
                code, primary, self.array(tools if a == "cut" else [target, *tools])
            )
            f = self.remember(obj, p.get("name"))
        else:
            raise ValueError("Unsupported operation " + t + "." + a)
        # GetBodies2 ordering can change after any rebuild. Resolve the actual feature's bodies.
        names = {}
        for raw in f.GetFaces() or ():
            body = self.cast(self.cast(raw, "IFace2").GetBody(), "IBody2")
            names[body.Name] = None
        return {"token": f, "bodies": [{"token": name} for name in names]}

    def preflight(self, job):
        rows, report = super().preflight(job)
        # Check unsupported variants before opening a document.
        active = None
        bodies = 0
        if job.intent != "part":
            report["missing"].append(
                {
                    "step": "document",
                    "operation": job.intent,
                    "reason": "Only part documents are supported",
                }
            )
        for key, t, a, p in rows:
            reason = None
            if t == "plate" or (
                t == "feature" and p.get("operation_type", "new") == "new"
            ):
                bodies += 1
            elif t == "boolean":
                bodies -= len(p["tools"])
            if (
                t == "hole"
                or t == "feature"
                and p.get("operation_type") in ("cut", "join")
            ) and bodies != 1:
                reason = "Explicit Boolean features are required when multiple target bodies exist"
            if t == "feature" and a == "revolve" and p["axis"] not in ("X", "Y", "Z"):
                reason = "Unsupported revolve axis"
            if t == "sketch_geometry" and p.get("construction") and a == "rectangle":
                reason = "Construction rectangles are unsupported"
            if t == "dimensions" and p.get("orientation", "aligned") not in (
                "x",
                "y",
                "aligned",
            ):
                reason = "Unsupported dimension orientation"
            if t == "sketch" and a == "create":
                active = key
            if t == "feature":
                if p.get("index", 0) != 0 or p.get("operation_type", "new") not in (
                    ("new", "cut", "join") if a == "extrude" else ("new",)
                ):
                    reason = "Only a single profile and supported feature operations are available"
                active = None
            if t == "hole" and p.get("negative"):
                reason = "Reversed through holes are not supported"
            if (
                t == "pattern"
                and "second_axis" in p
                and (
                    p["second_axis"] == p["axis"]
                    or p["second_axis"] not in ("X", "Y", "Z")
                )
            ):
                reason = "Select two distinct principal axes"
            if t == "hole" and not active:
                reason = "A hole requires an active positions sketch"
            if t == "boolean" and p.get("keep"):
                reason = "SOLIDWORKS combine consumes tool bodies"
            if t == "modify":
                sel = p["entities"]
                if not isinstance(sel, dict) or sel.get("entity") != "edge":
                    reason = "Use a geometric edge selector"
                else:
                    q = sel.get("filter", {})
                    if not (
                        set(q) == {"parallel_to"}
                        and q["parallel_to"] in ("X", "Y", "Z")
                        or set(q) <= {"geometry", "radius"}
                        and q.get("geometry", "").lower() == "circle"
                    ):
                        reason = "Select straight edges by parallel_to, or circular edges by radius"
            if t == "dimensions" and not p.get("driving", True):
                reason = "Only driving dimensions supported"
            if t == "pattern" and p.get("axis") not in ("X", "Y", "Z"):
                reason = "Specify a principal axis"
            if reason:
                report["missing"].append(
                    {"step": key, "operation": t + "." + a, "reason": reason}
                )
        report["valid"] = report["valid"] and not report["missing"]
        return rows, report
