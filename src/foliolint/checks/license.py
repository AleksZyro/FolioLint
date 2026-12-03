from __future__ import annotations

from pathlib import Path

from foliolint.check_metadata import LICENSE
from foliolint.config import ShowcaseConfig
from foliolint.models import CheckResult
from foliolint.paths import ignored_path, regular_file


def check_license(path: Path, config: ShowcaseConfig) -> CheckResult:
    license_files = [
        child
        for child in path.iterdir()
        if child.name.upper() in {"LICENSE", "LICENCE", "COPYING"} and regular_file(child)
    ]
    available_files = [
        child for child in license_files if not ignored_path(child, path, config.ignore.paths)
    ]
    if license_files and not available_files:
        return CheckResult(
            category=LICENSE.category,
            status="ignored",
            message="License file ignored by path configuration.",
            points=0,
            max_points=0,
            details={"found": False, "ignored_paths": [file.name for file in license_files]},
            explanation="License check skipped because all detected license files are ignored.",
        )
    found = bool(available_files)
    if found:
        message = "License file found."
        explanation = "License gets 10/10 because LICENSE, LICENCE or COPYING exists."
    else:
        message = "No LICENSE, LICENCE or COPYING file found."
        explanation = "License gets 0/10 because no license file was found."
    return CheckResult(
        category=LICENSE.category,
        status="ok" if found else "warning",
        message=message,
        points=LICENSE.max_points if found else 0,
        max_points=LICENSE.max_points,
        details={"found": found},
        explanation=explanation,
        recommendations=[]
        if found
        else ["Add or document the license decision before sharing publicly."],
    )
