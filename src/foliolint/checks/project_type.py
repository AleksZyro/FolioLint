from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Sequence
from pathlib import Path

from foliolint.paths import directory, ignored_path, regular_file


def detect_project_type(
    path: Path, ignored_paths: Sequence[str] = ()
) -> tuple[str | None, list[str]]:
    """Return a simple project type and the files that support the detection."""
    evidence: list[str] = []
    package_path = path / "package.json"
    has_package = _available_file(path, package_path, ignored_paths)
    package = _read_package_json(package_path, path, ignored_paths) if has_package else {}
    if has_package:
        evidence.append("package.json")
    dependency_names = []
    for key in ("dependencies", "devDependencies"):
        dependencies = package.get(key)
        if isinstance(dependencies, (dict, list, str)):
            dependency_names.extend(name for name in dependencies if isinstance(name, str))

    vite_file = next(
        (file for file in path.glob("vite.config.*") if _available_file(path, file, ignored_paths)),
        None,
    )
    has_react = (
        any("react" in re.split(r"[/@._-]", name.lower()) for name in dependency_names)
        or any(_available_file(path, file, ignored_paths) for file in path.glob("*.jsx"))
        or (
            directory(path / "src")
            and not ignored_path(path / "src", path, ignored_paths)
            and any(
                _available_file(path, file, ignored_paths) for file in (path / "src").glob("*.jsx")
            )
        )
    )
    if vite_file:
        evidence.append(vite_file.name)
        return ("react" if has_react else "vite"), evidence
    if has_react:
        return "react", evidence
    if has_package:
        if package.get("bin"):
            evidence.append("package.json bin")
            return "node-cli", evidence
        scripts = package.get("scripts")
        if isinstance(scripts, dict) and scripts:
            evidence.append("package.json scripts")
        return "node", evidence
    pyproject_path = path / "pyproject.toml"
    if _available_file(path, pyproject_path, ignored_paths):
        evidence.append("pyproject.toml")
        pyproject = _read_pyproject(pyproject_path)
        project = pyproject.get("project", {})
        scripts = project.get("scripts") if isinstance(project, dict) else None
        if isinstance(scripts, dict) and any(
            isinstance(target, str) and target.strip() for target in scripts.values()
        ):
            evidence.append("pyproject.toml project.scripts")
            return "python-cli", evidence
        tools = pyproject.get("tool")
        poetry = tools.get("poetry") if isinstance(tools, dict) else None
        scripts = poetry.get("scripts") if isinstance(poetry, dict) else None
        if isinstance(scripts, dict) and any(
            isinstance(target, str) and target.strip() for target in scripts.values()
        ):
            evidence.append("pyproject.toml tool.poetry.scripts")
            return "python-cli", evidence
        return "python", evidence
    if _available_file(path, path / "requirements.txt", ignored_paths):
        evidence.append("requirements.txt")
        return "python", evidence
    src = path / "src"
    if directory(src) and not ignored_path(src, path, ignored_paths):
        for package_dir in src.glob("*"):
            if not package_dir.name.isidentifier() or not directory(package_dir):
                continue
            initializer = package_dir / "__init__.py"
            if _available_file(path, initializer, ignored_paths):
                evidence.append("src package (__init__.py)")
                return "python", evidence
    if any(_available_file(path, file, ignored_paths) for file in path.glob("*.html")):
        evidence.append("HTML entrypoint")
        return "static-web", evidence
    return None, evidence


def _available_file(root: Path, file: Path, ignored_paths: Sequence[str]) -> bool:
    return regular_file(file) and not ignored_path(file, root, ignored_paths)


def _read_package_json(
    path: Path, root: Path | None = None, ignored_paths: Sequence[str] = ()
) -> dict:
    if not _available_file(root or path.parent, path, ignored_paths):
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _read_pyproject(path: Path) -> dict[str, object]:
    try:
        with path.open("rb") as file:
            return tomllib.load(file)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return {}
