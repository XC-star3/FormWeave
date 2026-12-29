"""Read only packaged material; filenames supplied by a client are never opened directly."""

import json
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
DATA = (
    PACKAGE / "data"
    if (PACKAGE / "data").is_dir()
    else PACKAGE.parents[1] / "skills/cad-design"
)
EXAMPLES = (
    PACKAGE / "examples"
    if (PACKAGE / "examples").is_dir()
    else PACKAGE.parents[1] / "examples"
)


def entries(target=None):
    for path in sorted(DATA.rglob("*")):
        if (
            path.suffix not in {".md", ".json"}
            or not path.is_file()
            or path.is_symlink()
        ):
            continue
        key = path.relative_to(DATA).as_posix()
        if key.startswith("plugins/") and key.split("/")[1] != target:
            continue
        yield key, path


def lookup(topic=None, target=None, query=""):
    index = dict(entries(target))
    if topic is not None:
        if topic not in index:
            raise ValueError("Unknown topic for selected plugin")
        content = index[topic].read_text("utf8")
        return {
            "topic": topic,
            "content": json.loads(content) if topic.endswith(".json") else content,
            "scope": target if topic.startswith("plugins/") else "shared",
        }
    result = []
    for key, path in index.items():
        content = path.read_text("utf8")
        if query.casefold() in (key + " " + content).casefold():
            result.append(
                {
                    "topic": key,
                    "title": next(
                        (s[2:] for s in content.splitlines() if s.startswith("# ")),
                        path.stem,
                    ),
                }
            )
    return {"topics": result}


def sample(name):
    files = {p.stem: p for p in EXAMPLES.glob("*.json")}
    if name not in files:
        raise ValueError(f"Available examples: {sorted(files)}")
    return json.loads(files[name].read_text("utf8"))
