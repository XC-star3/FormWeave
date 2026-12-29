"""Additional Inventor modelling operations and local mesh handoff."""

from __future__ import annotations

from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .common import OPERATIONS, POS, expression, items, new_path, require

OPERATIONS_EXTRA = set(
    """constraints.smooth sketch_geometry.slot transform.copy transform.move transform.rotate
split.body split.face modify.thicken modify.draft thread.create feature.pipe""".split()
)


def advanced(owner, tool, action, p):
    fs = owner.fs
    if tool == "transform":
        body = p["body"]
        if action == "copy":
            if p.get("destination"):
                raise ValueError("Only local copies supported")
            shape = owner.app.TransientBRep.Copy(body)
            return fs.NonParametricBaseFeatures.Add(shape)
        definition = fs.MoveFeatures.CreateMoveDefinition(owner.collection([body]))
        if action == "move":
            definition.AddFreeDrag(*(expression(x) for x in p["offset"]))
        else:
            axis = owner.axes[p["axis"]] if isinstance(p["axis"], str) else p["axis"]
            definition.AddRotateAboutAxis(axis, True, expression(p["angle"], "deg"))
        return fs.MoveFeatures.Add(definition)
    if tool == "split":
        plane = p["tool"]
        if isinstance(plane, str):
            plane = owner.planes[plane]
        if action == "body":
            return fs.SplitFeatures.SplitBody(plane, p["target"])
        return fs.SplitFeatures.SplitFaces(plane, True, p["target"])
    if tool == "modify":
        faces = owner.collection(owner.select(p["entities"]), "Face")
        if action == "thicken":
            return fs.ThickenFeatures.Add(
                faces,
                expression(p["thickness"]),
                POS,
                OPERATIONS[p.get("operation_type", "new")],
                False,
            )
        plane = p["plane"]
        if isinstance(plane, str):
            plane = owner.planes[plane]
        definition = fs.FaceDraftFeatures.CreateFaceDraftDefinition()
        definition.SetFixedPlane(faces, plane, expression(p["angle"], "deg"))
        return fs.FaceDraftFeatures.Add(definition)
    if tool == "thread":
        if p.get("modeled"):
            raise ValueError("The native thread annotation is cosmetic")
        face = p["face"]
        if isinstance(face, dict):
            face = owner.select(face)[0]
        edges = [e for e in items(face.Edges) if e.GeometryType == 5124]
        require(edges, "No cylindrical thread boundary")
        info = fs.ThreadFeatures.CreateStandardThreadInfo(
            p["internal"],
            p.get("right_handed", True),
            p["standard"],
            p["designation"],
            p["class"],
        )
        return fs.ThreadFeatures.Add(face, edges[0], info, False, True)
    if tool == "feature" and action == "pipe":
        path = p["path"]
        if isinstance(path, list):
            if len(path) < 2:
                raise ValueError("A pipe requires two path points")
            sketch = owner.cd.Sketches3D.Add()
            previous = None
            for first, second in zip(path, path[1:]):

                def point(v):
                    return owner.tg.CreatePoint(*(owner.number(i) / 10 for i in v))

                segment = sketch.SketchLines3D.AddByTwoPoints(
                    previous or point(first), point(second), False
                )
                if previous is None:
                    start = segment
                previous = segment.EndSketchPoint
            path = start
        plane = owner.cd.WorkPlanes.AddByNormalToCurve(
            path, path.StartSketchPoint, False
        )
        plane.Visible = False
        sketch = owner.cd.Sketches.Add(plane, False)
        center = sketch.ModelToSketchSpace(
            getattr(path.StartSketchPoint, "Geometry3d", path.StartSketchPoint.Geometry)
        )
        circle = sketch.SketchCircles.AddByCenterRadius(
            center, owner.number(p["diameter"]) / 20
        )
        dim = sketch.DimensionConstraints.AddDiameter(
            circle, owner.tg.CreatePoint2d(center.X + 1, center.Y + 1)
        )
        dim.Parameter.Expression = expression(p["diameter"])
        return fs.SweepFeatures.AddUsingPath(
            sketch.Profiles.AddForSolid(),
            fs.CreatePath(path),
            OPERATIONS[p.get("operation_type", "new")],
        )
    raise ValueError("Unsupported native operation")


def write_3mf(bodies, path):
    """Mesh the B-rep in centimetres and emit a millimetre 3MF Core package."""
    path = new_path(path, ".3mf")
    model = ET.Element(
        "model",
        unit="millimeter",
        xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02",
    )
    resources = ET.SubElement(model, "resources")
    build = ET.SubElement(model, "build")
    counts = []
    for i, body in enumerate(bodies, 1):
        n, t, coordinates, _, indices = body.CalculateFacets(0.002)
        require(
            n > 0
            and t > 0
            and len(indices) == 3 * t
            and min(indices) >= 1
            and max(indices) <= n,
            "Invalid native tessellation",
        )
        obj = ET.SubElement(resources, "object", id=str(i), type="model")
        mesh = ET.SubElement(obj, "mesh")
        vertices = ET.SubElement(mesh, "vertices")
        triangles = ET.SubElement(mesh, "triangles")
        # Adjacent faces can carry duplicate corner vertices for different normals.
        welded = {}
        mapping = []
        for j in range(n):
            pos = tuple(round(x * 10, 8) for x in coordinates[j * 3 : j * 3 + 3])
            if pos not in welded:
                welded[pos] = len(welded)
                ET.SubElement(vertices, "vertex", **dict(zip("xyz", map(str, pos))))
            mapping.append(welded[pos])
        for j in range(t):
            ids = [mapping[k - 1] for k in indices[3 * j : 3 * j + 3]]
            if len(set(ids)) != 3:
                raise ValueError("Degenerate mesh face")
            ET.SubElement(
                triangles, "triangle", **dict(zip(("v1", "v2", "v3"), map(str, ids)))
            )
        ET.SubElement(build, "item", objectid=str(i))
        counts.append(t)
    require(counts, "No solid bodies")
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as package:
        package.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>',
        )
        package.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',
        )
        package.writestr(
            "3D/3dmodel.model",
            ET.tostring(model, encoding="utf-8", xml_declaration=True),
        )
    return {"path": str(path), "units": "mm", "triangles": counts}


def set_color(owner, body, rgb):
    if len(rgb) != 3 or any(type(n) is not int or not 0 <= n <= 255 for n in rgb):
        raise ValueError("Expected three integer RGB channels")
    asset = owner.doc.ActiveAppearance.Duplicate("FormWeave " + "-".join(map(str, rgb)))
    value = owner.wc.CastTo(asset.Item("generic_diffuse"), "ColorAssetValue")
    value.Value = owner.to.CreateColor(*rgb)
    body.Appearance = asset
    return {"name": body.Appearance.DisplayName, "rgb": rgb}


def history(owner, action):
    tm = owner.app.TransactionManager
    ids = owner.__dict__.setdefault("_transactions", {})
    if action == "list":
        return [
            {"id": i.Id, "name": i.DisplayName, "managed": i.Id in ids}
            for i in items(tm.CommittedTransactions)
        ]
    group = tm.CommittedTransactions if action == "undo" else tm.UndoneTransactions
    require(group.Count, "No transaction available")
    last = group.Item(group.Count)
    require(
        last.Id in ids and last.Document.InternalName == owner.doc.InternalName,
        "Refusing to change an unrelated edit",
    )
    before, after = ids[last.Id]
    owner.guard()
    if action == "undo":
        tm.UndoTransaction()
        owner.session.job = before
    else:
        tm.RedoTransaction()
        owner.session.job = after
    _, report = owner.preflight(owner.session.job)
    owner.values = report["parameters"]
    return owner.inspect(owner.session.doc)
