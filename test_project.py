import csv
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys

import config
import main
import pytest


PROJECT_ROOT = Path(__file__).resolve().parent


def test_missing_file_raises_file_not_found_error(tmp_path):
    missing_file = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        main.읽기(missing_file)


def test_cleaning_accepts_comma_values_and_inclusive_boundaries():
    settings = {
        "날짜열": "날짜",
        "분류열": "항목",
        "수치열": "금액",
        "최댓값": 100000,
    }
    rows = [
        {"날짜": "2026-03-01", "항목": "식비", "금액": "35,366"},
        {"날짜": "2026-03-02", "항목": "식비", "금액": "100000"},
        {"날짜": "2026-03-03", "항목": "교통", "금액": "  12 "},
        {"날짜": "2026-03-04", "항목": "식비", "금액": ""},
        {"날짜": "2026-03-05", "항목": "식비", "금액": "1.5"},
        {"날짜": "2026-03-06", "항목": "식비", "금액": "100001"},
        {"날짜": "2026-03-07", "항목": "식비", "금액": "-1"},
    ]

    kept, skipped = main.정제(rows, settings)

    assert kept == [
        ("2026-03-01", "식비", 35366),
        ("2026-03-02", "식비", 100000),
        ("2026-03-03", "교통", 12),
    ]
    assert skipped == {
        "수치가 비어 있음": 1,
        "숫자가 아님": 1,
        "범위 밖": 2,
    }


def test_household_data_counts_and_category_totals():
    settings = config.설정()
    rows = main.읽기(PROJECT_ROOT / settings["파일"])

    kept, skipped = main.정제(rows, settings)
    category_totals = Counter()
    for _, category, value in kept:
        category_totals[category] += value

    assert len(rows) == 104
    assert len(kept) == 100
    assert skipped == {
        "수치가 비어 있음": 4,
        "숫자가 아님": 0,
        "범위 밖": 0,
    }
    assert category_totals == {
        "교통": 750180,
        "통신": 633550,
        "생활": 606873,
        "식비": 559905,
        "문화": 535975,
    }


def test_analysis_output_contains_expected_sections(capsys):
    settings = config.설정()
    rows = main.읽기(PROJECT_ROOT / settings["파일"])
    kept, _ = main.정제(rows, settings)

    main.분석하고_출력하기(kept, settings)

    output = capsys.readouterr().out
    assert "[분류별 합계]" in output
    assert "[분류별 건수]" in output
    assert "[분류별 최댓값]" in output
    assert "750,180 원" in output
    assert "전체 평균: 30864.8 원" in output


def test_export_csv_contains_category_summary_and_overall_average(tmp_path):
    settings = config.설정()
    rows = main.읽기(PROJECT_ROOT / settings["파일"])
    kept, _ = main.정제(rows, settings)
    output_file = tmp_path / "summary.csv"

    main.결과_내보내기(kept, settings, output_file)

    with output_file.open(encoding="utf-8-sig", newline="") as file:
        exported = list(csv.DictReader(file))

    assert exported[0] == {
        "분류": "교통",
        "합계": "750180",
        "건수": "21",
        "최댓값": "100000",
        "평균": "",
        "단위": "원",
    }
    assert exported[-1] == {
        "분류": "전체",
        "합계": "3086483",
        "건수": "100",
        "최댓값": "",
        "평균": "30864.8",
        "단위": "원",
    }


def test_export_csv_handles_no_valid_rows(tmp_path):
    output_file = tmp_path / "empty.csv"

    main.결과_내보내기([], {"단위": "원"}, output_file)

    with output_file.open(encoding="utf-8-sig", newline="") as file:
        exported = list(csv.DictReader(file))

    assert exported == [{
        "분류": "전체",
        "합계": "0",
        "건수": "0",
        "최댓값": "",
        "평균": "",
        "단위": "원",
    }]


def test_cli_export_option_creates_output_file(tmp_path):
    output_file = tmp_path / "cli-summary.csv"
    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"

    completed = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "main.py"), "--export", str(output_file)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
        check=True,
    )

    assert output_file.exists()
    assert "CSV 저장:" in completed.stdout
