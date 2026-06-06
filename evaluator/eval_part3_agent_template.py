"""
第三部分智能体评测器模板。

说明：
1. 该脚本不绑定具体 Dify API。
2. 你需要根据最终平台补全 call_agent 函数。
3. 自动检查只负责结构校验；最终分数建议结合人工复核。
"""

import argparse
import json
from pathlib import Path

try:
    from docx import Document
except ImportError:
    Document = None


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def call_agent(agent_endpoint: str, api_key: str, payload: dict) -> dict:
    """
    TODO: 接入 Dify App API / Workflow API / MCP Server 调用逻辑。

    应返回：
    {
      "status": "success",
      "report_path": "...",
      "run_log_path": "...",
      "message": ""
    }
    """
    raise NotImplementedError("请接入实际智能体调用逻辑。")


def extract_docx_text(docx_path: Path) -> str:
    if Document is None:
        raise RuntimeError("python-docx is not installed.")
    doc = Document(str(docx_path))
    parts = []
    for p in doc.paragraphs:
        if p.text.strip():
            parts.append(p.text.strip())
    for table in doc.tables:
        for row in table.rows:
            parts.append("\t".join(cell.text.strip() for cell in row.cells))
    return "\n".join(parts)


def structure_check(report_path: Path, checklist: dict) -> dict:
    text = extract_docx_text(report_path)
    required_sections = checklist.get("required_sections", [])
    missing_sections = [s for s in required_sections if s not in text]
    return {
        "missing_sections": missing_sections,
        "section_pass": len(missing_sections) == 0
    }


def run_log_check(run_log_path: Path, checklist: dict) -> dict:
    if not run_log_path.exists():
        return {"run_log_exists": False, "missing_tool_calls": checklist.get("required_tool_calls", [])}
    log = load_json(run_log_path)
    text = json.dumps(log, ensure_ascii=False)
    missing = [tool for tool in checklist.get("required_tool_calls", []) if tool not in text]
    return {
        "run_log_exists": True,
        "missing_tool_calls": missing,
        "tool_call_pass": len(missing) == 0
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent-endpoint", required=True)
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--input-json", required=True)
    parser.add_argument("--checklist", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    payload = load_json(Path(args.input_json))
    checklist = load_json(Path(args.checklist))

    agent_result = call_agent(args.agent_endpoint, args.api_key, payload)

    eval_result = {
        "agent_result": agent_result,
        "structure_check": None,
        "run_log_check": None,
        "score_placeholder": {
            "total_score": None,
            "note": "请结合 report_scoring_rubric.md 和人工复核填写最终分数。"
        }
    }

    if agent_result.get("status") == "success":
        report_path = Path(agent_result.get("report_path", ""))
        run_log_path = Path(agent_result.get("run_log_path", ""))
        if report_path.exists():
            eval_result["structure_check"] = structure_check(report_path, checklist)
        eval_result["run_log_check"] = run_log_check(run_log_path, checklist)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(eval_result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved part3 evaluation result to {out_path}")


if __name__ == "__main__":
    main()
