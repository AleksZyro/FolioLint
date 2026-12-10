from __future__ import annotations

import json
from dataclasses import replace
from enum import StrEnum
from io import StringIO
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from foliolint.baseline import compare_baseline, load_baseline, save_baseline
from foliolint.checks import CHECK_REGISTRY
from foliolint.config import CONFIG_FILE, DEFAULT_CONFIG, ConfigError
from foliolint.github_report import render_github_report
from foliolint.models import ScanReport
from foliolint.remote import DEFAULT_MAX_DOWNLOAD_MB, RemoteScanError, prepare_remote_repository
from foliolint.report import render_html_report, render_markdown_report, render_text_report
from foliolint.scanner import scan_project


class OutputFormat(StrEnum):
    text = "text"
    json = "json"
    markdown = "markdown"
    html = "html"
    github = "github"


class CheckListFormat(StrEnum):
    text = "text"
    json = "json"


PathArgument = Annotated[
    Path,
    typer.Argument(exists=True, file_okay=False, dir_okay=True, readable=True),
]
NoScoreOption = Annotated[
    bool,
    typer.Option("--no-score", help="Show checks without overall score."),
]
ExplainOption = Annotated[
    bool,
    typer.Option("--explain", help="Explain category points."),
]
DetailsOption = Annotated[
    bool,
    typer.Option("--details", help="Show file and pattern details for checks."),
]
FormatOption = Annotated[
    OutputFormat,
    typer.Option("--format", case_sensitive=False, help="Output format."),
]
StrictOption = Annotated[
    bool,
    typer.Option("--strict", help="Use stricter readiness scoring for public presentation."),
]
FailUnderOption = Annotated[
    int | None,
    typer.Option(
        "--fail-under",
        min=0,
        max=100,
        help="Exit with code 1 when the score is below this value.",
    ),
]
RepoUrlArgument = Annotated[
    str,
    typer.Argument(help="Public GitHub repository URL, for example https://github.com/OWNER/REPO."),
]
BranchOption = Annotated[
    str | None,
    typer.Option("--branch", help="Branch to download. Defaults to main, then master."),
]
MaxDownloadOption = Annotated[
    int,
    typer.Option(
        "--max-download-mb",
        min=1,
        help="Maximum ZIP download size for scan-url.",
    ),
]
OutputPathOption = Annotated[
    Path | None,
    typer.Option("--output", help="Write the report to a file instead of the terminal."),
]
SaveBaselineOption = Annotated[
    Path | None,
    typer.Option(
        "--save-baseline", help="Save the current score and check results to a JSON file."
    ),
]
CompareBaselineOption = Annotated[
    Path | None,
    typer.Option("--compare-baseline", help="Compare this scan with a saved baseline JSON file."),
]
InitPathArgument = Annotated[
    Path,
    typer.Argument(help="Folder where the config should be created."),
]


app = typer.Typer(no_args_is_help=True, help="Check local repository showcase readiness.")


@app.callback()
def main() -> None:
    """FolioLint command group."""


@app.command("list-checks")
def list_checks(
    output_format: Annotated[
        CheckListFormat, typer.Option("--format", case_sensitive=False, help="Output format.")
    ] = CheckListFormat.text,
) -> None:
    """List stable check IDs for configuration and their scoring metadata."""
    checks = [check.metadata for check in CHECK_REGISTRY]
    if output_format == CheckListFormat.json:
        typer.echo(json.dumps([check.to_dict() for check in checks], indent=2))
        return
    table = Table(title="FolioLint checks", box=None, header_style="bold", pad_edge=False)
    table.add_column("Check ID", style="bold", no_wrap=True)
    table.add_column("Category")
    table.add_column("Description", ratio=1)
    table.add_column("Scored (max)", justify="right")
    for check in checks:
        table.add_row(
            check.id,
            check.category,
            check.description,
            f"yes ({check.max_points})" if check.scored else "no",
        )
    Console().print(table)


@app.command()
def scan(
    path: PathArgument,
    no_score: NoScoreOption = False,
    explain: ExplainOption = False,
    details: DetailsOption = False,
    output_format: FormatOption = OutputFormat.text,
    strict: StrictOption = False,
    fail_under: FailUnderOption = None,
    output: OutputPathOption = None,
    save_baseline_path: SaveBaselineOption = None,
    compare_baseline_path: CompareBaselineOption = None,
) -> None:
    """Scan a repository path."""
    _validate_score_options(no_score, fail_under)

    try:
        report = scan_project(path, include_score=not no_score, strict=strict)
    except ConfigError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(2) from error
    _finish_scan(
        report,
        include_score=not no_score,
        explain=explain,
        details=details,
        output_format=output_format,
        output=output,
        save_baseline_path=save_baseline_path,
        compare_baseline_path=compare_baseline_path,
        fail_under=fail_under,
    )


@app.command("scan-url")
def scan_url(
    url: RepoUrlArgument,
    branch: BranchOption = None,
    no_score: NoScoreOption = False,
    explain: ExplainOption = False,
    details: DetailsOption = False,
    output_format: FormatOption = OutputFormat.text,
    strict: StrictOption = False,
    fail_under: FailUnderOption = None,
    max_download_mb: MaxDownloadOption = DEFAULT_MAX_DOWNLOAD_MB,
    output: OutputPathOption = None,
    save_baseline_path: SaveBaselineOption = None,
    compare_baseline_path: CompareBaselineOption = None,
) -> None:
    """Download a public GitHub repository ZIP temporarily and scan it."""
    _validate_score_options(no_score, fail_under)

    try:
        with prepare_remote_repository(
            url,
            branch=branch,
            max_download_mb=max_download_mb,
        ) as remote:
            report = scan_project(remote.path, include_score=not no_score, strict=strict)
            report = replace(
                report,
                remote={
                    "source_url": url,
                    "branch": remote.branch,
                    "temporary_copy": "removed after scan",
                },
            )
    except (RemoteScanError, ConfigError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(2) from error

    _finish_scan(
        report,
        include_score=not no_score,
        explain=explain,
        details=details,
        output_format=output_format,
        output=output,
        save_baseline_path=save_baseline_path,
        compare_baseline_path=compare_baseline_path,
        fail_under=fail_under,
    )


def _same_output_path(output: Path, baseline: Path) -> bool:
    if output.resolve() == baseline.resolve():
        return True
    try:
        return output.samefile(baseline)
    except OSError:
        return False


def _finish_scan(
    report: ScanReport,
    *,
    include_score: bool,
    explain: bool,
    details: bool,
    output_format: OutputFormat,
    output: Path | None,
    save_baseline_path: Path | None,
    compare_baseline_path: Path | None,
    fail_under: int | None,
) -> None:
    if output_format == OutputFormat.github and compare_baseline_path is not None:
        typer.echo("Error: --compare-baseline is unavailable with --format github.", err=True)
        raise typer.Exit(2)
    if output is not None and any(
        path is not None and _same_output_path(output, path)
        for path in (save_baseline_path, compare_baseline_path)
    ):
        typer.echo("Error: Report output must use a different path from baseline files.", err=True)
        raise typer.Exit(2)
    baseline = _handle_baseline(report, save_baseline_path, compare_baseline_path)
    content = None
    if output_format == OutputFormat.text:
        buffer = StringIO() if output is not None else None
        console = Console(file=buffer, width=120, color_system=None) if buffer else None
        render_text_report(
            report,
            include_score=include_score,
            explain=explain,
            details=details,
            baseline=baseline,
            console=console,
        )
        if buffer is not None:
            content = buffer.getvalue()
    elif output_format == OutputFormat.github:
        content = render_github_report(report, include_score=include_score)
    elif output_format == OutputFormat.json:
        data = report.to_dict(
            include_score=include_score,
            include_explanation=explain,
            include_details=details,
        )
        if baseline is not None:
            data["baseline"] = baseline
        content = json.dumps(data, indent=2, sort_keys=True)
    elif output_format == OutputFormat.markdown:
        content = render_markdown_report(
            report,
            include_score=include_score,
            details=details,
            baseline=baseline,
        )
    else:
        content = render_html_report(
            report,
            include_score=include_score,
            details=details,
            baseline=baseline,
        )
    if content is not None:
        _emit(content, output)
    if fail_under is not None and report.score is not None and report.score < fail_under:
        raise typer.Exit(1)


@app.command()
def init(path: InitPathArgument = Path(".")) -> None:
    """Create a commented example configuration without overwriting files."""
    target = path.resolve()
    if not target.is_dir():
        typer.echo(f"Error: Folder does not exist: {path}", err=True)
        raise typer.Exit(2)
    config_path = target / CONFIG_FILE
    try:
        with config_path.open("x", encoding="utf-8") as config_file:
            config_file.write(DEFAULT_CONFIG)
    except FileExistsError as error:
        typer.echo(f"Error: {CONFIG_FILE} already exists; it was not changed.", err=True)
        raise typer.Exit(2) from error
    except OSError as error:
        typer.echo(f"Error: Could not create {config_path}: {error}", err=True)
        raise typer.Exit(2) from error
    typer.echo(f"Created {config_path}")


def _emit(content: str, output: Path | None) -> None:
    if output is None:
        typer.echo(content, nl=not content.endswith("\n"))
        return
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content if content.endswith("\n") else content + "\n", encoding="utf-8")
    except OSError as error:
        typer.echo(f"Error: Could not write report to {output}: {error}", err=True)
        raise typer.Exit(2) from error
    typer.echo(f"Report written to {output}")


def _handle_baseline(
    report: ScanReport, save_path: Path | None, compare_path: Path | None
) -> dict | None:
    comparison = None
    if compare_path is not None:
        try:
            comparison = compare_baseline(report, load_baseline(compare_path))
        except ValueError as error:
            typer.echo(f"Error: {error}", err=True)
            raise typer.Exit(2) from error
    if save_path is not None:
        try:
            save_baseline(report, save_path)
        except OSError as error:
            typer.echo(f"Error: Could not save baseline to {save_path}: {error}", err=True)
            raise typer.Exit(2) from error
        typer.echo(f"Baseline written to {save_path}", err=True)
    return comparison


def _validate_score_options(no_score: bool, fail_under: int | None) -> None:
    if no_score and fail_under is not None:
        typer.echo("Error: --fail-under cannot be used together with --no-score.", err=True)
        raise typer.Exit(2)


if __name__ == "__main__":
    app()
