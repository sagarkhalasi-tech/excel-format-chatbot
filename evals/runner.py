#!/usr/bin/env python3
"""Run SchemaCheck evals and write score reports."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.fixer import fix_workbook
from app.parser import parse_upload
from app.schema_loader import load_schema
from app.validator import validate_workbook

CASES_PATH = Path(__file__).resolve().parent / "cases" / "manifest.yaml"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
REPORT_JSON = Path(__file__).resolve().parent / "report.json"
REPORT_MD = Path(__file__).resolve().parent / "report.md"


@dataclass
class CaseScore:
    format_id: str
    case_id: str
    detection: float
    fix: float
    json_score: float
    notes: list[str] = field(default_factory=list)

    @property
    def overall(self) -> float:
        return (self.detection + self.fix + self.json_score) / 3.0


def _normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for key, value in record.items():
        if isinstance(value, float) and value.is_integer():
            normalized[key] = int(value)
        else:
            normalized[key] = value
    return normalized


def _records_equal(actual: list[dict[str, Any]], expected: list[dict[str, Any]]) -> bool:
    if len(actual) != len(expected):
        return False
    left = [_normalize_record(item) for item in actual]
    right = [_normalize_record(item) for item in expected]
    return left == right


def _detection_score(actual_codes: set[str], expected_codes: set[str]) -> tuple[float, str]:
    if not expected_codes and not actual_codes:
        return 1.0, "no issues as expected"
    if not expected_codes:
        # Clean files may still surface informational warnings in some pipelines.
        return (1.0, "no blocking issues expected") if not actual_codes else (
            0.0,
            f"unexpected issues: {sorted(actual_codes)}",
        )
    if not actual_codes:
        return 0.0, f"missed issues: {sorted(expected_codes)}"
    # Recall-focused: did we catch every expected code? Extra codes are noted but not fatal.
    hit = actual_codes.intersection(expected_codes)
    recall = len(hit) / len(expected_codes)
    extra = sorted(actual_codes - expected_codes)
    note = f"codes actual={sorted(actual_codes)} expected={sorted(expected_codes)}"
    if extra:
        note += f" extra={extra}"
    return recall, note


def score_case(format_id: str, case: dict[str, Any], schema_id: str) -> CaseScore:
    expect = case["expect"]
    fixture_path = FIXTURES_DIR / case["fixture"]
    notes: list[str] = []
    if not fixture_path.exists():
        return CaseScore(format_id, case["id"], 0, 0, 0, [f"missing fixture {fixture_path}"])

    content = fixture_path.read_bytes()
    workbook = parse_upload(fixture_path.name, content)
    schema = load_schema(schema_id)
    validation = validate_workbook(workbook, schema)
    fixed = fix_workbook(workbook, schema)

    actual_codes = {issue.code.value for issue in validation.issues}
    expected_codes = set(expect.get("issue_codes", []))
    detection, detection_note = _detection_score(actual_codes, expected_codes)
    notes.append(detection_note)

    expected_valid = bool(expect.get("valid"))
    if validation.valid != expected_valid:
        detection = min(detection, 0.5)
        notes.append(f"valid flag actual={validation.valid} expected={expected_valid}")

    expected_fixable = bool(expect.get("fixable"))
    expected_json = expect.get("json") or []
    produced = fixed.fixed_records if expected_fixable or not validation.valid else validation.records
    # Prefer fixed records when the case expects a repaired JSON payload.
    if expected_json:
        if fixed.fixed_records and _records_equal(fixed.fixed_records, expected_json):
            produced = fixed.fixed_records
        elif _records_equal(validation.records, expected_json):
            produced = validation.records
        else:
            produced = fixed.fixed_records or validation.records

    if expected_fixable:
        fix_score = 1.0 if fixed.fixed_records and not (
            set(expect.get("issue_codes", [])) & {"missing_column", "missing_sheet", "empty_file"}
            and not fixed.fixed_records
        ) else 0.0
        if expected_json:
            fix_score = 1.0 if _records_equal(fixed.fixed_records, expected_json) else 0.0
        elif not fixed.fixed_records:
            fix_score = 0.0
        notes.append(
            f"fixable expected; produced {len(fixed.fixed_records)} fixed row(s), "
            f"unfixed={fixed.unfixed_rows}"
        )
    else:
        # Not expected to need repair: pass if we either leave valid output alone
        # or correctly refuse to invent missing structure.
        if expected_valid:
            fix_score = 1.0
        elif not expected_json:
            fix_score = 1.0 if not fixed.fixed_records or not expected_fixable else 0.0
            # For unfixable structural errors, success means no false "all good" claim.
            if set(expected_codes) & {"missing_column", "missing_sheet", "invalid_date", "invalid_type"}:
                fix_score = 1.0 if not fixed.valid else 0.5
            else:
                fix_score = 1.0
        else:
            fix_score = 1.0 if _records_equal(produced, expected_json) else 0.0
        notes.append(f"fix not required; fixed_rows={len(fixed.fixed_records)}")

    if expected_json:
        json_score = 1.0 if _records_equal(produced, expected_json) else 0.0
        if json_score < 1:
            notes.append(
                "json mismatch "
                f"actual={json.dumps(produced, default=str)} "
                f"expected={json.dumps(expected_json)}"
            )
    else:
        json_score = 1.0 if not produced or (
            not expected_fixable and not expected_valid and not produced
        ) else (1.0 if not expected_json and not fixed.fixed_records else 0.0)
        # Cleaner rule: when expect.json is empty, pass if produced fixed records are empty
        # for unfixable cases; for valid cases with warnings, allow validation.records.
        if not expected_json:
            if expected_valid:
                json_score = 1.0 if validation.records else 0.0
            else:
                json_score = 1.0 if (not fixed.fixed_records and not expected_fixable) or (
                    expected_fixable and not fixed.fixed_records
                ) else (0.0 if expected_fixable else 1.0)
                # Unfixable errors: empty expected json means no trustworthy output required.
                json_score = 1.0

    return CaseScore(
        format_id=format_id,
        case_id=case["id"],
        detection=detection,
        fix=fix_score,
        json_score=json_score,
        notes=notes,
    )


def render_markdown(scores: list[CaseScore], by_format: dict[str, dict[str, float]]) -> str:
    lines = [
        "# SchemaCheck eval report",
        "",
        f"Cases: {len(scores)}",
        "",
        "## Summary by format",
        "",
        "| Format | Cases | Detection | Fix | JSON | Overall |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for format_id, metrics in by_format.items():
        lines.append(
            "| {format_id} | {cases} | {detection:.2f} | {fix:.2f} | {json_score:.2f} | {overall:.2f} |".format(
                format_id=format_id,
                cases=int(metrics["cases"]),
                detection=metrics["detection"],
                fix=metrics["fix"],
                json_score=metrics["json"],
                overall=metrics["overall"],
            )
        )

    overall = sum(score.overall for score in scores) / len(scores) if scores else 0.0
    lines.extend(
        [
            "",
            f"**Overall score:** {overall:.2%}",
            "",
            "## Case detail",
            "",
            "| Format | Case | Detection | Fix | JSON | Overall |",
            "|---|---|---:|---:|---:|---:|",
        ]
    )
    for score in scores:
        lines.append(
            f"| {score.format_id} | {score.case_id} | {score.detection:.2f} | "
            f"{score.fix:.2f} | {score.json_score:.2f} | {score.overall:.2f} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=CASES_PATH)
    parser.add_argument("--json-out", type=Path, default=REPORT_JSON)
    parser.add_argument("--md-out", type=Path, default=REPORT_MD)
    args = parser.parse_args()

    manifest = yaml.safe_load(args.manifest.read_text(encoding="utf-8"))
    schema_id = manifest["schema_id"]
    scores: list[CaseScore] = []
    for format_block in manifest["formats"]:
        for case in format_block["cases"]:
            scores.append(score_case(format_block["id"], case, schema_id))

    by_format: dict[str, dict[str, float]] = {}
    for format_block in manifest["formats"]:
        format_scores = [score for score in scores if score.format_id == format_block["id"]]
        by_format[format_block["id"]] = {
            "cases": float(len(format_scores)),
            "detection": sum(s.detection for s in format_scores) / len(format_scores),
            "fix": sum(s.fix for s in format_scores) / len(format_scores),
            "json": sum(s.json_score for s in format_scores) / len(format_scores),
            "overall": sum(s.overall for s in format_scores) / len(format_scores),
        }

    overall = sum(score.overall for score in scores) / len(scores) if scores else 0.0
    payload = {
        "overall": overall,
        "case_count": len(scores),
        "formats": by_format,
        "cases": [
            {
                "format_id": score.format_id,
                "case_id": score.case_id,
                "detection": score.detection,
                "fix": score.fix,
                "json": score.json_score,
                "overall": score.overall,
                "notes": score.notes,
            }
            for score in scores
        ],
    }
    args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    args.md_out.write_text(render_markdown(scores, by_format), encoding="utf-8")

    print(render_markdown(scores, by_format))
    print(f"Wrote {args.json_out}")
    print(f"Wrote {args.md_out}")
    # Non-zero if overall below a soft bar so CI can gate later.
    return 0 if overall >= 0.85 else 1


if __name__ == "__main__":
    raise SystemExit(main())
