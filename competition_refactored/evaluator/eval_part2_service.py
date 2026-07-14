"""
eval_part2_service.py

Part 2 评测 HTTP 服务。将 eval_part2_http.py 的核心逻辑封装为 FastAPI 接口。

启动：
    python -m uvicorn evaluator.eval_part2_service:app --host 127.0.0.1 --port 8012

接口：
    GET  /health
    POST /evaluate        — 调用选手技能服务并按 gold_answers 评分
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

try:
    from fastapi import FastAPI
except ImportError:
    FastAPI = None  # type: ignore[assignment,misc]

from evaluator.eval_part2_http import (
    DEFAULT_ANSWER_KEYWORD_WEIGHT,
    DEFAULT_ANSWER_SIMILARITY_WEIGHT,
    DEFAULT_SIMILARITY_THRESHOLD,
    DEFAULT_UNSUPPORTED_RATIO_THRESHOLD,
    evaluate_cases,
    load_json,
    maybe_extract,
)

ROOT_DIR = Path(__file__).parent.parent


def resolve_path(path: str | None) -> Path | None:
    if not path:
        return None
    p = Path(path)
    return p if p.is_absolute() else (ROOT_DIR / p).resolve()


class EvaluateRequest(BaseModel):
    skill_server_url: str = Field(description="选手技能服务地址，如 http://127.0.0.1:8001")
    cases_dir: str | None = Field(default=None, description="题目目录路径（与 cases_zip 二选一）")
    cases_zip: str | None = Field(default=None, description="题目 ZIP 包路径（与 cases_dir 二选一）")
    extract_dir: str | None = Field(default=None, description="ZIP 解压目录，不填则解压到同名目录")
    gold_answers_path: str | None = Field(default=None, description="gold_answers.json 路径，不填则只评 doc_qa")
    output_path: str | None = Field(default=None, description="评测结果 JSON 输出路径（可选）")
    timeout_seconds: int = Field(default=300, description="调用选手服务超时秒数")
    similarity_threshold: float = Field(default=DEFAULT_SIMILARITY_THRESHOLD)
    unsupported_ratio_threshold: float = Field(default=DEFAULT_UNSUPPORTED_RATIO_THRESHOLD)
    answer_keyword_weight: float = Field(default=DEFAULT_ANSWER_KEYWORD_WEIGHT)
    answer_similarity_weight: float = Field(default=DEFAULT_ANSWER_SIMILARITY_WEIGHT)


class MissingFastAPIApp:
    def get(self, _path: str):
        return lambda func: func

    def post(self, _path: str):
        return lambda func: func

    def __call__(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("fastapi is not installed. Install requirements.txt to run the HTTP service.")


app = (
    FastAPI(
        title="Part2 Skills Evaluator",
        version="1.0.0",
        description="Evaluates Part 2 doc_qa and data_qa skill endpoints against gold answers.",
    )
    if FastAPI is not None
    else MissingFastAPIApp()
)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "success", "message": "part2 skills evaluator is ready"}


@app.post("/evaluate")
def evaluate(request: EvaluateRequest) -> dict[str, Any]:
    if not request.cases_dir and not request.cases_zip:
        return {"status": "failed", "message": "cases_dir 和 cases_zip 必须提供其中一个"}

    cases_zip = resolve_path(request.cases_zip)
    extract_dir = resolve_path(request.extract_dir)

    if cases_zip:
        if not cases_zip.exists():
            return {"status": "failed", "message": f"cases_zip 不存在: {request.cases_zip}"}
        cases_dir = maybe_extract(cases_zip, extract_dir)
    else:
        cases_dir = resolve_path(request.cases_dir)

    if cases_dir is None or not cases_dir.exists():
        return {"status": "failed", "message": f"cases_dir 不存在: {cases_dir}"}

    gold_answers: dict[str, Any] | None = None
    if request.gold_answers_path:
        gold_path = resolve_path(request.gold_answers_path)
        if gold_path is None or not gold_path.exists():
            return {"status": "failed", "message": f"gold_answers_path 不存在: {request.gold_answers_path}"}
        gold_answers = load_json(gold_path)

    try:
        outputs = evaluate_cases(
            cases_dir=cases_dir,
            base_url=request.skill_server_url,
            timeout=request.timeout_seconds,
            gold_answers=gold_answers,
            similarity_threshold=request.similarity_threshold,
            unsupported_ratio_threshold=request.unsupported_ratio_threshold,
            answer_keyword_weight=request.answer_keyword_weight,
            answer_similarity_weight=request.answer_similarity_weight,
        )
    except Exception as exc:
        return {"status": "failed", "message": f"评测出错: {exc}"}

    total_score = float(sum(case.get("case_score", 0.0) for case in outputs))
    total_scored_max = float(sum(case.get("case_scored_max", 0.0) for case in outputs))
    scored_modules = ["doc_qa", "data_qa"] if gold_answers is not None else ["doc_qa"]

    result = {
        "status": "success",
        "skill_server_url": request.skill_server_url,
        "case_count": len(outputs),
        "total_score": total_score,
        "total_scored_max": total_scored_max,
        "scored_modules": scored_modules,
        "cases": outputs,
    }

    if request.output_path:
        out = resolve_path(request.output_path)
        if out:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("evaluator.eval_part2_service:app", host="127.0.0.1", port=8012, reload=False)
