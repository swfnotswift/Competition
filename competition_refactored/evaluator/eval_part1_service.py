"""
eval_part1_service.py

Part 1 评测 HTTP 服务。将 eval_part1_prediction.py 的核心逻辑封装为 FastAPI 接口。

启动：
    python -m uvicorn evaluator.eval_part1_service:app --host 127.0.0.1 --port 8011

接口：
    GET  /health
    POST /evaluate        — 评测 result.csv（文件路径或调用选手预测服务）
    POST /normalize       — 批量归一化多个选手的 RMSPE 分数
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

try:
    from fastapi import FastAPI
except ImportError:
    FastAPI = None  # type: ignore[assignment,misc]

from evaluator.eval_part1_prediction import (
    call_prediction_http,
    evaluate_prediction,
    normalize_part1_scores,
    resolve_result_from_response,
)

ROOT_DIR = Path(__file__).parent.parent


def resolve_path(path: str | None) -> Path | None:
    if not path:
        return None
    p = Path(path)
    return p if p.is_absolute() else (ROOT_DIR / p).resolve()


class EvaluateRequest(BaseModel):
    result_csv_path: str | None = Field(default=None, description="已有 result.csv 路径，与 predict_url 二选一")
    predict_url: str | None = Field(default=None, description="选手预测服务地址，如 http://127.0.0.1:8000/predict_sales_pipeline")
    input_csv_path: str = Field(default="organizer/private/hidden/unlabelled.csv", description="待预测输入 CSV 路径")
    label_csv_path: str = Field(default="organizer/private/hidden/label.csv", description="隐藏标签 CSV 路径")
    output_path: str | None = Field(default=None, description="评测结果 JSON 输出路径（可选）")
    participant_id: str | None = Field(default=None, description="选手 ID，写入结果 JSON")
    allow_extra_columns: bool = Field(default=False, description="是否允许 result.csv 含额外列")
    timeout_seconds: int = Field(default=600, description="调用预测服务超时秒数")


class NormalizeRequest(BaseModel):
    metrics_paths: list[str] = Field(description="各选手 metrics JSON 文件路径列表")
    output_csv_path: str = Field(default="outputs/part1/normalized_scores.csv", description="归一化结果 CSV 输出路径")
    max_score: float = Field(default=40.0, description="满分值")


class MissingFastAPIApp:
    def get(self, _path: str):
        return lambda func: func

    def post(self, _path: str):
        return lambda func: func

    def __call__(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("fastapi is not installed. Install requirements.txt to run the HTTP service.")


app = (
    FastAPI(
        title="Part1 Prediction Evaluator",
        version="1.0.0",
        description="Evaluates Part 1 sales forecasting pipeline by computing RMSPE against hidden labels.",
    )
    if FastAPI is not None
    else MissingFastAPIApp()
)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "success", "message": "part1 prediction evaluator is ready"}


@app.post("/evaluate")
def evaluate(request: EvaluateRequest) -> dict[str, Any]:
    if not request.result_csv_path and not request.predict_url:
        return {"status": "failed", "message": "result_csv_path 和 predict_url 必须提供其中一个"}

    input_csv = resolve_path(request.input_csv_path)
    label_csv = resolve_path(request.label_csv_path)

    if input_csv is None or not input_csv.exists():
        return {"status": "failed", "message": f"input_csv_path 不存在: {request.input_csv_path}"}
    if label_csv is None or not label_csv.exists():
        return {"status": "failed", "message": f"label_csv_path 不存在: {request.label_csv_path}"}

    result_csv: Path | None = resolve_path(request.result_csv_path)

    if result_csv is None and request.predict_url:
        output_dir = resolve_path("outputs/part1_prediction") or Path("outputs/part1_prediction")
        try:
            response_json = call_prediction_http(
                predict_url=request.predict_url,
                input_csv_path=input_csv,
                output_dir=output_dir,
                timeout=request.timeout_seconds,
            )
            result_csv = resolve_result_from_response(response_json, output_dir)
        except Exception as exc:
            return {"status": "failed", "message": f"调用预测服务失败: {exc}"}

    if result_csv is None or not result_csv.exists():
        return {"status": "failed", "message": f"result_csv_path 不存在: {result_csv}"}

    try:
        metrics = evaluate_prediction(
            input_csv=input_csv,
            label_csv=label_csv,
            result_csv=result_csv,
            strict_column_order=not request.allow_extra_columns,
        )
    except Exception as exc:
        return {"status": "failed", "message": f"评测出错: {exc}"}

    if request.participant_id:
        metrics["participant_id"] = request.participant_id

    if request.output_path:
        out = resolve_path(request.output_path)
        if out:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    return metrics


@app.post("/normalize")
def normalize(request: NormalizeRequest) -> dict[str, Any]:
    paths = [resolve_path(p) for p in request.metrics_paths]
    missing = [str(p) for p in paths if p is None or not p.exists()]
    if missing:
        return {"status": "failed", "message": f"以下文件不存在: {missing}"}

    out_csv = resolve_path(request.output_csv_path) or Path(request.output_csv_path)
    try:
        df = normalize_part1_scores(
            metrics_files=[p for p in paths if p is not None],
            output_csv=out_csv,
            max_score=request.max_score,
        )
    except Exception as exc:
        return {"status": "failed", "message": f"归一化出错: {exc}"}

    return {
        "status": "success",
        "output_csv": str(out_csv),
        "rows": df.to_dict(orient="records"),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("evaluator.eval_part1_service:app", host="127.0.0.1", port=8011, reload=False)
