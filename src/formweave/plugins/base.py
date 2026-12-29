import math
from dataclasses import dataclass

from formweave.engineering.catalog import OPS
from formweave.engineering.plate import verify_plate
from formweave.engineering.workflows import substitute
from formweave.ir import Design, compile_design

BASIC = frozenset(
    """parameters.set plate.create sketch.create sketch.describe sketch_geometry.line
sketch_geometry.point sketch_geometry.rectangle sketch_geometry.circle constraints.horizontal
constraints.vertical constraints.coincident dimensions.distance dimensions.diameter construction.plane
feature.extrude feature.revolve hole.through modify.fillet modify.chamfer pattern.circular
pattern.rectangular boolean.join boolean.cut boolean.intersect""".split()
)


@dataclass
class Session:
    doc: str
    job: Design
    handle: object = None
    config: str | None = None


class Adapter:
    operations = BASIC
    extensions = {}
    session = None

    def capabilities(self):
        return {
            "target": self.name,
            "protocol": "1.0",
            "operations": {
                op: OPS[op.split(".")[0]][op.split(".")[1]]
                for op in sorted(self.operations)
            },
            "extensions": self.extensions,
            "length_unit": "mm",
            "angle_unit": "deg",
        }

    def preflight(self, job):
        return compile_design(job, self.operations)

    def check(self, doc):
        if not doc or self.session is None or self.session.doc != doc:
            raise ValueError("Unknown document in this session")
        self.guard()

    def number(self, x):
        return self.values[x] if isinstance(x, str) else x

    def build(self, job, stop=None, progress=None):
        rows, report = self.preflight(job)
        if not report["valid"]:
            return {"state": "rejected", "preflight": report}
        if stop and stop.is_set():
            return {"state": "cancelled", "completed": []}
        self.values = report["parameters"]
        self.session = self.create(job)
        self.results = {}
        for key, t, a, p in rows:
            if stop and stop.is_set():
                return {
                    "state": "cancelled",
                    "completed": list(self.results),
                    "document_id": self.session.doc,
                }
            try:
                self.guard()
                args = substitute(p, self.results)
                self.results[key] = self.execute(t, a, args)
                if progress:
                    progress(key)
            except Exception as exc:
                return {
                    "state": "interrupted",
                    "step": key,
                    "completed": list(self.results),
                    "document_id": self.session.doc,
                    "error": str(exc),
                    "recovery": "Inspect before retrying. Writes may have occurred.",
                }
        try:
            self.guard()
            self.finish_build()
            return self.inspect(self.session.doc)
        except Exception as exc:
            return {
                "state": "interrupted",
                "step": "verification",
                "completed": list(self.results),
                "document_id": self.session.doc,
                "error": str(exc),
                "recovery": "Inspect the document before resuming. Do not replay.",
            }

    def finish_build(self):
        """Rebuild once after multi-step recipes if required by the native application."""

    def update(self, doc, name, value):
        self.check(doc)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("Expected a finite numeric value")
        job = self.session.job.model_copy(deep=True)
        if name not in job.parameters:
            raise ValueError("Unknown parameter")
        old = job.parameters[name]
        spec = old if isinstance(old, dict) else {"value": old, "unit": job.units}
        if isinstance(spec["value"], str):
            raise ValueError("Edit an independent parameter")
        job.parameters[name] = dict(spec, value=value)
        _, report = self.preflight(job)
        if not report["valid"]:
            raise ValueError("Update failed preflight")
        self.guard()
        try:
            self.change(name, value, spec.get("unit", job.units))
        except Exception as exc:
            raise RuntimeError(
                "Update outcome unknown. Inspect before retrying: " + str(exc)
            ) from exc
        self.values = report["parameters"]
        self.session.job = job
        return self.inspect(doc)

    def inspect(self, doc):
        self.check(doc)
        info = self.read()
        self.guard()
        _, report = self.preflight(self.session.job)
        info.update(target=self.name, document_id=doc, steps=list(self.results))
        if (
            len(report["plates"]) == 1
            and len(info["bodies"]) == 1
            and len(self.session.job.steps) == 1
        ):
            plan = next(iter(report["plates"].values()))
            body = info["bodies"][0]
            info["plate"] = verify_plate(plan, body, body["cylinders"])
        if self.session.job.review:
            from formweave.engineering.dfm import evaluate

            info["review"] = evaluate(self.session.job.review, info["parameters_mm"])
        info["state"] = (
            "completed"
            if info["healthy"] and info.get("plate", {}).get("matches", True)
            else "check_failed"
        )
        return info
