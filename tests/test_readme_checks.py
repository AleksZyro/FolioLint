from pathlib import Path

from typer.testing import CliRunner

from foliolint.checks import check_readme
from foliolint.cli import app
from foliolint.config import ShowcaseConfig


def test_readme_check_empty_project(tmp_path: Path) -> None:
    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.status == "warning"
    assert result.points == 0
    assert "README.md" in result.message


def test_readme_check_good_python_project(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        """
# Example

## About
This project demonstrates a local CLI workflow for portfolio review.

## Installation
Run pip install -e .

## Usage
Run python -m example or use the quick start command.

## Tests
Run pytest.

## Status
Prototype with known limitations.

## Demo
See docs/assets/screenshot.png.
""",
        encoding="utf-8",
    )

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.status == "ok"
    assert result.points == 25


def test_readme_check_detects_headings_and_code_blocks(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        """
# Example

## Overview
Small local tool.

## Installation
```bash
pip install -e .
```

## Quick Start
```bash
python -m example
```

## Tests
```bash
pytest
```

## Limitations
Prototype.

## Demo
![preview](docs/assets/screenshot.png)
""",
        encoding="utf-8",
    )

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.status == "ok"
    assert result.points == 25
    assert "heading 'installation'" in result.details["matches"]["setup"]
    assert "code command 'pytest'" in result.details["matches"]["tests"]
    assert "Matches:" in result.explanation


def test_readme_does_not_count_headings_or_keywords_inside_code_blocks(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "# Example\n\n```markdown\n## Installation\n## Usage\n## Tests\n```\n",
        encoding="utf-8",
    )

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["setup"] is False
    assert result.details["usage"] is False
    assert result.details["tests"] is False


def test_readme_recognizes_command_in_unclosed_code_block(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "# Example\n\n```sh\npython -m foliolint scan .\n", encoding="utf-8"
    )

    result = check_readme(tmp_path, ShowcaseConfig())

    assert "code command 'python -m'" in result.details["matches"]["usage"]


def test_cli_explain_shows_points(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# Example\n\nUsage: run pytest.\n", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(app, ["scan", str(tmp_path), "--explain"])

    assert result.exit_code == 0
    assert "Explanation" in result.stdout
    assert "README" in result.stdout


def test_readme_does_not_treat_generic_words_as_sections(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "A short project with the latest release and a testable example.",
        encoding="utf-8",
    )

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["usage"] is False
    assert result.details["tests"] is False
    assert result.details["screenshot_or_demo"] is False


def test_readme_detects_description_without_broad_length_fallback(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "This project provides a small local command line example.",
        encoding="utf-8",
    )

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["purpose"] is True


def test_german_setup_heading(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("## Voraussetzungen\n", encoding="utf-8")

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["matches"]["setup"] == ["heading 'voraussetzungen'"]


def test_german_usage_heading(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("## Bedienung\n", encoding="utf-8")

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["matches"]["usage"] == ["heading 'bedienung'"]


def test_german_tests_heading(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("## Qualitätssicherung\n", encoding="utf-8")

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["matches"]["tests"] == ["heading 'qualitätssicherung'"]


def test_german_limitations_heading(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("## Einschränkungen\n", encoding="utf-8")

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["matches"]["limitations"] == ["heading 'einschränkungen'"]


def test_virtualenv_command_is_setup_evidence_only(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "# Example\n\n```sh\npython -m venv .venv\n```\n", encoding="utf-8"
    )

    result = check_readme(tmp_path, ShowcaseConfig())

    assert result.details["setup"] is True
    assert result.details["usage"] is False
