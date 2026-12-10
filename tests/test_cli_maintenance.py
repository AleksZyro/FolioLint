import json

import pytest
from typer.testing import CliRunner

from foliolint.baseline import load_baseline
from foliolint.cli import app


@pytest.mark.parametrize("version", [0, 99, True, "2", None])
def test_rejects_unknown_baseline_schema_versions(tmp_path, version):
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema_version": version, "checks": []}), encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported FolioLint baseline schema"):
        load_baseline(path)


def test_accepts_legacy_baseline_without_schema_version(tmp_path):
    path = tmp_path / "baseline.json"
    path.write_text('{"checks": []}', encoding="utf-8")

    assert load_baseline(path) == {"checks": []}


@pytest.mark.parametrize(
    "checks",
    [[{}], [None], [{"category": " "}], [{"category": "README"}, {"category": "README"}]],
)
def test_rejects_invalid_and_duplicate_categories(tmp_path, checks):
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"checks": checks}), encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid or duplicate check category"):
        load_baseline(path)


@pytest.mark.parametrize("flag", ["--save-baseline", "--compare-baseline"])
def test_report_output_cannot_overwrite_a_baseline(tmp_path, flag):
    path = tmp_path / "baseline.json"
    original = '{"checks": []}'
    path.write_text(original, encoding="utf-8")
    result = CliRunner().invoke(
        app, ["scan", str(tmp_path), "--output", str(path), flag, str(path)]
    )
    assert result.exit_code == 2
    assert "different path" in result.stderr
    assert path.read_text(encoding="utf-8") == original


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_loads_utf8_baselines_with_or_without_byte_order_mark(tmp_path, encoding):
    path = tmp_path / "baseline.json"
    baseline = {"checks": [{"category": "Dokumentation"}]}
    path.write_text(json.dumps(baseline, ensure_ascii=False), encoding=encoding)

    assert load_baseline(path) == baseline


def test_incompatible_baseline_encoding_is_still_a_usage_error(tmp_path):
    path = tmp_path / "baseline.json"
    path.write_text('{"checks": []}', encoding="utf-16")

    with pytest.raises(ValueError, match="Could not read baseline"):
        load_baseline(path)


def test_github_summary_rejects_an_unrendered_baseline_comparison(tmp_path):
    path = tmp_path / "baseline.json"
    path.write_text('{"checks": []}', encoding="utf-8")
    result = CliRunner().invoke(
        app, ["scan", str(tmp_path), "--format", "github", "--compare-baseline", str(path)]
    )

    assert result.exit_code == 2
    assert "--compare-baseline is unavailable" in result.stderr
    assert result.stdout == ""


def test_report_output_cannot_overwrite_a_hardlinked_baseline(tmp_path):
    baseline = tmp_path / "baseline.json"
    output = tmp_path / "report.json"
    baseline.write_text('{"checks": []}', encoding="utf-8")
    try:
        output.hardlink_to(baseline)
    except OSError:
        pytest.skip("Host does not support hard links")
    result = CliRunner().invoke(
        app, ["scan", str(tmp_path), "--output", str(output), "--compare-baseline", str(baseline)]
    )
    assert result.exit_code == 2
    assert baseline.read_text(encoding="utf-8") == '{"checks": []}'
