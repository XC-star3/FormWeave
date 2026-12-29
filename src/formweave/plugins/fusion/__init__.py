"""Authenticated loopback client. No Autodesk SDK required in this process."""

import json
from pathlib import Path

import httpx

from ...engineering.plate import plan_plate
from ...engineering.workflows import parameter_units
from ..base import BASIC, Adapter, Session


class Fusion(Adapter):
    name = "fusion"
    operations = BASIC | {
        "modify.shell",
        "sketch_geometry.arc",
        "sketch_geometry.polygon",
        "constraints.parallel",
        "constraints.perpendicular",
        "constraints.equal",
        "constraints.tangent",
        "hole.blind",
        "component.create",
        "occurrence.ground",
        "joint.create",
        "motion.get",
    }
    extensions = {
        "timeline": {
            "access": "read",
            "description": "Inspect the first unhealthy timeline feature",
            "parameters": {},
        }
    }

    def __init__(self):
        self.home = Path.home() / ".fusion-design"
        self.http = httpx.Client(trust_env=False, timeout=httpx.Timeout(45, connect=1))

    def call(self, t, a, p, doc=None):
        path = self.home / "bridge.json"
        if not path.is_file():
            raise RuntimeError("Install and enable FusionDesignBridge")
        config = json.loads(path.read_text("utf-8-sig"))
        r = self.http.post(
            "http://127.0.0.1:%d/invoke" % int(config["port"]),
            headers={"Authorization": "Bearer " + config["secret"]},
            json={"tool": t, "action": a, "params": p, "document_id": doc},
        )
        r.raise_for_status()
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("error", "Unknown Bridge response"))
        return data["result"]

    def status(self):
        return self.call("status", "get", {})

    def guard(self):
        if self.status()["document_id"] != self.session.doc:
            raise RuntimeError("Fusion document changed")

    def create(self, job):
        status = self.status()
        rows, _ = self.preflight(job)
        missing = {t for _, t, a, p in rows if t != "plate"} - set(status["handlers"])
        if (
            missing
            or any(t == "plate" for _, t, _, _ in rows)
            and not status.get("plate_recipe")
        ):
            raise RuntimeError(
                f"Incompatible FusionDesignBridge: {missing} or missing plate recipe"
            )
        return Session(
            self.call("document", "new", {"intent": job.intent})["document_id"], job
        )

    def execute(self, t, a, p):
        if t == "plate":
            return self.call(
                "plate_recipe",
                "run",
                {"plate": p, "plan": plan_plate(p, self.values)},
                self.session.doc,
            )["body"]
        data = self.call(t, a, parameter_units(t, a, p), self.session.doc)
        if isinstance(data, dict) and data.get("health") == 2:
            raise RuntimeError(data.get("message", "Unhealthy feature"))
        return data

    def read(self):
        doc = self.session.doc
        result = self.call("validate", "check", {}, doc)
        bodies = self.call("inspect", "bodies", {}, doc)
        for body in bodies:
            faces = self.call("geometry", "faces", {"body": body["token"]}, doc)
            body["cylinders"] = [
                {k: v for k, v in f.items() if k != "token"}
                for f in faces
                if f["geometry"] == "Cylinder"
            ]
            body.pop("token", None)
        params = self.call("parameters", "list", {}, doc)
        return {
            "healthy": result["healthy"],
            "validation": result,
            "bodies": bodies,
            "parameters_mm": {
                p["name"]: 10 * p["internal_value"]
                for p in params
                if p["unit"] in {"mm", "cm", "in", "m"}
            },
        }

    def change(self, name, value, unit):
        self.execute("parameters", "update", dict(name=name, value=value, unit=unit))

    def extension(self, name):
        if name != "timeline":
            raise ValueError("Unsupported Fusion operation")
        return self.call("timeline_audit", "get", {}, self.session.doc)
