"""Session-local background builds. Cancellation is cooperative at operation boundaries."""

import asyncio
from threading import Event, Lock
from uuid import uuid4


class Jobs:
    def __init__(self):
        self.records = {}
        self.work = {}
        self.lock = Lock()

    def start(self, runtime, target, design):
        task_id = uuid4().hex
        key = uuid4().hex
        stop = Event()
        with self.lock:
            if len(self.records) >= 100:
                old = next((k for k in self.records if k not in self.work), None)
                if old is None:
                    raise RuntimeError("Job queue full")
                self.records.pop(old)
            self.records[task_id] = {
                "task_id": task_id,
                "target": target,
                "state": "queued",
                "completed": [],
            }

        def progress(step):
            with self.lock:
                self.records[task_id]["state"] = "running"
                self.records[task_id]["completed"].append(step)

        async def run():
            try:
                result = await runtime.run(target, "build", design, stop, progress)
            except Exception as exc:
                result = {
                    "state": "interrupted",
                    "error": str(exc),
                    "recovery": "Inspect before resuming",
                }
            with self.lock:
                self.records[task_id].update(state=result["state"], result=result)
                self.work.pop(task_id, None)

        self.work[task_id] = (asyncio.create_task(run()), stop, key)
        return {"task_id": task_id, "takeover_token": key}

    def query(self, action, task_id=None, token=None):
        with self.lock:
            if action == "list":
                return {
                    "tasks": [
                        {k: r[k] for k in ("task_id", "state", "target")}
                        for r in self.records.values()
                    ]
                }
            if task_id not in self.records:
                raise ValueError("Unknown task in this session")
            row = self.records[task_id]
            if action in ("cancel", "takeover"):
                if task_id not in self.work:
                    raise ValueError("Task already finished")
                job, stop, key = self.work[task_id]
                if token != key:
                    raise ValueError("Supply the task control token")
                if action == "takeover":
                    new = uuid4().hex
                    self.work[task_id] = (job, stop, new)
                    return {"task_id": task_id, "takeover_token": new}
                stop.set()
            return {**row, "completed": list(row["completed"])}
