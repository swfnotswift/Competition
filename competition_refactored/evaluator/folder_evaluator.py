"""Evaluate one submission folder or a batch of submission folders.

This is an additional input mode.  It reuses the same Part 1, Part 2 and Part 3
scoring functions as the HTTP evaluators, but never calls a participant service.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_project_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def load_config(path: Path) -> dict[str, Any]:
    config = load_json(path)
    if config.get("format_version") != "1.0":
        raise ValueError("Unsupported evaluator config format_version; expected 1.0")
    return config


def validate_submission(submission_dir: Path) -> dict[str, Path]:
    if not submission_dir.is_dir():
        raise FileNotFoundError(f"submission directory not found: {submission_dir}")

    manifest_path = submission_dir / "submission.json"
    result_csv = submission_dir / "part1" / "result.csv"
    answers_json = submission_dir / "part2" / "answers.json"
    part3_dir = submission_dir / "part3"
    report_candidates = [part3_dir / "report.md", part3_dir / "report.docx", part3_dir / "report.txt"]
    report_path = next((path for path in report_candidates if path.exists()), report_candidates[0])
    run_log_path = part3_dir / "run_log.json"

    required = [manifest_path, result_csv, answers_json, report_path]
    missing = [str(path.relative_to(submission_dir)) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError(f"submission is incomplete; missing: {', '.join(missing)}")

    manifest = load_json(manifest_path)
    if manifest.get("format_version") != "1.0":
        raise ValueError("submission.json format_version must be 1.0")
    if not manifest.get("participant_id"):
        raise ValueError("submission.json must contain a non-empty participant_id")

    return {
        "manifest": manifest_path,
        "result_csv": result_csv,
        "answers_json": answers_json,
        "report": report_path,
        "run_log": run_log_path,
    }


def evaluate_part1(result_csv: Path, config: dict[str, Any]) -> dict[str, Any]:
    from evaluator.eval_part1_prediction import evaluate_prediction

    paths = config["paths"]
    return evaluate_prediction(
        input_csv=resolve_project_path(paths["part1_input_csv"]),
        label_csv=resolve_project_path(paths["part1_label_csv"]),
        result_csv=result_csv,
        strict_column_order=not bool(config.get("part1", {}).get("allow_extra_columns", False)),
    )


def parse_submitted_answers(path: Path) -> dict[str, dict[str, Any]]:
    payload = load_json(path)
    if payload.get("format_version") != "1.0" or not isinstance(payload.get("answers"), list):
        raise ValueError("part2/answers.json must contain format_version=1.0 and an answers array")

    answers: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(payload["answers"]):
        if not isinstance(item, dict) or not item.get("task_id") or not isinstance(item.get("result"), dict):
            raise ValueError(f"invalid Part 2 answer at index {index}")
        task_id = str(item["task_id"])
        if task_id in answers:
            raise ValueError(f"duplicate Part 2 task_id: {task_id}")
        answers[task_id] = item["result"]
    return answers


def evaluate_part2(answers_path: Path, config: dict[str, Any]) -> dict[str, Any]:
    from evaluator import eval_part2_http as scorer

    answers = parse_submitted_answers(answers_path)
    paths = config["paths"]
    cases_dir = resolve_project_path(paths["part2_cases_dir"])
    gold_answers = load_json(resolve_project_path(paths["part2_gold_answers"]))
    scoring_config = config.get("part2", {})
    cases: list[dict[str, Any]] = []
    expected_task_ids: set[str] = set()

    for case_dir in sorted(path for path in cases_dir.iterdir() if path.is_dir()):
        questions_path = case_dir / "questions.json"
        if not questions_path.exists():
            continue
        questions = load_json(questions_path)
        rubric = load_json(case_dir / "rubric.json") if (case_dir / "rubric.json").exists() else {}
        gold_template = load_json(case_dir / "gold_answer_template.json")
        case_result: dict[str, Any] = {
            "case_id": questions.get("case_id", case_dir.name),
            "difficulty": questions.get("difficulty"),
            "task_outputs": [],
            "case_score": 0.0,
            "case_scored_max": 0.0,
        }
        for task in questions.get("tasks", []):
            task_id = str(task.get("task_id", ""))
            tool_name = task.get("module") or task.get("tool")
            if tool_name not in scorer.SUPPORTED_PART2_TOOLS:
                continue
            expected_task_ids.add(task_id)
            result = answers.get(task_id, {"status": "failed", "message": "answer not submitted"})
            status = result.get("status", "success")
            scoring = scorer.score_task(
                task=task,
                result=result,
                status=status,
                rubric=rubric,
                gold_template=gold_template,
                gold_answers=gold_answers,
                similarity_threshold=float(scoring_config.get("similarity_threshold", scorer.DEFAULT_SIMILARITY_THRESHOLD)),
                unsupported_ratio_threshold=float(scoring_config.get("unsupported_ratio_threshold", scorer.DEFAULT_UNSUPPORTED_RATIO_THRESHOLD)),
                answer_keyword_weight=float(scoring_config.get("answer_keyword_weight", scorer.DEFAULT_ANSWER_KEYWORD_WEIGHT)),
                answer_similarity_weight=float(scoring_config.get("answer_similarity_weight", scorer.DEFAULT_ANSWER_SIMILARITY_WEIGHT)),
            )
            task_output = {
                "task_id": task_id,
                "module": tool_name,
                "status": status,
                "result": result,
                "scoring": scoring,
            }
            if scoring:
                case_result["case_score"] += float(scoring.get("score", 0.0))
                case_result["case_scored_max"] += float(scoring.get("max_score", 0.0))
            case_result["task_outputs"].append(task_output)
        cases.append(case_result)

    unexpected = sorted(set(answers) - expected_task_ids)
    total_score = sum(float(case["case_score"]) for case in cases)
    total_max = sum(float(case["case_scored_max"]) for case in cases)
    return {
        "status": "success",
        "answer_source": "folder",
        "case_count": len(cases),
        "total_score": round(total_score, 4),
        "total_scored_max": round(total_max, 4),
        "unexpected_task_ids": unexpected,
        "cases": cases,
    }


def evaluate_part3(report_path: Path, run_log_path: Path, result_csv: Path, config: dict[str, Any]) -> dict[str, Any]:
    from evaluator.part3_report_evaluator import report_eval_service as scorer

    paths = config["paths"]
    report_text = scorer.read_report_text(report_path)
    run_log = load_json(run_log_path) if run_log_path.exists() else None
    questions = load_json(resolve_project_path(paths["part3_questions"]))
    gold_answer = load_json(resolve_project_path(paths["part3_gold_answer"]))
    result_summary = scorer.summarize_result_csv(str(result_csv))
    llm_values = config.get("part3", {}).get("llm", {})
    if llm_values.get("enabled"):
        llm_config = scorer.LLMConfig(
            base_url=llm_values.get("base_url"),
            api_key=llm_values.get("api_key", ""),
            model=llm_values.get("model"),
            timeout_seconds=int(llm_values.get("timeout_seconds", 120)),
        )
        result = scorer.evaluate_report_payload(
            report_text=report_text,
            run_log=run_log,
            questions=questions,
            gold_answer=gold_answer,
            result_csv_summary=result_summary,
            llm_config=llm_config,
        )
    else:
        structure = scorer.score_structure(report_text, run_log=run_log)
        structure.pop("extracted_sections", None)
        content_max = float(sum(spec.max_score for spec in scorer.SECTION_SPECS))
        result = {
            "status": "success",
            "total_score": float(structure["score"]),
            "max_score": float(structure["max_score"]) + content_max,
            "structure_score": structure,
            "content_score": {
                "score": 0.0,
                "max_score": content_max,
                "section_scores": [],
                "status": "skipped",
                "message": "LLM judge is disabled in organizer/config/folder_evaluation.json.",
            },
            "automatic_checks": {
                "missing_sections": structure.get("missing_sections", []),
                "report_tool_hits": structure.get("report_tool_hits", {}),
                "run_log_tool_hits": structure.get("run_log_tool_hits", {}),
            },
        }
    result["inputs"] = {
        "report": str(report_path),
        "run_log": str(run_log_path) if run_log_path.exists() else None,
    }
    return result


def evaluate_submission(submission_dir: Path, config: dict[str, Any]) -> dict[str, Any]:
    files = validate_submission(submission_dir)
    manifest = load_json(files["manifest"])
    part1 = evaluate_part1(files["result_csv"], config)
    part2 = evaluate_part2(files["answers_json"], config)
    part3 = evaluate_part3(files["report"], files["run_log"], files["result_csv"], config)
    partial_total = float(part2.get("total_score", 0.0)) + float(part3.get("total_score", 0.0))
    partial_max = float(part2.get("total_scored_max", 0.0)) + float(part3.get("max_score", 0.0))
    return {
        "status": "success" if part1.get("status") == "success" else "failed",
        "format_version": "1.0",
        "participant_id": manifest["participant_id"],
        "submission_dir": str(submission_dir.resolve()),
        "part1": {**part1, "score": None, "max_score": 40.0},
        "part2": part2,
        "part3": part3,
        "score": {
            "part1": None,
            "part2": part2.get("total_score", 0.0),
            "part3": part3.get("total_score", 0.0),
            "partial_total_without_part1": round(partial_total, 4),
            "partial_max_without_part1": round(partial_max, 4),
            "total": None,
            "max_total": 100.0,
            "note": "Part 1 uses cohort-relative RMSPE normalization; run batch mode to obtain the final total.",
        },
    }


def add_batch_scores(results: list[dict[str, Any]]) -> None:
    valid = [result for result in results if result["part1"].get("status") == "success" and result["part1"].get("rmspe") is not None]
    if not valid:
        return
    rmspe_values = [float(result["part1"]["rmspe"]) for result in valid]
    best, worst = min(rmspe_values), max(rmspe_values)
    for result in results:
        rmspe = result["part1"].get("rmspe")
        if result["part1"].get("status") != "success" or rmspe is None:
            part1_score = 0.0
        elif math.isclose(best, worst):
            part1_score = 40.0
        else:
            part1_score = (worst - float(rmspe)) / (worst - best) * 40.0
        part1_score = round(part1_score, 4)
        result["part1"]["score"] = part1_score
        result["score"]["part1"] = part1_score
        result["score"]["total"] = round(
            part1_score + float(result["score"]["part2"]) + float(result["score"]["part3"]), 4
        )
        result["score"]["note"] = "Part 1 normalized across this batch using the original relative RMSPE formula."


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate fixed-format answer folders.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--submission-dir", type=Path, help="one fixed-format submission folder")
    source.add_argument("--submissions-root", type=Path, help="folder whose direct children are submissions")
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / "organizer" / "config" / "folder_evaluation.json",
    )
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "outputs" / "folder_evaluation.json")
    args = parser.parse_args()

    config = load_config(args.config.resolve())
    if args.submission_dir:
        result: Any = evaluate_submission(args.submission_dir.resolve(), config)
    else:
        submission_dirs = sorted(path for path in args.submissions_root.resolve().iterdir() if path.is_dir())
        results = []
        errors = []
        for submission_dir in submission_dirs:
            try:
                results.append(evaluate_submission(submission_dir, config))
            except Exception as exc:  # Keep the rest of a batch scoreable.
                errors.append({"submission_dir": str(submission_dir), "error": str(exc)})
        add_batch_scores(results)
        result = {"status": "success" if results else "failed", "results": results, "errors": errors}

    write_json(args.output.resolve(), result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
