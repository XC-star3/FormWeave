"""Independent native assembly documents, occurrence and joint operations."""

from __future__ import annotations

import math
from pathlib import Path
from uuid import uuid4

from ..base import Session
from .common import (
    ASSEMBLY,
    AXES,
    PART,
    UP_TO_DATE,
    expression,
    items,
    new_path,
    require,
    xyz,
)

JOINTS = {
    "rigid": 102401,
    "revolute": 102402,
    "slider": 102403,
    "cylindrical": 102404,
    "planar": 102405,
    "ball": 102406,
}


class Assembly:
    def __init__(self, owner, job, document=None):
        self.owner = owner
        self.app = owner.app
        self.doc = owner.wc.CastTo(
            document
            or self.app.Documents.Add(
                ASSEMBLY, self.app.FileManager.GetTemplateFile(ASSEMBLY), True
            ),
            "AssemblyDocument",
        )
        self.cd = self.doc.ComponentDefinition
        self.parts = {}
        self.session = Session(
            "iam:" + uuid4().hex, job, self.doc, self.doc.ModelStateName
        )
        self.params = self.cd.Parameters.UserParameters
        self.specs = {}
        self.managed = {}

    def transform(self, offset):
        mat = self.owner.tg.CreateMatrix()
        mat.SetTranslation(self.owner.tg.CreateVector(*(v / 10 for v in offset)))
        return mat

    def occurrence(self, name):
        return self.cd.Occurrences.ItemByName(name)

    def make(self, name, offset):
        from . import Inventor

        part = Inventor(self.app)
        doc = self.app.Documents.Add(
            PART, self.app.FileManager.GetTemplateFile(PART), False
        )
        part.session = part.bind(doc, self.session.job)
        part.values = self.owner.values
        part.results = {}
        part.doc.DisplayName = name
        part.doc.PropertySets.Item(
            "{32853F0F-3444-11D1-9E93-0060B03C1CA6}"
        ).ItemByPropId(5).Value = name
        for spec in self.specs.values():
            part.execute("parameters", "set", spec)
        occ = self.cd.Occurrences.AddByComponentDefinition(
            part.cd, self.transform(offset)
        )
        part.doc.ReleaseReference()
        occ.Name = name
        self.parts[name] = part
        self.managed[name] = part
        return {"path": occ.Name, "token": occ.Name}

    def insert(self, path, offset, grounded=False):
        path = Path(path)
        if (
            not path.is_absolute()
            or path.suffix.lower() not in (".ipt", ".iam")
            or not path.is_file()
        ):
            raise ValueError("Select an existing local IPT or IAM")
        if path == Path(self.doc.FullFileName):
            raise ValueError("Recursive assembly")
        occ = self.cd.Occurrences.Add(str(path), self.transform(offset))
        occ.Grounded = grounded
        return self.info(occ)

    def info(self, occ):
        mat = occ.Transformation
        return {
            "path": occ.Name,
            "grounded": occ.Grounded,
            "offset_mm": xyz(mat.Translation),
            "rotation": [[mat.Cell(i, j) for j in range(1, 4)] for i in range(1, 4)],
            "file": occ.Definition.Document.FullFileName,
        }

    def joint(self, p):
        axis = AXES[p.get("axis", "Z")] - 1
        point = p.get("point", [0.0, 0.0, 0.0])
        intents = []
        require(self.doc.Update2(False), "Update assembly before joint")
        for name in (p["first"], p["second"]):
            occ = self.occurrence(name)
            candidates = []
            for body in items(occ.SurfaceBodies):
                for edge in items(body.Edges):
                    if edge.GeometryType != 5124:
                        continue
                    g = edge.Geometry
                    if abs(xyz(g.Normal, 1)[axis]) < 0.99999:
                        continue
                    if math.dist(xyz(g.Center), point) < 1e-4:
                        candidates.append(edge)
            require(
                len(candidates) == 1,
                f"Expected one circular joint edge on {name}, got {len(candidates)}",
            )
            intents.append(self.cd.CreateGeometryIntent(candidates[0], 57860))
        definition = self.cd.Joints.CreateAssemblyJointDefinition(
            JOINTS[p["kind"]], *intents
        )
        result = self.cd.Joints.Add(definition)
        if p.get("name"):
            result.Name = p["name"]
        require(self.doc.Update2(False), "Joint rebuild failed")
        require(result.HealthStatus == UP_TO_DATE, "Joint is unhealthy")
        return {"name": result.Name, "token": result.Name}

    def find_joint(self, name):
        return next((j for j in items(self.cd.Joints) if j.Name == name), None)

    def motion(self, act, p):
        joint = require(self.find_joint(p["joint"]), "Unknown joint")
        angular = p.get("channel", "rotation") == "rotation"
        prefix = "AngularPosition" if angular else "LinearPosition"
        unit = "deg" if angular else "mm"
        factor = 180 / math.pi if angular else 10

        def read():
            definition = joint.Definition

            def limit(which):
                flag = "Has" + prefix + ("Limits" if angular else which + "Limit")
                if not getattr(definition, flag):
                    return None
                return getattr(definition, prefix + which + "Limit").Value * factor

            return {
                "joint": joint.Name,
                "unit": unit,
                "value": getattr(definition, prefix).Value * factor,
                "min": limit("Start"),
                "max": limit("End"),
            }

        if act == "set":
            state = read()
            value = p["value"]
            if (state["min"] is not None and value < state["min"]) or (
                state["max"] is not None and value > state["max"]
            ):
                raise ValueError("Motion outside limits")
            getattr(joint.Definition, prefix).Expression = expression(value, unit)
        elif act == "limits":
            if p["min"] >= p["max"]:
                raise ValueError("Expected minimum below maximum")
            definition = joint.Definition.Copy()
            for w, k in (("Start", "min"), ("End", "max")):
                setattr(
                    definition,
                    "Has" + prefix + ("Limits" if angular else w + "Limit"),
                    True,
                )
                setattr(definition, prefix + w + "Limit", expression(p[k], unit))
            joint.Definition = definition
        if act != "get":
            require(self.doc.Update2(False), "Motion rebuild failed")
        return read()

    def interference(self, names):
        if len(set(names)) != len(names) or len(names) < 2:
            raise ValueError("Select at least two different occurrences")
        results = self.cd.AnalyzeInterference(
            self.owner.collection([self.occurrence(n) for n in names])
        )
        return [
            {
                "first": i.OccurrenceOne.Name,
                "second": i.OccurrenceTwo.Name,
                "volume_mm3": i.Volume * 1000,
                "center_mm": xyz(i.Centroid),
            }
            for i in items(results)
        ]

    def execute(self, t, a, p):
        if t == "parameters":
            self.specs[p["name"]] = p
            self.params.AddByExpression(
                p["name"], expression(p["value"], p["unit"]), p["unit"] or 11265
            )
            return {"name": p["name"]}
        if t == "component":
            if a == "create":
                return self.make(p["name"], p.get("offset", [0, 0, 0]))
            if a == "list":
                return self.read()["occurrences"]
            if a == "instance":
                source = self.occurrence(p["source"])
                occ = self.cd.Occurrences.AddByComponentDefinition(
                    source.Definition, self.transform(p.get("offset", [0, 0, 0]))
                )
                return self.info(occ)
            if a == "rename":
                occ = self.occurrence(p["occurrence"])
                occ.Name = p["name"]
                if p["occurrence"] in self.parts:
                    self.parts[occ.Name] = self.parts.pop(p["occurrence"])
                return self.info(occ)
        if t == "occurrence":
            occ = self.occurrence(p["occurrence"])
            if a in ("ground", "ground_to_parent"):
                occ.Grounded = p["grounded"]
            if a == "position":
                mat = occ.Transformation
                mat.SetTranslation(
                    self.owner.tg.CreateVector(*(v / 10 for v in p["offset"])), False
                )
                occ.Transformation = mat
            return self.info(occ)
        if t == "joint" and a == "create":
            return self.joint(p)
        if t == "joint" and a == "list":
            return self.read()["joints"]
        if t == "motion":
            return self.motion(a, p)
        if t == "interference":
            return self.interference(p["occurrences"])
        if "component" not in p:
            raise ValueError("Specify a part occurrence as component")
        p = dict(p)
        part = self.parts[p.pop("component")]
        return part.execute(t, a, p)

    def change(self, name, value, unit):
        for part in self.managed.values():
            self.owner.guard()
            part.change(name, value, unit)
        self.params.Item(name).Expression = expression(value, unit)
        require(self.doc.Update2(False), "Assembly rebuild failed")

    def read(self):
        occs = [self.info(o) for o in items(self.cd.Occurrences)]
        joints = [
            {
                "name": j.Name,
                "kind": j.Definition.JointType,
                "health": j.HealthStatus,
                "first": j.OccurrenceOne.Name,
                "second": j.OccurrenceTwo.Name,
            }
            for j in items(self.cd.Joints)
        ]
        parts = {name: part.read() for name, part in self.managed.items()}
        return {
            "title": self.doc.DisplayName,
            "occurrences": occs,
            "joints": joints,
            "parts": parts,
            "healthy": not self.doc.RequiresUpdate
            and all(j["health"] == UP_TO_DATE for j in joints)
            and all(p["healthy"] for p in parts.values()),
            "bodies": [],
            "parameters_mm": {
                k: self.params.Item(k).Value * 10
                for k, s in self.specs.items()
                if s["unit"] in ("mm", "cm", "in")
            },
        }

    def save(self, path):
        path = new_path(path, ".iam")
        require(not self.doc.FullFileName, "Assembly already saved")
        destinations = [
            new_path(str(path.with_name(f"{path.stem}-{i:02}.ipt")), ".ipt")
            for i in range(1, len(self.managed) + 1)
        ]
        for part, dest in zip(self.managed.values(), destinations, strict=True):
            self.owner.guard()
            if not part.doc.FullFileName:
                part.doc.SaveAs(str(dest), False)
        self.owner.guard()
        self.doc.SaveAs(str(path), False)
        return {
            "path": str(path),
            "parts": [part.doc.FullFileName for part in self.managed.values()],
        }
