"""
第二部分评测器模板。

说明：
1. 该脚本是结构模板，不绑定具体 MCP Client。
2. 你需要根据最终选定的 MCP 调用方式或 Dify 工具调用方式，补全 call_tool 函数。
3. 数据问答可以与 gold_answers.json 自动比对。
4. 文档问答和可视化建议保留人工复核入口。
"""

import argparse
import json
from pathlib import Path


def call_tool(tool_name: str, payload: dict) -> dict:
    """
    TODO: 在这里接入实际的 MCP/Dify 工具调用逻辑。

    tool_name:
      - doc_qa
      - data_qa
      - visualize
    """
    raise NotImplementedError("请接入实际 MCP/Dify 工具调用逻辑。")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate_case(case_dir: Path, gold_answers: dict | None = None):
    questions = load_json(case_dir / "questions.json")

    outputs = {
        "case_id": questions["case_id"],
        "difficulty": questions.get("difficulty"),
        "task_outputs": []
    }

    for task in questions["tasks"]:
        module = task["module"]
        payload = dict(task.get("input", {}))
        payload["question"] = task["question"]

        try:
            result = call_tool(module, payload)
        except Exception as e:
            result = {
                "status": "failed",
                "message": str(e)
            }

        outputs["task_outputs"].append({
            "task_id": task["task_id"],
            "module": module,
            "question": task["question"],
            "result": result
        })

    outputs["score_placeholder"] = {
        "total_score": None,
        "note": "请根据 rubric.json、gold_answers.json 和人工复核结果填写分数。"
    }

    return outputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases-dir", required=True)
    parser.add_argument("--gold-answers", default=None)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    cases_dir = Path(args.cases_dir)
    gold_answers = load_json(Path(args.gold_answers)) if args.gold_answers else None

    all_outputs = []
    for case_dir in sorted(cases_dir.iterdir()):
        if case_dir.is_dir():
            all_outputs.append(evaluate_case(case_dir, gold_answers))

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(all_outputs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved evaluation outputs to {out_path}")


if __name__ == "__main__":
    main()
