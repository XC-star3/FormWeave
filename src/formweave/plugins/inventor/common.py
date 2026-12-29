"""Typed COM boundary constants and unit helpers."""

from pathlib import Path

PART = 12290
ASSEMBLY = 12291
NEW, JOIN, CUT, INTERSECT = 20485, 20481, 20482, 20483
POS, NEG = 20993, 20994
UP_TO_DATE = 11778
FULL = 51713
OPERATIONS = {"new": NEW, "join": JOIN, "cut": CUT, "intersect": INTERSECT}
PLANES = {"XY": 3, "XZ": 2, "YZ": 1}
AXES = {"X": 1, "Y": 2, "Z": 3}


def expression(x, unit="mm"):
    return x if isinstance(x, str) else f"{x:.15g} {unit}".strip()


def xyz(obj, scale=10):
    return [v * scale for v in (obj.X, obj.Y, obj.Z)]


def items(group):
    return [group.Item(i + 1) for i in range(group.Count)]


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)
    return ok


def new_path(value, suffix):
    p = Path(value)
    if (
        not p.is_absolute()
        or p.suffix.lower() != suffix
        or p.exists()
        or not p.parent.is_dir()
    ):
        raise ValueError(
            f"Expected a new absolute {suffix} path in an existing directory"
        )
    return p
