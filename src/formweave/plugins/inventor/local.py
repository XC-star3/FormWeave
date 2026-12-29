"""Local project, document, and translator workflows. Never pretend an IPJ is a Hub."""

import re
import shutil
from pathlib import Path

from .common import items, new_path, require
from .tools import spec

LOCAL = {
    "folders.get": spec("read", "Inspect a local directory", "path"),
    "folders.list": spec("read", "List child directories of a local path", "path"),
    "files.list": spec("read", "List CAD files at a local path", "path"),
    "files.search": spec(
        "read", "Find CAD files by name in a local directory", "path query"
    ),
    "projects.search": spec("read", "Filter known Inventor project names", "query"),
    "project_asset.new_folder": spec(
        "write", "Create a new folder under the supplied directory", "directory name"
    ),
    "project_asset.copy": spec(
        "write", "Copy a single local Inventor file to a new path", "path destination"
    ),
    "versions.list": spec(
        "read", "Read local OldVersions entries for the current file"
    ),
    "document.save": spec(
        "write",
        "Save the current named document only if its file identity matches",
        "expected_path",
    ),
    "save.save": spec(
        "write",
        "Save the current named document only if its file identity matches",
        "expected_path",
    ),
    "save.save_as": spec(
        "write", "Save a copy without changing the active file", "path"
    ),
    "project_asset.close_clean": spec("write", "Close a clean saved document"),
    "timeline_audit.group": spec(
        "write",
        "Group a contiguous range of 1-based part feature indices in the browser",
        "start end name",
    ),
    "inspect.licensing": spec(
        "read",
        "Report application version and actual access. Subscription details are unavailable.",
    ),
    "assembly_constraint.create": spec(
        "write",
        "Create a native planar mate or flush between two occurrences",
        "first second plane kind offset",
    ),
    "motion_link.create": spec(
        "write",
        "Couple two rotational joints via an Inventor angular parameter equation",
        "first second value_one value_two reverse name",
    ),
    "motion_link.list": spec("read", "Read managed angular parameter equations"),
    "rigid_group.create": spec(
        "write",
        "Create a rigid group of origin-aligned occurrences with three flush constraints per pair",
        "occurrences name",
    ),
    "rigid_group.list": spec(
        "read", "List named FormWeave groups of native constraints"
    ),
    "joint.update": spec("write", "Change the type of a native joint", "joint kind"),
}


def checked_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise ValueError("Expected absolute path")
    return path.resolve(strict=True)


def handle(owner, op, p):
    owner.guard()
    doc = owner.doc
    if op == "inspect.licensing":
        return {
            "version": owner.app.SoftwareVersion.DisplayVersion,
            "automation_connected": True,
            "subscription": "not exposed by this interface",
        }
    if op == "projects.search":
        return [
            x
            for x in owner.extension("projects.list")
            if p["query"].casefold() in x["name"].casefold()
        ]
    if op.startswith(("files.", "folders.")):
        root = checked_path(p["path"])
        if not root.is_dir():
            raise ValueError("Expected directory")
        if op == "folders.get":
            return {"path": str(root), "name": root.name}

        def eligible(path):
            if op == "folders.list":
                return path.is_dir()
            return (
                path.is_file()
                and path.suffix.lower()
                in {
                    ".ipt",
                    ".iam",
                    ".idw",
                    ".ipj",
                    ".dwg",
                    ".step",
                    ".stp",
                    ".sat",
                    ".igs",
                    ".iges",
                    ".stl",
                }
                and p.get("query", "").casefold() in path.name.casefold()
            )

        results = sorted(str(f) for f in root.iterdir() if eligible(f))
        return {"paths": results[:500], "truncated": len(results) > 500}
    if op == "project_asset.new_folder":
        name = p["name"]
        if (
            not isinstance(name, str)
            or not name.strip()
            or re.search(r'[\\/:*?"<>|]', name)
            or name in (".", "..")
        ):
            raise ValueError("Expected one folder name")
        folder = checked_path(p["directory"]) / name
        folder.mkdir()
        return {"path": str(folder)}
    if op == "project_asset.copy":
        src = checked_path(p["path"])
        if src.suffix.lower() not in {".ipt", ".iam", ".ipj", ".idw"}:
            raise ValueError("Expected native design file")
        target = new_path(p["destination"], src.suffix.lower())
        with src.open("rb") as i, target.open("xb") as out:
            shutil.copyfileobj(i, out)
        return {"path": str(target), "scope": "Single file, no reference rewrite"}
    if op == "versions.list":
        if not doc.FullFileName:
            return []
        base = Path(doc.FullFileName)
        folder = base.parent / "OldVersions"
        return [
            {"path": str(f), "bytes": f.stat().st_size}
            for f in sorted(folder.glob("*"))
            if f.is_file()
            and f.stem.startswith(base.stem + ".")
            and f.suffix == base.suffix
        ]
    if op in ("save.save", "document.save"):
        require(
            doc.FullFileName
            and checked_path(p["expected_path"]) == Path(doc.FullFileName).resolve(),
            "Expected current saved file",
        )
        doc.Save()
        return {"path": doc.FullFileName, "dirty": doc.Dirty}
    if op == "save.save_as":
        dest = new_path(p["path"], ".iam" if owner.assembly else ".ipt")
        require(not owner.assembly or doc.FullFileName, "Use save_assembly first")
        doc.SaveAs(str(dest), True)
        require(dest.exists(), "Save copy outcome unknown")
        return {"path": str(dest)}
    if op == "project_asset.close_clean":
        return owner.extension("close_saved")
    if op == "timeline_audit.group":
        require(
            not owner.assembly and 1 <= p["start"] <= p["end"] <= owner.fs.Count,
            "Invalid feature interval",
        )
        pane = doc.BrowserPanes.Item("PmDefault")
        nodes = owner.collection(
            [
                pane.GetBrowserNodeFromObject(owner.fs.Item(i))
                for i in range(p["start"], p["end"] + 1)
            ]
        )
        folder = pane.AddBrowserFolder(p["name"], nodes)
        return {"name": folder.Name}
    require(owner.assembly, "An active assembly is required")
    asm = owner.assembly
    if op == "joint.update":
        from .assembly import JOINTS

        joint = require(asm.find_joint(p["joint"]), "Unknown joint")
        definition = joint.Definition.Copy()
        definition.JointType = JOINTS[p["kind"]]
        joint.Definition = definition
        return {"kind": joint.Definition.JointType, "healthy": doc.Update2(False)}
    if op.startswith("motion_link."):
        links = owner.__dict__.setdefault("links", {})
        if op == "motion_link.list":
            return links
        if p["first"] == p["second"] or min(p["value_one"], p["value_two"]) <= 0:
            raise ValueError("Two independent joints and positive values required")
        joints = [
            require(asm.find_joint(p[k]), "Unknown joint") for k in ("first", "second")
        ]
        definitions = [j.Definition for j in joints]
        first, second = [definition.AngularPosition for definition in definitions]
        require(not second.DrivenBy.Count, "Output already driven")
        ratio = p["value_two"] / p["value_one"] * (-1 if p["reverse"] else 1)
        second.Expression = f"{first.Name} * ({ratio:.15g} ul)"
        require(doc.Update2(False), "Link rebuild failed")
        links[p["name"]] = dict(p, expression=second.Expression)
        return links[p["name"]]

    def constrain(first, second, plane, kind, offset):
        i = {"XY": 3, "XZ": 2, "YZ": 1}[plane]

        def proxy(name):
            occ = asm.occurrence(name)
            definition = owner.wc.CastTo(
                occ.Definition,
                "PartComponentDefinition"
                if occ.DefinitionDocumentType == 12290
                else "AssemblyComponentDefinition",
            )
            return occ.CreateGeometryProxy(definition.WorkPlanes.Item(i))

        method = {
            "mate": asm.cd.Constraints.AddMateConstraint,
            "flush": asm.cd.Constraints.AddFlushConstraint,
        }[kind]
        return method(proxy(first), proxy(second), float(offset) / 10)

    if op == "assembly_constraint.create":
        c = constrain(**p)
        return {"name": c.Name, "health": c.HealthStatus}
    if op == "rigid_group.list":
        return [
            c.Name for c in items(asm.cd.Constraints) if c.Name.startswith("FW-Rigid-")
        ]
    if op == "rigid_group.create":
        names = p["occurrences"]
        if not 2 <= len(set(names)) == len(names):
            raise ValueError("Use distinct occurrences")
        for name in names:
            mat = asm.occurrence(name).Transformation
            if any(
                abs(mat.Cell(i, j) - float(i == j)) > 1e-7
                for i in range(1, 4)
                for j in range(1, 4)
            ):
                raise ValueError("Only aligned axes supported")
        tx = owner.app.TransactionManager.StartTransaction(doc, "FormWeave rigid group")
        try:
            for idx, name in enumerate(names[1:], 1):
                offsets = [
                    y - x
                    for x, y in zip(
                        asm.info(asm.occurrence(names[0]))["offset_mm"],
                        asm.info(asm.occurrence(name))["offset_mm"],
                    )
                ]
                for plane, offset in zip(("YZ", "XZ", "XY"), offsets):
                    c = constrain(names[0], name, plane, "flush", offset)
                    c.Name = f"FW-Rigid-{p['name']}-{idx}-{plane}"
            require(doc.Update2(False), "Rigid constraint conflict")
        except Exception:
            tx.Abort()
            raise
        tx.End()
        return handle(owner, "rigid_group.list", {})
    raise ValueError("Unknown operation")
