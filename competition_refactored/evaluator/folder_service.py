"""HTTP wrapper for the fixed-format submission-folder evaluator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from evaluator.folder_evaluator import PROJECT_ROOT, evaluate_submission, load_config, write_json


app = FastAPI(title="Submission Folder Evaluator", version="1.0.0")


class EvaluateFolderRequest(BaseModel):
    submission_dir: str = Field(description="固定格式答案文件夹；相对路径以重构项目根目录为基准")
    config_path: str = "organizer/config/folder_evaluation.json"
    output_path: str | None = None


def resolve_path(value: str) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "success", "message": "submission folder evaluator is ready"}


@app.post("/evaluate")
def evaluate(request: EvaluateFolderRequest) -> dict[str, Any]:
    try:
        config = load_config(resolve_path(request.config_path))
        result = evaluate_submission(resolve_path(request.submission_dir), config)
        if request.output_path:
            write_json(resolve_path(request.output_path), result)
        return result
    except Exception as exc:  # Return a reviewable error instead of an HTTP 500.
        return {"status": "failed", "message": str(exc)}

