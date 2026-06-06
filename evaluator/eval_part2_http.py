"""
HTTP evaluator for Part 2 Skills/OpenAPI tools.

This script calls doc_qa, data_qa, and visualize endpoints exposed by a
participant tool server. It is intentionally format-tolerant and produces a
reviewable JSON artifact for automatic and manual scoring.
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path
from typing import Any

import requests


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def maybe_extract(zip_path: Path | None, extract_dir: Path | None) -> Path | None:
    if zip_path is None:
        return extract_dir
    if extract_dir is None:
        extract_dir = zip_path.with_suffix("")
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)
    return extract_dir


def call_tool(base_url: str, tool_name: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/{tool_name}"
    response = requests.post(url, json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def evaluate_cases(cases_dir: Path, base_url: str, timeout: int) -> list[dict[str, Any]]:
    outputs = []
    for case_dir in sorted(cases_dir.iterdir()):
        if not case_dir.is_dir():
            continue
        questions_path = case_dir / "questions.json"
        if not questions_path.exists():
            continue

        questions = load_json(questions_path)
        case_output = {
            "case_id": questions.get("case_id", case_dir.name),
            "difficulty": questions.get("difficulty"),
            "task_outputs": [],
        }

        for task in questions.get("tasks", []):
            tool_name = task.get("module") or task.get("tool")
            payload = dict(task.get("input", {}))
            payload["question"] = task.get("question", payload.get("question", ""))

            try:
                result = call_tool(base_url, tool_name, payload, timeout)
                status = result.get("status", "success")
            except Exception as exc:
                result = {"status": "failed", "message": str(exc)}
                status = "failed"

            case_output["task_outputs"].append(
                {
                    "task_id": task.get("task_id"),
                    "module": tool_name,
                    "question": payload["question"],
                    "status": status,
                    "result": result,
                }
            )

        outputs.append(case_output)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Part 2 HTTP Skills/OpenAPI tools.")
    parser.add_argument("--skill-server-url", required=True)
    parser.add_argument("--cases-dir", type=Path, default=None)
    parser.add_argument("--cases-zip", type=Path, default=None)
    parser.add_argument("--extract-dir", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()

    cases_dir = maybe_extract(args.cases_zip, args.extract_dir) if args.cases_zip else args.cases_dir
    if cases_dir is None or not cases_dir.exists():
        raise FileNotFoundError("A valid --cases-dir or --cases-zip is required.")

    outputs = evaluate_cases(cases_dir, args.skill_server_url, args.timeout)
    summary = {
        "status": "success",
        "skill_server_url": args.skill_server_url,
        "case_count": len(outputs),
        "cases": outputs,
        "score_placeholder": {
            "total_score": None,
            "note": "Use scoring_rules.md and hidden rubrics for final scoring.",
        },
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
