import json
from pathlib import Path

import pytest

from foliolint.checks.project_type import detect_project_type
from foliolint.scanner import scan_project


def _configure_ignored_paths(root: Path, *paths: str) -> None:
    values = ", ".join(json.dumps(path) for path in paths)
    (root / ".foliolint.toml").write_text(f"[ignore]\npaths = [{values}]\n", encoding="utf-8")


def _checks(root: Path) -> dict[str, object]:
    return {check.category: check for check in scan_project(root).checks}


def test_ignored_readme_skips_checks_that_only_read_the_readme(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "# Example\n\n## Setup\n\n```sh\nfoliolint scan .\n```\n\n"
        "## Demo\n\nhttps://example.vercel.app\n\n![Screenshot](screen.png)\n",
        encoding="utf-8",
    )
    _configure_ignored_paths(tmp_path, "README.md")

    checks = _checks(tmp_path)

    assert checks["README"].details["exists"] is True
    for category in ("README", "Demo"):
        assert checks[category].status == "ignored"
        assert checks[category].max_points == 0
    assert checks["Media"].details["readme_mentions_media"] is False


def test_ignored_directory_excludes_nested_test_and_secret_files(tmp_path: Path) -> None:
    tests_dir = tmp_path / "tests" / "unit"
    tests_dir.mkdir(parents=True)
    (tests_dir / "test_example.py").write_text("def test_example(): pass\n", encoding="utf-8")
    source = tmp_path / "src" / "private"
    source.mkdir(parents=True)
    (source / "settings.py").write_text("API_KEY = 'placeholder'\n", encoding="utf-8")
    _configure_ignored_paths(tmp_path, "tests", "src\\private")

    checks = _checks(tmp_path)

    assert checks["Tests"].details["tests_dir"] is False
    assert checks["Tests"].details["test_files"] == []
    assert checks["Secrets"].details["matches"] == []


def test_ignored_package_metadata_is_not_used_for_checks_or_project_type(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(
        '{"scripts":{"test":"vitest run"},"bin":{"tool":"cli.js"}}',
        encoding="utf-8",
    )
    _configure_ignored_paths(tmp_path, "package.json")

    checks = _checks(tmp_path)

    assert detect_project_type(tmp_path, ["package.json"]) == (None, [])
    assert checks["Tests"].details["package_json_test_script"] is False
    assert checks["Metadata"].details["package.json"] is False
    assert checks["Metadata"].details["project_type"] is None


@pytest.mark.parametrize(
    ("relative_path", "content", "project_type"),
    [
        ("pyproject.toml", "[project]\nname = 'demo'\n", "python"),
        ("requirements.txt", "flask\n", "python"),
        ("vite.config.js", "export default {}\n", "vite"),
        ("src/App.jsx", "export default function App() {}\n", "react"),
        ("index.html", "<main>demo</main>\n", "static-web"),
    ],
)
def test_ignored_project_type_evidence_is_not_detected(
    tmp_path: Path, relative_path: str, content: str, project_type: str
) -> None:
    marker = tmp_path / relative_path
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(content, encoding="utf-8")
    ignored = "src" if relative_path.startswith("src/") else relative_path

    assert detect_project_type(tmp_path)[0] == project_type
    assert detect_project_type(tmp_path, [ignored]) == (None, [])


def test_ignored_workflows_and_license_are_not_reported_as_evidence(tmp_path: Path) -> None:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("- run: pytest\n", encoding="utf-8")
    (tmp_path / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    _configure_ignored_paths(tmp_path, ".github", "LICENSE")

    checks = _checks(tmp_path)

    assert checks["Tests"].details["github_actions_files"] == []
    assert checks["Metadata"].details["workflow_files"] == []
    assert checks["License"].status == "ignored"
    assert checks["License"].max_points == 0
