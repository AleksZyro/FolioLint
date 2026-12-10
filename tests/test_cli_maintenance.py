import json

import pytest

from foliolint.baseline import load_baseline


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
