"""Classify scan entries and match configured paths without following links."""

import stat
from collections.abc import Iterable
from pathlib import Path


def entry_mode(path: Path) -> int:
    try:
        info = path.lstat()
    except OSError:
        return 0
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return 0
    return info.st_mode


def regular_file(path: Path) -> bool:
    return stat.S_ISREG(entry_mode(path))


def directory(path: Path) -> bool:
    return stat.S_ISDIR(entry_mode(path))


def ignored_path(path: Path, root: Path, ignored_paths: Iterable[str]) -> bool:
    """Return whether a project-relative path matches an ignored path or directory."""
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        return False

    for ignored in ignored_paths:
        normalized = ignored.strip("/\\").replace("\\", "/")
        if normalized and (relative == normalized or relative.startswith(f"{normalized}/")):
            return True
    return False
