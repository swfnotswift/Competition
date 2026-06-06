"""
HTTP evaluator for Part 3 Dify Agent/Workflow outputs.

The evaluator can call either:
- a Dify App/Workflow API wrapper that returns report_path and run_log_path, or
- the provided baseline /generate_report_mock endpoint for smoke testing.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import requests


REQUIRED_REPORT_SECTIONS = [
    "任务理解",
    "数据说明",
    "预测方法",
    "预测结果",
    "结论",
]

REQUIRED_TOOL_CALLS = [
    "predict_sales_pipeline",
    "doc_qa",
    "data_qa",
    "visualize",
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def call_agent(agent_url: str, payload: dict[str, Any], timeout: int, api_key: str | None = None) -> dict[str, Any]:
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    response = requests.post(agent_url, json=payload, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()


def read_report_text(path: Path) -> str:
    if path.suffix.lower() in {".md", ".txt"}:
        return path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() == ".docx":
        from docx import Document

        doc = Document(str(path))
        return "\n".join(p.text for p in doc.paragraphs)
    return path.read_text(encoding="utf-8", errors="ignore")


def evaluate_agent_result(agent_result: dict[str, Any]) -> dict[str, Any]:
    report_path = Path(agent_result.get("report_path", ""))
    run_log_path = Path(agent_result.get("run_log_path", ""))

    missing_sections = REQUIRED_REPORT_SECTIONS.copy()
    if report_path.exists():
        text = read_report_text(report_path)
        missing_sections = [s for s in REQUIRED_REPORT_SECTIONS if s not in text]

    missing_tool_calls = REQUIRED_TOOL_CALLS.copy()
    if run_log_path.exists():
        run_log_text = run_log_path.read_text(encoding="utf-8", errors="ignore")
        missing_tool_calls = [tool for tool in REQUIRED_TOOL_CALLS if tool not in run_log_text]

    return {
        "report_exists": report_path.exists(),
        "run_log_exists": run_log_path.exists(),
        "missing_sections": missing_sections,
        "missing_tool_calls": missing_tool_calls,
        "automatic_check_pass": report_path.exists() and run_log_path.exists() and not missing_tool_calls,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Part 3 Agent/Workflow HTTP endpoint.")
    parser.add_argument("--agent-url", required=True)
    parser.add_argument("--input-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()

    payload = load_json(args.input_json)
    agent_result = call_agent(args.agent_url, payload, args.timeout, args.api_key)
    checks = evaluate_agent_result(agent_result)
    result = {
        "status": "success" if agent_result.get("status") == "success" else "failed",
        "agent_result": agent_result,
        "automatic_checks": checks,
        "score_placeholder": {
            "total_score": None,
            "note": "Final score should follow report_scoring_rubric.md with manual or LLM-assisted review.",
        },
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
