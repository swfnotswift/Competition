import json
from pathlib import Path

import pytest

from evaluator.folder_evaluator import add_batch_scores, parse_submitted_answers, validate_submission


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def test_validate_submission_accepts_fixed_layout(tmp_path: Path) -> None:
    write_json(tmp_path / "submission.json", {"format_version": "1.0", "participant_id": "team-a"})
    (tmp_path / "part1").mkdir()
    (tmp_path / "part1" / "result.csv").write_text("Id,Sales\n1,1\n", encoding="utf-8")
    write_json(tmp_path / "part2" / "answers.json", {"format_version": "1.0", "answers": []})
    (tmp_path / "part3").mkdir()
    (tmp_path / "part3" / "report.md").write_text("# 任务理解\n内容", encoding="utf-8")

    files = validate_submission(tmp_path)

    assert files["report"].name == "report.md"
    assert files["result_csv"].name == "result.csv"


def test_part2_duplicate_task_id_is_rejected(tmp_path: Path) -> None:
    answers_path = tmp_path / "answers.json"
    item = {"task_id": "same", "result": {"status": "success", "answer": "x"}}
    write_json(answers_path, {"format_version": "1.0", "answers": [item, item]})

    with pytest.raises(ValueError, match="duplicate"):
        parse_submitted_answers(answers_path)


def test_batch_rmspe_normalization_uses_original_formula() -> None:
    results = [
        {
            "part1": {"status": "success", "rmspe": 0.2, "score": None},
            "score": {"part1": None, "part2": 10.0, "part3": 20.0, "total": None},
        },
        {
            "part1": {"status": "success", "rmspe": 0.6, "score": None},
            "score": {"part1": None, "part2": 10.0, "part3": 20.0, "total": None},
        },
    ]

    add_batch_scores(results)

    assert results[0]["score"]["part1"] == 40.0
    assert results[0]["score"]["total"] == 70.0
    assert results[1]["score"]["part1"] == 0.0
    assert results[1]["score"]["total"] == 30.0

