from pathlib import Path

from foliolint.checks.project_type import detect_project_type


def test_empty_pep621_scripts_keeps_python_profile(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project.scripts]\n", encoding="utf-8")

    assert detect_project_type(tmp_path) == ("python", ["pyproject.toml"])


def test_poetry_console_script_selects_cli_profile(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.poetry.scripts]\ndemo = "example:main"\n', encoding="utf-8"
    )

    assert detect_project_type(tmp_path) == (
        "python-cli",
        ["pyproject.toml", "pyproject.toml tool.poetry.scripts"],
    )
