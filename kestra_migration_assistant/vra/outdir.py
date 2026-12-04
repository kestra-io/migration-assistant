"""
The folder the tool writes its results to, and how every reader of an export skips it.

By default the results go to `<export folder>/kestra-assessment/`, inside the folder that is read, so
every walk over an export prunes that folder (and any other output folder `--out` names), and the tool
never reads its own output as input. Results an earlier version made, moved aside to start fresh
(`kestra-assessment-1.1.0-2026-11-02`), are its output too. A ZIP that holds a kestra-assessment/ folder (someone
zipped the results to share them, and left the ZIP in the export folder) is the tool's output too, wherever it
sits, and is skipped the same way.
"""
from __future__ import annotations

import os
import re

OUTPUT_DIRNAME = "kestra-assessment"
_SKIP: set[str] = set()


def _key(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def skip(path: str) -> None:
    """Never read `path` as part of an export (the output folder `--out` names)."""
    _SKIP.add(_key(path))


def is_output(name: str) -> bool:
    """The output folder's name, or the name of earlier results moved aside (kestra-assessment-1.1.0-2026-11-02)."""
    return name == OUTPUT_DIRNAME or name.startswith(OUTPUT_DIRNAME + "-")


def own_output_zip(path: str) -> bool:
    """A ZIP of the tool's output: one of its entries sits in a kestra-assessment/ folder (macOS's __MACOSX/ copies
    aside). Only the ZIP's directory is read, never an entry."""
    import zipfile
    if not path.lower().endswith(".zip") or not os.path.isfile(path) or os.path.islink(path):
        return False
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
    except (OSError, zipfile.BadZipFile, ValueError):
        return False
    for n in names:
        parts = n.replace("\\", "/").split("/")
        if parts[0] != "__MACOSX" and any(is_output(p) for p in parts[:-1]):
            return True
    return False


def skipped(dirpath: str, name: str) -> bool:
    """The tool's own output, never read as part of an export: the output folder (by name, or the one `--out`
    names) and a ZIP of it."""
    p = os.path.join(dirpath, name)
    return is_output(name) or _key(p) in _SKIP or own_output_zip(p)


def prune(dirpath: str, dirs: list[str]) -> None:
    """For os.walk: drop the output folders from `dirs`, in place."""
    dirs[:] = [d for d in dirs if not skipped(dirpath, d)]


# The footer of every page, the same since 1.0.0: "Kestra Migration Assistant for vRA 1.1.0 · model: ... · run on
# 2026-11-02 · ..."
_FOOTER = re.compile(r"Assistant for vRA (\S+) · model: .*? · run on (\d{4}-\d{2}-\d{2})")


def made_by(out: str) -> tuple[str, str] | None:
    """The version that made the results in the output folder `out`, and the day it made them, read from the
    footer of their brief. None when there is no brief, or no footer to read it from."""
    if not os.path.exists(os.path.join(out, "data", "3-brief", "brief.json")):
        return None
    for page in (os.path.join(out, "report", "BRIEF.md"), os.path.join(out, "index.html")):
        try:
            with open(page, encoding="utf-8") as f:
                m = _FOOTER.search(f.read())
        except (OSError, UnicodeDecodeError):
            continue
        if m:
            return m.group(1), m.group(2)
    return None


def aside(out: str, version: str, day: str) -> str:
    """Where the results in `out` go when a run starts fresh: next to it, named with the version that made them
    and the day (kestra-assessment-1.1.0-2026-11-02), a name no reader of the export opens."""
    base = os.path.join(os.path.dirname(os.path.abspath(out)), f"{OUTPUT_DIRNAME}-{version}-{day}")
    path, n = base, 2
    while os.path.exists(path):
        path, n = f"{base}-{n}", n + 1
    return path
