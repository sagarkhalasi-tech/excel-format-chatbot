from __future__ import annotations

from pathlib import Path

from evals.runner import score_case


def test_eval_manifest_has_ten_formats_with_multiple_cases():
    import yaml

    manifest = yaml.safe_load(
        (Path("evals/cases/manifest.yaml")).read_text(encoding="utf-8")
    )
    formats = manifest["formats"]
    assert len(formats) == 10
    for format_block in formats:
        assert len(format_block["cases"]) >= 3


def test_single_correct_case_scores_perfect():
    case = {
        "id": "correct_basic",
        "fixture": "correct_file/correct_basic.xlsx",
        "expect": {
            "valid": True,
            "issue_codes": [],
            "fixable": False,
            "json": [
                {
                    "employee_id": "E001",
                    "full_name": "Ada Lovelace",
                    "email": "ada@example.com",
                    "hire_date": "2020-01-15",
                    "salary": 120000,
                    "department": "Engineering",
                },
                {
                    "employee_id": "E002",
                    "full_name": "Alan Turing",
                    "email": "alan@example.com",
                    "hire_date": "2019-06-01",
                    "salary": 125000,
                    "department": "Engineering",
                },
            ],
        },
    }
    score = score_case("correct_file", case, "employees")
    assert score.overall == 1.0
