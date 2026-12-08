"""Report integrity and preliminary-stage safety."""

import json

import pytest

from analysis.report_export import (
    build_preliminary_report,
    verify_preliminary_report,
    export_preliminary_report,
)


COMMITS = {
    "researcher_a": "a" * 40,
    "researcher_b": "b" * 40,
}


def build(sections=None):

    if sections is None:

        sections = {
            "coverage": {
                "expected": 448,
                "completed": 8,
                "eligible_for_final_analysis": False,
            },
            "statistics": {
                "p_value": None,
                "effect": None,
            },
        }

    return build_preliminary_report(
        split="development",
        source_commits=COMMITS,
        sections=sections,
    )


def test_report_integrity():

    assert verify_preliminary_report(build()) is True


def test_deterministic_hash():

    assert build() == build()


def test_missing_values_preserved():

    report = build()

    assert report["sections"]["statistics"]["p_value"] is None


def test_final_analysis_rejected():

    with pytest.raises(ValueError, match="Final analysis"):

        build({
            "nested": [{
                "eligible_for_final_analysis": True,
            }],
        })


def test_confirmatory_rejected():

    with pytest.raises(ValueError, match="locked"):

        build_preliminary_report(
            split="confirmatory",
            source_commits=COMMITS,
            sections={"test": 1},
        )


def test_tampered_report():

    report = build()

    report["sections"]["coverage"]["completed"] = 448

    with pytest.raises(ValueError, match="integrity"):
        verify_preliminary_report(report)


def test_report_detached_from_input():

    sections = {"coverage": {"completed": 8}}

    report = build(sections)

    sections["coverage"]["completed"] = 448

    assert report["sections"]["coverage"]["completed"] == 8


def test_export_roundtrip(tmp_path):

    report = build()

    path = tmp_path / "report.json"

    export_preliminary_report(report, path)

    loaded = json.loads(
        path.read_text(encoding="utf-8")
    )

    assert loaded == report

    assert verify_preliminary_report(loaded)


def test_export_no_overwrite(tmp_path):

    report = build()

    path = tmp_path / "report.json"

    export_preliminary_report(report, path)

    with pytest.raises(FileExistsError):
        export_preliminary_report(report, path)


def test_nan_rejected():

    with pytest.raises(ValueError):

        build({"metric": float("nan")})


def test_invalid_commit_rejected():

    with pytest.raises(ValueError, match="commit"):

        build_preliminary_report(
            split="development",
            source_commits={
                "researcher_a": "invalid",
                "researcher_b": "b" * 40,
            },
            sections={"test": 1},
        )
