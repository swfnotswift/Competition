"""
eval_service.py

统一评测服务入口，将三个部分的评测接口挂载在同一端口下。

启动：
    python -m uvicorn evaluator.eval_service:app --host 127.0.0.1 --port 8010

路由前缀：
    /part1  →  eval_part1_service（预测 Pipeline 评测）
    /part2  →  eval_part2_service（技能接口评测）
    /part3  →  part3_report_evaluator/report_eval_service（报告评测）
    /folder →  folder_service（固定格式答案文件夹评测）

示例：
    GET  http://127.0.0.1:8010/health
    GET  http://127.0.0.1:8010/part1/health
    POST http://127.0.0.1:8010/part1/evaluate
    POST http://127.0.0.1:8010/part1/normalize
    GET  http://127.0.0.1:8010/part2/health
    POST http://127.0.0.1:8010/part2/evaluate
    GET  http://127.0.0.1:8010/part3/health
    POST http://127.0.0.1:8010/part3/evaluate_report
    POST http://127.0.0.1:8010/part3/evaluate_text
    POST http://127.0.0.1:8010/folder/evaluate
"""

from __future__ import annotations

from typing import Any

try:
    from fastapi import FastAPI
except ImportError as exc:
    raise RuntimeError("fastapi is not installed. Run: pip install fastapi uvicorn") from exc

from evaluator.eval_part1_service import app as part1_app
from evaluator.eval_part2_service import app as part2_app
from evaluator.folder_service import app as folder_app
from evaluator.part3_report_evaluator.report_eval_service import app as part3_app

app = FastAPI(
    title="评测系统统一入口",
    version="1.0.0",
    description="Part 1 / Part 2 / Part 3 评测接口统一挂载，单端口访问。",
)

app.mount("/part1", part1_app)
app.mount("/part2", part2_app)
app.mount("/part3", part3_app)
app.mount("/folder", folder_app)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "success",
        "message": "eval service is ready",
        "parts": {
            "part1": "/part1",
            "part2": "/part2",
            "part3": "/part3",
            "folder": "/folder",
        },
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("evaluator.eval_service:app", host="127.0.0.1", port=8010, reload=False)
