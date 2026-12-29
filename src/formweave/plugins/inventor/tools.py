"""Discoverable Inventor operations. Local document scope, no arbitrary COM evaluation."""

from __future__ import annotations

import math
from pathlib import Path
from uuid import uuid4

from ...engineering import dfm, engineering
from ...engineering.catalog import validate
from ...engineering.workflows import ordered_parameters
from .common import items, new_path, require, xyz

VIEWS = {
    "front": 10764,
    "back": 10756,
    "top": 10754,
    "bottom": 10757,
    "left": 10758,
    "right": 10755,
    "iso": 10759,
}
FORMATS = {
    "step": "90AF7F40-0C01-11D5-8E83-0010B541CD80",
    "stl": "533E9A98-FC3B-11D4-8E7E-0010B541CD80",
    "iges": "90AF7F44-0C01-11D5-8E83-0010B541CD80",
    "sat": "89162634-02B6-11D5-8E80-0010B541CD80",
}


def spec(access, description, fields=""):
    return {
        "access": access,
        "description": description,
        "parameters": {n: "required" for n in fields.split()},
    }


READ = {
    "api_search.search": "query",
    "document.list": "",
    "document.info": "",
    "projects.list": "",
    "projects.get": "",
    "model_states": "",
    "inspect.summary": "",
    "inspect.bodies": "",
    "inspect.selection": "",
    "inspect.timeline": "",
    "validate.check": "",
    "analyze.summary": "",
    "design_intent.get": "",
    "design_audit.inspect": "",
    "timeline_audit.get": "",
    "parameters.list": "",
    "parameters.get": "name",
    "dependency_graph.inspect": "parameter",
    "dfm.inspect": "review",
    "sketch.list": "",
    "sketch.describe": "sketch",
    "sketch_solver.get": "sketch",
    "geometry.select": "body entity filter expected_count",
    "geometry.faces": "body",
    "geometry.edges": "body",
    "geometry.vertices": "body",
    "properties.get": "body",
    "measure.area": "body",
    "measure.volume": "body",
    "measure.length": "body edge",
    "measure.distance": "first second",
    "measure.angle": "first second",
    "appearance.libraries": "",
    "snapshot.take": "",
    "snapshot.get": "snapshot_id",
    "compare.diff": "before after",
    "compare.delta": "before",
    "assembly_overview.get": "",
    "component.list": "",
    "occurrence.get": "occurrence",
    "joint.list": "",
    "motion.get": "joint",
    "assembly_place.get": "occurrences",
    "assembly_place.clearance": "first second",
    "interference.check": "occurrences",
    "external_component.list": "",
    "bom.list": "",
    "component_audit.inspect": "plan",
    "edit_in_place.get": "",
    "plate.verify": "",
    "history.list": "",
    "files.get": "",
    "versions.get": "",
}
WRITE = {
    "history.undo": "",
    "history.redo": "",
    "appearance.color": "body rgb",
    "view.highlight": "entities",
    "export.3mf": "path",
    "modify.delete": "target confirm_name",
    "sketch_solver.constrain": "sketch kind entities",
    "projection.create": "sketch entities",
    "derive.create": "path scale",
    "view.fit": "",
    "capture.get": "path width height",
    "visual_review.capture": "directory views",
    "parameter_group.create": "values",
    "parameter_group.favorites": "names favorite",
    "repair.parameter": "name expected_expression value",
    "parameters.create": "name value unit",
    "save_assembly": "path",
    "motion.set": "joint value",
    "motion.limits": "joint min max",
    "motion_sweep.run": "joint values occurrences",
    "occurrence.ground": "occurrence grounded",
    "occurrence.ground_to_parent": "occurrence grounded",
    "occurrence.position": "occurrence offset",
    "component.rename": "occurrence name",
    "component.instance": "source offset",
    "assembly_place.insert": "path offset",
    "external_component.insert": "path offset",
    "external_component.replace": "occurrence path",
    "external_component.update": "occurrence",
    "fastener.insert": "path offsets",
    "export.dxf": "path sketch",
    "appearance.material": "library name",
    "appearance.appearance": "library name",
    "joint.create": "first second axis kind name",
    "close_saved": "",
    "rebuild": "",
    "view.focus": "body",
}
EXTENSIONS = {
    **{k: spec("read", k, v) for k, v in READ.items()},
    **{k: spec("write", k, v) for k, v in WRITE.items()},
    **{"view." + k: spec("write", "Orient the current camera") for k in VIEWS},
    **{
        "export." + k: spec(
            "write", "Export the active design without overwriting a file", "path"
        )
        for k in FORMATS
    },
}


def export(owner, fmt, path):
    path = new_path(path, "." + fmt)
    addon = owner.app.ApplicationAddIns.ItemById("{" + FORMATS[fmt] + "}")
    addin = owner.wc.CastTo(addon, "TranslatorAddIn")
    if not addin.Activated:
        addin.Activate()
    ctx = owner.to.CreateTranslationContext()
    ctx.Type = 13059
    options = owner.to.CreateNameValueMap()
    addin.HasSaveCopyAsOptions(owner.doc, ctx, options)
    if fmt == "stl":
        options.SetValue("ExportUnits", 5)
    medium = owner.to.CreateDataMedium()
    medium.FileName = str(path)
    owner.guard()
    addin.SaveCopyAs(owner.doc, ctx, options, medium)
    require(path.is_file() and path.stat().st_size, "Export result unknown")
    return {"path": str(path), "bytes": path.stat().st_size}


def view(owner, orientation):
    v = owner.app.ActiveView
    c = v.Camera
    if orientation != "fit":
        c.ViewOrientationType = VIEWS[orientation]
    c.Fit()
    c.ApplyWithoutTransition()
    v.Update()
    return {"orientation": orientation}


def capture(owner, path, width, height):
    if not 64 <= width <= 4096 or not 64 <= height <= 4096:
        raise ValueError("Image dimensions must be in 64..4096")
    dest = new_path(path, ".png")
    owner.app.ActiveView.SaveAsBitmap(str(dest), int(width), int(height))
    require(dest.is_file(), "Capture failed")
    return {"path": str(dest), "bytes": dest.stat().st_size}


def geometry(owner, kind, body):
    pool = getattr(body, kind.title())
    rows = []
    for i, obj in enumerate(items(pool), 1):
        row = {"index": i}
        if kind == "faces":
            row.update(
                type=obj.SurfaceType,
                area_mm2=obj.Evaluator.Area * 100,
                point_mm=xyz(obj.PointOnFace),
            )
        elif kind == "vertices":
            row["point_mm"] = xyz(obj.Point)
        else:
            ev = obj.Evaluator
            row.update(
                type=obj.GeometryType,
                length_mm=ev.GetLengthAtParam(*ev.GetParamExtents()) * 10,
            )
        rows.append(row)
    return rows


def load_body(owner, key):
    if isinstance(key, int) and key > 0:
        return owner.cd.SurfaceBodies.Item(key)
    return require(
        next((b for b in items(owner.cd.SurfaceBodies) if b.Name == key), None),
        "Unknown body",
    )


def entity(owner, ref):
    if isinstance(ref, str):
        return load_body(owner, ref)
    body = load_body(owner, ref["body"])
    if "kind" not in ref:
        return body
    return getattr(
        body, {"face": "Faces", "edge": "Edges", "vertex": "Vertices"}[ref["kind"]]
    ).Item(ref["index"])


def assembly_call(owner, op, p):
    assembly = owner.assembly
    if not assembly:
        raise ValueError("Requires an assembly")
    t, a = op.split(".") if "." in op else (op, "")
    if op == "save_assembly":
        return assembly.save(p["path"])
    if op in ("assembly_place.insert", "external_component.insert"):
        return assembly.insert(p["path"], p["offset"])
    if op == "fastener.insert":
        if not 1 <= len(p["offsets"]) <= 32:
            raise ValueError("Use 1..32 offsets")
        return [assembly.insert(p["path"], offset) for offset in p["offsets"]]
    if op == "external_component.replace":
        path = Path(p["path"])
        if (
            not path.is_absolute()
            or not path.is_file()
            or path.suffix.lower() not in (".ipt", ".iam")
        ):
            raise ValueError("Expected local part or assembly")
        if p["occurrence"] in assembly.parts:
            raise ValueError("Cannot replace an internally managed component")
        occ = assembly.occurrence(p["occurrence"])
        occ.Replace(str(path), False)
        return assembly.info(occ)
    if op == "external_component.update":
        occ = assembly.occurrence(p["occurrence"])
        require(occ.Definition.Document.Update2(False), "Source update failed")
        return {"updated": assembly.doc.Update2(False)}
    if op == "assembly_place.get":
        return [assembly.info(assembly.occurrence(n)) for n in p["occurrences"]]
    if op == "assembly_place.clearance":
        res = owner.app.MeasureTools.GetMinimumDistance(
            assembly.occurrence(p["first"]), assembly.occurrence(p["second"])
        )
        return {"distance_mm": 10 * (res[0] if isinstance(res, tuple) else res)}
    if op == "motion_sweep.run":
        origin = assembly.motion("get", p)
        if not 1 <= len(p["values"]) <= 100:
            raise ValueError("Use 1..100 samples")
        engineering.check_limits(p["values"], origin["min"], origin["max"])
        rows = []
        names = p["occurrences"]
        require(
            2 <= len(names) == len(set(names)),
            "Select two or more distinct occurrences",
        )
        for name in names:
            assembly.occurrence(name)
        previous = origin["value"]
        for v in p["values"]:
            owner.guard()
            require(
                math.isclose(
                    assembly.motion("get", p)["value"], previous, abs_tol=1e-6
                ),
                "Joint moved externally. Inspect before resuming.",
            )
            actual = assembly.motion("set", dict(p, value=v))
            previous = actual["value"]
            rows.append(
                {
                    "position": actual,
                    "interference": assembly.interference(p["occurrences"]),
                }
            )
        owner.guard()
        require(
            math.isclose(assembly.motion("get", p)["value"], previous, abs_tol=1e-6),
            "Joint moved externally. Inspect before restoring.",
        )
        restored = assembly.motion("set", dict(p, value=origin["value"]))
        return {
            "samples": rows,
            "restored": math.isclose(restored["value"], origin["value"], abs_tol=1e-6),
        }
    if op in (
        "assembly_overview.get",
        "external_component.list",
        "bom.list",
        "component_audit.inspect",
    ):
        info = assembly.read()
        if op == "assembly_overview.get":
            return info
        if op == "external_component.list":
            return [row for row in info["occurrences"] if row["file"]]
        plan = engineering.plan(p["plan"]) if "plan" in p else None
        purchased = {
            row.get("part_number") or row["id"]
            for row in p.get("plan", {}).get("parts", [])
            if row["kind"] in ("buy", "fastener")
        }
        counts = {}
        paths = {}
        skipped = []

        def collect(occ, prefix):
            path = prefix + occ.Name
            if occ.Suppressed:
                skipped.append(path)
                return
            source = occ.Definition.Document
            code = (
                source.PropertySets.Item("{32853F0F-3444-11D1-9E93-0060B03C1CA6}")
                .ItemByPropId(5)
                .Value
                or source.DisplayName
            )
            if occ.SubOccurrences.Count and code not in purchased:
                for child in items(occ.SubOccurrences):
                    collect(child, path + "/")
            else:
                paths.setdefault(code, []).append(path)
                counts[code] = counts.get(code, 0) + 1

        for occ in items(assembly.cd.Occurrences):
            collect(occ, "")
        result = {
            "bom": counts,
            "paths": paths,
            "suppressed": skipped,
            "scope": "Leaf occurrences, stopping at declared purchase boundaries",
        }
        if plan:
            missing = sorted(
                {j["name"] for j in plan["joints"]}
                - {j["name"] for j in info["joints"]}
            )
            result.update(
                expected=plan["bom"],
                matched=plan["bom"] == counts and not missing and info["healthy"],
                healthy=info["healthy"],
                missing_joints=missing,
            )
            if "acceptance" in plan:
                from ...engineering import acceptance

                result["acceptance"] = acceptance.evaluate(
                    p["plan"].get("acceptance", []), bom_matched=result["matched"]
                )
        return result
    validate(t, a, p)
    return assembly.execute(t, a, p)


def dispatch(owner, op, p):
    owner.guard()
    doc = owner.doc
    if op == "api_search.search":
        query = p["query"].strip().casefold()
        if len(query) < 2:
            raise ValueError("Provide at least two characters")
        import pythoncom

        lib = pythoncom.LoadRegTypeLib(
            "{D98A091D-3A0F-4C3E-B36E-61F62068D488}", 1, 0, 0
        )
        hits = []
        for i in range(lib.GetTypeInfoCount()):
            cls = lib.GetDocumentation(i)[0]
            info = lib.GetTypeInfo(i)
            for j in range(info.GetTypeAttr().cFuncs):
                member = info.GetFuncDesc(j)
                names = info.GetNames(member.memid)
                if names and query in (cls + "." + names[0]).casefold():
                    hits.append(
                        {
                            "type": cls,
                            "member": names[0],
                            "arguments": list(names[1:]),
                            "description": info.GetDocumentation(member.memid)[1],
                        }
                    )
                    if len(hits) >= 40:
                        return {"matches": hits, "truncated": True}
        return {"matches": hits, "truncated": False}
    if op == "document.list":
        return [
            {"name": d.DisplayName, "path": d.FullFileName, "dirty": d.Dirty}
            for d in items(owner.app.Documents)
        ]
    if op in ("document.info", "files.get", "versions.get"):
        return {
            "name": doc.DisplayName,
            "path": doc.FullFileName,
            "dirty": doc.Dirty,
            "save_counter": doc.FileSaveCounter,
            "internal_name": doc.InternalName,
        }
    if op.startswith("projects."):
        mgr = owner.app.DesignProjectManager
        projects = (
            [mgr.ActiveDesignProject]
            if op == "projects.get"
            else items(mgr.DesignProjects)
        )
        return [
            {"name": x.Name, "file": x.FullFileName, "workspace": x.WorkspacePath}
            for x in projects
        ]
    if op == "edit_in_place.get":
        return {
            "active": owner.app.ActiveDocument.DisplayName,
            "editing": owner.app.ActiveEditDocument.DisplayName,
        }
    if op == "close_saved":
        require(
            doc.FullFileName and not doc.Dirty,
            "Only a saved unmodified document can be closed",
        )
        doc.Close(True)
        return {"closed": True}
    if op == "rebuild":
        return {"healthy": doc.Rebuild2(False)}
    if op in (
        "inspect.summary",
        "analyze.summary",
        "design_audit.inspect",
        "validate.check",
    ):
        return owner.read()
    if op == "inspect.selection":
        return [
            {"type": x.Type, "name": getattr(x, "Name", None)}
            for x in items(doc.SelectSet)
        ]
    if op == "design_intent.get":
        return {
            "intent": "assembly" if owner.assembly else "part",
            "model_state": doc.ModelStateName,
        }
    if op.startswith(("snapshot.", "compare.")):
        cache = owner.__dict__.setdefault("_snapshots", {})
        if op == "snapshot.take":
            key = uuid4().hex
            cache[key] = owner.read()
            if len(cache) > 32:
                cache.pop(next(iter(cache)))
            return {"snapshot_id": key}
        if op == "snapshot.get":
            return cache[p["snapshot_id"]]
        before = cache[p["before"]]
        after = cache[p["after"]] if "after" in p else owner.read()
        return {
            k: {"before": before.get(k), "after": after.get(k)}
            for k in before.keys() | after.keys()
            if before.get(k) != after.get(k)
        }
    if op.startswith("view.") and op.split(".")[1] in {*VIEWS, "fit"}:
        return view(owner, op.split(".")[1])
    if op == "capture.get":
        return capture(owner, **p)
    if op == "visual_review.capture":
        folder = Path(p["directory"])
        if (
            not folder.is_absolute()
            or not folder.is_dir()
            or not set(p["views"]) <= VIEWS.keys()
        ):
            raise ValueError("Invalid directory or view")
        previous = owner.app.ActiveView.Camera
        result = []
        try:
            for v in p["views"]:
                owner.guard()
                view(owner, v)
                result.append(capture(owner, folder / (v + ".png"), 1200, 900))
        finally:
            owner.guard()
            previous.ApplyWithoutTransition()
        return result
    if op == "export.3mf":
        from .advanced import write_3mf

        require(not owner.assembly, "Export each assembly component separately")
        return write_3mf(items(owner.cd.SurfaceBodies), p["path"])
    if op.startswith("export.") and op != "export.dxf":
        return export(owner, op.split(".")[1], p["path"])
    if op == "mass_properties":
        props = (owner.assembly.cd if owner.assembly else owner.cd).MassProperties
        return {
            "mass_kg": props.Mass,
            "volume_mm3": props.Volume * 1000,
            "area_mm2": props.Area * 100,
            "center_mm": xyz(props.CenterOfMass),
            "material": None if owner.assembly else doc.ActiveMaterial.DisplayName,
        }
    if op == "model_states":
        return [
            s.Name
            for s in items(
                (owner.assembly.cd if owner.assembly else owner.cd).ModelStates
            )
        ]
    if (
        op.startswith(
            (
                "assembly_",
                "joint.",
                "motion.",
                "component.",
                "component_audit.",
                "motion_sweep.",
                "occurrence.",
                "external_component.",
                "interference.",
                "bom.",
                "fastener.",
            )
        )
        or op == "save_assembly"
    ):
        return assembly_call(owner, op, p)
    if owner.assembly:
        raise ValueError("This operation requires an Inventor part")
    if op.startswith("history."):
        from .advanced import history

        return history(owner, op.split(".")[1])
    if op == "appearance.color":
        from .advanced import set_color

        return set_color(owner, load_body(owner, p["body"]), p["rgb"])
    if op == "geometry.select":
        body = load_body(owner, p["body"])
        require(p["entity"] in ("face", "edge"), "Select a face or an edge")
        selection = owner.select(dict(p, body=body))
        return [
            {"type": e.Type, "kind": p["entity"], "body": p["body"], "index": i}
            for i, e in enumerate(
                items(body.Faces if p["entity"] == "face" else body.Edges), 1
            )
            if any(e._oleobj_ == q._oleobj_ for q in selection)
        ]
    if op == "view.highlight":
        doc.SelectSet.Clear()
        for ref in p["entities"]:
            doc.SelectSet.Select(entity(owner, ref))
        return {"count": doc.SelectSet.Count}
    if op == "modify.delete":
        feat = owner.fs.Item(p["target"])
        require(feat.Name == p["confirm_name"], "Exact feature confirmation required")
        feat.Delete(True, False, True)
        return {"deleted": p["confirm_name"]}
    if op == "sketch_solver.constrain":
        sk = owner.cd.Sketches.Item(p["sketch"])
        validate(
            "sketch_solver",
            "constrain",
            dict(p, sketch=str(p["sketch"]), entities=list(map(str, p["entities"]))),
        )
        return owner.constraint(
            sk,
            p["kind"],
            {"entities": [sk.SketchEntities.Item(int(i)) for i in p["entities"]]},
        )
    if op == "projection.create":
        sk = owner.cd.Sketches.Item(p["sketch"])
        return {
            "projected": [
                sk.AddByProjectingEntity(entity(owner, ref)).Type
                for ref in p["entities"]
            ]
        }
    if op == "derive.create":
        path = Path(p["path"])
        if (
            not path.is_absolute()
            or not path.is_file()
            or path.suffix.lower() != ".ipt"
            or p["scale"] <= 0
        ):
            raise ValueError("Existing IPT and positive uniform scale required")
        collection = owner.cd.ReferenceComponents.DerivedPartComponents
        definition = collection.CreateUniformScaleDef(str(path))
        definition.ScaleFactor = p["scale"]
        definition.DeriveStyle = 80643
        derived = collection.Add(definition)
        return {"name": derived.Name, "health": derived.HealthStatus}
    if op == "view.focus":
        doc.SelectSet.Clear()
        doc.SelectSet.Select(load_body(owner, p["body"]))
        return view(owner, "fit")
    if op == "inspect.bodies":
        return owner.read()["bodies"]
    if op in ("features", "timeline_audit.get", "inspect.timeline", "history.list"):
        return [{"name": f.Name, "health": f.HealthStatus} for f in items(owner.fs)]
    if op == "plate.verify":
        return owner.inspect(owner.session.doc)["plate"]
    if op == "dfm.inspect":
        return dfm.evaluate(p["review"], owner.read()["parameters_mm"])
    if op == "appearance.libraries":
        return [x.DisplayName for x in items(owner.app.AssetLibraries)]
    if op in ("appearance.material", "appearance.appearance"):
        lib = owner.app.AssetLibraries.Item(p["library"])
        material = op == "appearance.material"
        asset = (lib.MaterialAssets if material else lib.AppearanceAssets).Item(
            p["name"]
        )
        local = asset.CopyTo(doc, False)
        if material:
            doc.ActiveMaterial = local
        else:
            doc.ActiveAppearance = local
        return {"name": local.DisplayName}
    if op in ("parameters.list", "parameters.get", "dependency_graph.inspect"):
        pars = owner.extension("parameters")
        if op == "parameters.list":
            return pars
        name = p.get("name", p.get("parameter"))
        par = owner.cd.Parameters.Item(name)
        if op == "parameters.get":
            return next(v for v in pars if v["name"] == name)
        return {
            "name": name,
            "dependents": [
                getattr(q, "Name", str(q.Type)) for q in items(par.Dependents)
            ],
            "drivers": [q.Name for q in items(par.DrivenBy)],
        }
    if op == "repair.parameter":
        par = owner.params.Item(p["name"])
        require(
            par.Expression == p["expected_expression"], "Expression no longer matches"
        )
        return owner.update(owner.session.doc, p["name"], p["value"])
    if op == "parameter_group.favorites":
        for name in p["names"]:
            owner.params.Item(name).IsKey = p["favorite"]
        return {"names": p["names"]}
    if op in ("parameter_group.create", "parameters.create"):
        specs = (
            p["values"]
            if op == "parameter_group.create"
            else {p["name"]: {"value": p["value"], "unit": p["unit"]}}
        )
        order = ordered_parameters(specs)
        if set(order) & {v.Name for v in items(owner.cd.Parameters)}:
            raise ValueError("Duplicate parameter")
        from ...ir import Design, parameters

        parameters(Design(parameters=specs, steps=[{}]))
        for k in order:
            spec = specs[k] if isinstance(specs[k], dict) else {"value": specs[k]}
            owner.execute(
                "parameters", "set", dict(spec, name=k, unit=spec.get("unit", "mm"))
            )
            owner.session.job.parameters[k] = spec
        return {"created": order}
    if op == "sketch.list":
        return [
            {"name": s.Name, "status": s.ConstraintStatus}
            for s in items(owner.cd.Sketches)
        ]
    if op in ("sketch.describe", "sketch_solver.get"):
        sk = owner.cd.Sketches.Item(p["sketch"])
        return {
            "name": sk.Name,
            "status": sk.ConstraintStatus,
            "entities": [
                {"type": e.Type, "status": e.ConstraintStatus}
                for e in items(sk.SketchEntities)
            ],
        }
    if op == "export.dxf":
        path = new_path(p["path"], ".dxf")
        owner.cd.Sketches.Item(p["sketch"]).DataIO.WriteDataToFile("DXF", str(path))
        require(path.is_file(), "DXF export failed")
        return {"path": str(path)}
    if op.startswith("geometry."):
        return geometry(owner, op.split(".")[1], load_body(owner, p["body"]))
    if op in ("measure.distance", "measure.angle"):
        args = [entity(owner, p[k]) for k in ("first", "second")]
        if op == "measure.angle":
            return {"angle_deg": math.degrees(owner.app.MeasureTools.GetAngle(*args))}
        val = owner.app.MeasureTools.GetMinimumDistance(*args)
        return {"distance_mm": 10 * (val[0] if isinstance(val, tuple) else val)}
    if op in ("properties.get", "measure.volume", "measure.area", "measure.length"):
        b = load_body(owner, p["body"])
        if op == "measure.length":
            return geometry(owner, "edges", b)[p["edge"] - 1]
        return dict(
            owner.measure(b),
            area_mm2=sum(f.Evaluator.Area * 100 for f in items(b.Faces)),
        )
    raise ValueError("Unknown Inventor action: " + op)
