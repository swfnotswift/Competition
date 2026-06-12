"""
Run the public Part 2 test cases with a Qwen chat model.

The script generates doc_qa/data_qa answers for test/test, scores them with
the local Part 2 evaluator, and writes a reviewable JSON artifact.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Any

import requests
from pandas.errors import DtypeWarning


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from evaluator.eval_part2_http import (  # noqa: E402
    DEFAULT_ANSWER_KEYWORD_WEIGHT,
    DEFAULT_ANSWER_SIMILARITY_WEIGHT,
    DEFAULT_SIMILARITY_THRESHOLD,
    DEFAULT_UNSUPPORTED_RATIO_THRESHOLD,
    load_json,
    maybe_extract,
    score_task,
)
from evaluator.generate_gold_answers import generate_answers  # noqa: E402


DEFAULT_QWEN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_QWEN_MODEL = "qwen-plus"
DEFAULT_CASES_DIR = ROOT_DIR / "test" / "test"
DEFAULT_CASES_ZIP = ROOT_DIR / "test" / "test.zip"
DEFAULT_CORPUS_DIR = ROOT_DIR / "public"
DEFAULT_TRAIN_CSV = ROOT_DIR / "source_data" / "train.csv"
DEFAULT_OUTPUT = ROOT_DIR / "outputs" / "qwen_part2_test_answers.json"


def chat_completion_url(base_url: str) -> str:
    base_url = base_url.rstrip("/")
    if base_url.endswith("/chat/completions"):
        return base_url
    return f"{base_url}/chat/completions"


def call_qwen(
    messages: list[dict[str, str]],
    api_key: str,
    base_url: str,
    model: str,
    timeout: int,
    temperature: float,
) -> str:
    response = requests.post(
        chat_completion_url(base_url),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": messages,
            "temperature": temperature,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    try:
        return str(payload["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected Qwen response: {payload}") from exc


def resolve_cases_dir(cases_dir: Path | None, cases_zip: Path | None, extract_dir: Path | None) -> Path:
    if cases_dir and cases_dir.exists():
        return cases_dir

    if cases_zip and cases_zip.exists():
        if extract_dir is None:
            extract_dir = Path(tempfile.mkdtemp(prefix="qwen_part2_cases_"))
        extracted = maybe_extract(cases_zip, extract_dir)
        if extracted is not None and extracted.exists():
            return extracted

    raise FileNotFoundError("A valid --cases-dir or --cases-zip is required.")


def load_corpus_text(corpus_dir: Path, max_chars: int) -> str:
    parts = []
    for path in sorted(corpus_dir.iterdir()):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
        if text:
            parts.append(f"# Source: {path.name}\n{text}")

    corpus = "\n\n".join(parts)
    if max_chars > 0 and len(corpus) > max_chars:
        corpus = corpus[:max_chars] + "\n\n[TRUNCATED]"
    return corpus


def qwen_doc_qa(
    question: str,
    corpus_text: str,
    api_key: str,
    base_url: str,
    model: str,
    timeout: int,
    temperature: float,
) -> dict[str, Any]:
    answer = call_qwen(
        messages=[
            {
                "role": "system",
                "content": (
                    "你是销售额预测竞赛的文档问答助手。只能依据用户提供的公开材料作答，"
                    "不要编造材料中没有的信息。请用简洁中文直接回答问题。"
                ),
            },
            {
                "role": "user",
                "content": f"公开材料：\n{corpus_text}\n\n问题：{question}",
            },
        ],
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout=timeout,
        temperature=temperature,
    )
    return {"status": "success", "answer": answer, "evidence": [], "message": ""}


def qwen_data_qa(
    question: str,
    answer_key: str,
    structured_answer: Any,
    api_key: str,
    base_url: str,
    model: str,
    timeout: int,
    temperature: float,
) -> dict[str, Any]:
    answer = call_qwen(
        messages=[
            {
                "role": "system",
                "content": (
                    "你是销售数据分析问答助手。用户会提供已经由 pandas 计算好的结构化结果。"
                    "请严格基于这些数值生成一句中文答案，不要修改数值，不要添加新字段。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"问题：{question}\n"
                    f"答案键：{answer_key}\n"
                    "已计算的结构化结果 JSON：\n"
                    f"{json.dumps(structured_answer, ensure_ascii=False, indent=2)}"
                ),
            },
        ],
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout=timeout,
        temperature=temperature,
    )
    return {
        "status": "success",
        "answer": answer,
        "calculation": "structured answer computed locally with pandas; natural-language answer generated by Qwen",
        "result": {answer_key: structured_answer},
        "message": "",
    }


def mock_doc_qa(gold_template: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "success",
        "answer": gold_template.get("doc_qa", {}).get("answer", ""),
        "evidence": [],
        "message": "mock mode: gold doc answer",
    }


def mock_data_qa(answer_key: str, structured_answer: Any) -> dict[str, Any]:
    return {
        "status": "success",
        "answer": f"{answer_key}: {json.dumps(structured_answer, ensure_ascii=False)}",
        "calculation": "mock mode: generated gold answer",
        "result": {answer_key: structured_answer},
        "message": "mock mode",
    }


def evaluate_with_qwen(args: argparse.Namespace) -> dict[str, Any]:
    api_key = args.api_key or os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
    if not args.mock and not api_key:
        raise RuntimeError("Missing Qwen API key. Set DASHSCOPE_API_KEY or QWEN_API_KEY, or pass --api-key.")

    cases_dir = resolve_cases_dir(args.cases_dir, args.cases_zip, args.extract_dir)
    corpus_text = load_corpus_text(args.corpus_dir, args.max_corpus_chars)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DtypeWarning)
        gold_answers = generate_answers(args.train_csv)

    cases = []
    for case_dir in sorted(cases_dir.iterdir()):
        if not case_dir.is_dir() or not (case_dir / "questions.json").exists():
            continue

        questions = load_json(case_dir / "questions.json")
        rubric = load_json(case_dir / "rubric.json")
        gold_template = load_json(case_dir / "gold_answer_template.json")
        case_output = {
            "case_id": questions.get("case_id", case_dir.name),
            "difficulty": questions.get("difficulty"),
            "task_outputs": [],
            "case_score": 0.0,
            "case_scored_max": 0.0,
            "case_rubric_total": rubric.get("total_score"),
        }

        for task in questions.get("tasks", []):
            module = task.get("module") or task.get("tool")
            question = task.get("question", "")
            try:
                if module == "doc_qa":
                    result = (
                        mock_doc_qa(gold_template)
                        if args.mock
                        else qwen_doc_qa(
                            question=question,
                            corpus_text=corpus_text,
                            api_key=api_key or "",
                            base_url=args.base_url,
                            model=args.model,
                            timeout=args.timeout,
                            temperature=args.temperature,
                        )
                    )
                elif module == "data_qa":
                    answer_key = task.get("answer_key") or gold_template.get("data_qa", {}).get("answer_key")
                    if not answer_key or answer_key not in gold_answers:
                        raise KeyError(f"Missing gold answer for answer_key={answer_key!r}")
                    structured_answer = gold_answers[answer_key]
                    result = (
                        mock_data_qa(answer_key, structured_answer)
                        if args.mock
                        else qwen_data_qa(
                            question=question,
                            answer_key=answer_key,
                            structured_answer=structured_answer,
                            api_key=api_key or "",
                            base_url=args.base_url,
                            model=args.model,
                            timeout=args.timeout,
                            temperature=args.temperature,
                        )
                    )
                else:
                    result = {"status": "skipped", "message": f"Unsupported module: {module}"}
            except Exception as exc:
                result = {"status": "failed", "answer": "", "message": str(exc)}

            status = result.get("status", "success") if isinstance(result, dict) else "success"
            task_output = {
                "task_id": task.get("task_id"),
                "module": module,
                "question": question,
                "status": status,
                "result": result,
            }

            scoring = score_task(
                task=task,
                result=result,
                status=status,
                rubric=rubric,
                gold_template=gold_template,
                gold_answers=gold_answers,
                similarity_threshold=args.similarity_threshold,
                unsupported_ratio_threshold=args.unsupported_ratio_threshold,
                answer_keyword_weight=args.answer_keyword_weight,
                answer_similarity_weight=args.answer_similarity_weight,
            )
            if scoring is not None:
                task_output["scoring"] = scoring
                case_output["case_score"] += float(scoring.get("score", 0.0))
                case_output["case_scored_max"] += float(scoring.get("max_score", 0.0))

            case_output["task_outputs"].append(task_output)

        cases.append(case_output)

    total_score = float(sum(case.get("case_score", 0.0) for case in cases))
    total_scored_max = float(sum(case.get("case_scored_max", 0.0) for case in cases))
    return {
        "status": "success",
        "mode": "mock" if args.mock else "qwen",
        "model": args.model,
        "base_url": args.base_url,
        "case_count": len(cases),
        "total_score": total_score,
        "total_scored_max": total_scored_max,
        "scored_modules": ["doc_qa", "data_qa"],
        "cases": cases,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate and score Part 2 public test answers with Qwen.")
    parser.add_argument("--cases-dir", type=Path, default=DEFAULT_CASES_DIR)
    parser.add_argument("--cases-zip", type=Path, default=DEFAULT_CASES_ZIP)
    parser.add_argument("--extract-dir", type=Path, default=None)
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--train-csv", type=Path, default=DEFAULT_TRAIN_CSV)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--base-url", default=os.getenv("QWEN_BASE_URL", DEFAULT_QWEN_BASE_URL))
    parser.add_argument("--model", default=os.getenv("QWEN_MODEL", DEFAULT_QWEN_MODEL))
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--temperature", type=float, default=0.1)
    parser.add_argument("--max-corpus-chars", type=int, default=50000)
    parser.add_argument("--similarity-threshold", type=float, default=DEFAULT_SIMILARITY_THRESHOLD)
    parser.add_argument("--unsupported-ratio-threshold", type=float, default=DEFAULT_UNSUPPORTED_RATIO_THRESHOLD)
    parser.add_argument("--answer-keyword-weight", type=float, default=DEFAULT_ANSWER_KEYWORD_WEIGHT)
    parser.add_argument("--answer-similarity-weight", type=float, default=DEFAULT_ANSWER_SIMILARITY_WEIGHT)
    parser.add_argument("--mock", action="store_true", help="Do not call Qwen; use gold answers to test the runner.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    summary = evaluate_with_qwen(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved Qwen Part 2 test answers to {args.output}")
    print(f"Total scored: {summary['total_score']:.4f} / {summary['total_scored_max']:.4f}")


if __name__ == "__main__":
    main()
