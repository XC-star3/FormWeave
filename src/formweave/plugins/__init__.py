"""Registered adapters are lazy. All COM objects stay on their owning STA."""

import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import local

from filelock import FileLock

from .fusion import Fusion
from .inventor import Inventor
from .solidworks import SolidWorks

REGISTRY = {cls.name: cls for cls in (Inventor, SolidWorks, Fusion)}
state = local()


def initialize():
    if sys.platform == "win32":
        import importlib.util

        if importlib.util.find_spec("pythoncom"):
            import pythoncom

            pythoncom.CoInitialize()
    state.adapters = {}
    state.docs = {}


class Runtime:
    def __init__(self):
        self.workers = {
            name: ThreadPoolExecutor(
                max_workers=1, initializer=initialize, thread_name_prefix=name
            )
            for name in REGISTRY
        }

    def invoke(self, target, method, *args):
        if target not in state.adapters:
            state.adapters[target] = REGISTRY[target]()
        adapter = state.adapters[target]
        if method == "status":
            try:
                return {"connected": True, **adapter.status()}
            except Exception as exc:
                return {"connected": False, "reason": str(exc)}
        lock = (
            Path.home()
            / (".fusion-design" if target == "fusion" else ".formweave")
            / (target + ".lock")
        )
        lock.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(str(lock), timeout=15):
            if method in (
                "build",
                "reopen",
                "import_file",
                "attach_active",
                "new_document",
            ):
                if adapter.session:
                    adapter = REGISTRY[target]()
                    if (
                        target in ("solidworks", "inventor")
                        and state.adapters[target].app is not None
                    ):
                        adapter.attach(state.adapters[target].app)
                result = getattr(adapter, method)(*args)
                if adapter.session:
                    state.docs[adapter.session.doc] = adapter
                    state.adapters[target] = adapter
                return result
            doc = args[0]
            if doc not in state.docs:
                raise ValueError("Unknown document for this target and session")
            adapter = state.docs[doc]
            if method == "apply" and target == "inventor":
                return adapter.apply(*args)
            if method == "activate" and target == "inventor":
                adapter.doc.Activate()
                return adapter.inspect(doc)
            if method == "extension":
                _, operation, params = args
                spec = adapter.extensions.get(operation)
                if spec is None or set(spec["parameters"]) != set(params):
                    raise ValueError(
                        "Check cad_capabilities for operation and parameters"
                    )
                adapter.check(doc)
                result = adapter.extension(operation, **params)
                if operation in ("close_saved", "project_asset.close_clean"):
                    state.docs.pop(doc, None)
                return result
            if method not in {"update", "inspect"}:
                raise ValueError("Unknown method")
            return getattr(adapter, method)(*args)

    async def run(self, target, method, *args):
        if target not in REGISTRY:
            raise ValueError("Unsupported target. Choose " + ", ".join(REGISTRY))
        return await asyncio.get_running_loop().run_in_executor(
            self.workers[target], self.invoke, target, method, *args
        )
