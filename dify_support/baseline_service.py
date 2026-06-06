"""
Baseline HTTP tools for the Sales Forecasting Agent Competition.

This service is intentionally simple. It gives organizers and participants a
working Dify-compatible tool server that can be imported through OpenAPI and
used to smoke-test the competition workflow.
"""

from __future__ import annotations

import json
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI
from pydantic import BaseModel, Field


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TRAIN_CSV = ROOT_DIR / "source_data" / "train.csv"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "outputs" / "baseline"


app = FastAPI(
    title="Sales Forecasting Competition Dify Tools",
    version="1.0.0",
    description=(
        "Reference HTTP tools for Dify OpenAPI import. "
        "Participants can replace this baseline with their own implementation."
    ),
)


class PredictRequest(BaseModel):
    input_csv_path: str | None = Field(default=None, description="Path to unlabelled.csv")
    output_dir: str | None = Field(default=None, description="Directory for result.csv")
    train_csv_path: str | None = Field(default=None, description="Optional training CSV path")

    # Backward-compatible aliases used by early docs.
    input_path: str | None = None
    output_dir_path: str | None = None


class QuestionRequest(BaseModel):
    question: str
    corpus_dir: str | None = None
    csv_path: str | None = None
    output_dir: str | None = None


class ReportRequest(BaseModel):
    requirement_doc_path: str | None = None
    template_doc_path: str | None = None
    overview_path: str | None = None
    data_schema_path: str | None = None
    train_csv_path: str | None = None
    unlabelled_csv_path: str | None = None
    output_dir: str | None = None
    tool_endpoints: dict[str, str] | None = None


def _resolve_path(path: str | None, default: Path | None = None) -> Path:
    if path:
        p = Path(path)
        resolved = p if p.is_absolute() else (ROOT_DIR / p).resolve()
        if resolved.exists():
            return resolved
        fallback_map = {
            "data/train.csv": ROOT_DIR / "source_data" / "train.csv",
            "data/unlabelled.csv": ROOT_DIR / "source_data" / "unlabelled.csv",
            "corpus": ROOT_DIR / "public",
            "corpus/": ROOT_DIR / "public",
        }
        normalized = path.replace("\\", "/")
        if normalized in fallback_map:
            return fallback_map[normalized].resolve()
        return resolved
    if default is None:
        raise ValueError("Path is required.")
    return default.resolve()


def _load_train(train_csv_path: str | None) -> pd.DataFrame:
    train_path = _resolve_path(train_csv_path, DEFAULT_TRAIN_CSV)
    if not train_path.exists():
        raise FileNotFoundError(f"train.csv not found: {train_path}")
    return pd.read_csv(train_path)


def _normalise_date_features(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    date = pd.to_datetime(result.get("Date"), errors="coerce")
    result["month"] = date.dt.month.fillna(0).astype(int)
    result["day"] = date.dt.day.fillna(0).astype(int)
    return result


def _baseline_predict(input_df: pd.DataFrame, train_df: pd.DataFrame) -> pd.Series:
    """Store-level median baseline with light adjustments for open/promo fields."""
    train_df = _normalise_date_features(train_df)
    input_df = _normalise_date_features(input_df)

    global_median = float(train_df.loc[train_df["Sales"] > 0, "Sales"].median())
    by_store = train_df.groupby("Store")["Sales"].median()
    by_store_month = train_df.groupby(["Store", "month"])["Sales"].median()

    predictions: list[float] = []
    for row in input_df.itertuples(index=False):
        store = getattr(row, "Store", None)
        month = getattr(row, "month", 0)
        open_value = getattr(row, "Open", 1)
        promo = getattr(row, "Promo", 0)

        if pd.notna(open_value) and int(open_value) == 0:
            predictions.append(0.0)
            continue

        value = None
        key = (store, month)
        if key in by_store_month.index:
            value = by_store_month.loc[key]
        elif store in by_store.index:
            value = by_store.loc[store]
        else:
            value = global_median

        value = float(value)
        if pd.notna(promo) and int(promo) == 1:
            value *= 1.08

        predictions.append(max(0.0, value))

    return pd.Series(predictions, name="Sales")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "success", "message": "baseline tools are ready"}


@app.post("/predict_sales_pipeline")
def predict_sales_pipeline(payload: PredictRequest) -> dict[str, Any]:
    input_path = _resolve_path(payload.input_csv_path or payload.input_path)
    output_dir = _resolve_path(payload.output_dir or payload.output_dir_path, DEFAULT_OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not input_path.exists():
        return {"status": "failed", "result_csv_path": "", "row_count": 0, "message": f"input not found: {input_path}"}

    input_df = pd.read_csv(input_path)
    if "Id" not in input_df.columns:
        return {"status": "failed", "result_csv_path": "", "row_count": 0, "message": "input csv missing Id column"}

    train_df = _load_train(payload.train_csv_path)
    result_df = pd.DataFrame({"Id": input_df["Id"], "Sales": _baseline_predict(input_df, train_df)})
    result_path = output_dir / "result.csv"
    result_df.to_csv(result_path, index=False)

    return {
        "status": "success",
        "result_csv_path": str(result_path),
        "row_count": int(len(result_df)),
        "message": "baseline prediction completed",
    }


@app.post("/doc_qa")
def doc_qa(payload: QuestionRequest) -> dict[str, Any]:
    question = payload.question.strip()
    corpus_dir = _resolve_path(payload.corpus_dir, ROOT_DIR / "public")
    snippets: list[dict[str, str]] = []

    if corpus_dir.exists():
        tokens = [t for t in re.split(r"\W+", question.lower()) if len(t) >= 2]
        for path in sorted(corpus_dir.glob("*")):
            if path.suffix.lower() not in {".md", ".txt"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            score = sum(text.lower().count(t) for t in tokens)
            if score > 0:
                snippets.append({"source": path.name, "text": text[:500]})

    if "预测目标" in question or "目标字段" in question:
        answer = "本赛题的预测目标字段是 Sales，表示门店在某一天的销售额。"
    elif "哪两列" in question or "结果文件" in question:
        answer = "预测结果文件 result.csv 必须包含 Id 和 Sales 两列。"
    elif "store.csv" in question.lower():
        answer = "不需要额外合并 store.csv；当前赛题数据已经包含 StoreType、Assortment、CompetitionDistance 等门店属性字段。"
    elif "rmspe" in question.lower() or "评价" in question or "指标" in question:
        answer = "第一部分销售额预测使用 RMSPE 作为评价指标，RMSPE 越低表示预测效果越好。"
    elif "提交" in question:
        answer = "参赛者需要提交预测 Pipeline、Skills/MCP 工具集合、Dify 智能体应用和运行说明。"
    else:
        answer = "已检索赛题公开材料，请结合 evidence 字段核对答案。"

    return {"status": "success", "answer": answer, "evidence": snippets[:3], "message": ""}


@app.post("/data_qa")
def data_qa(payload: QuestionRequest) -> dict[str, Any]:
    csv_path = _resolve_path(payload.csv_path, DEFAULT_TRAIN_CSV)
    df = pd.read_csv(csv_path)
    question = payload.question

    if "Sales" not in df.columns:
        return {"status": "failed", "answer": "", "result": {}, "message": "csv missing Sales column"}

    sales = pd.to_numeric(df["Sales"], errors="coerce")
    result: dict[str, Any] = {
        "row_count": int(len(df)),
        "sales_mean": float(sales.mean()),
        "sales_max": float(sales.max()),
        "sales_min": float(sales.min()),
    }

    if "多少条" in question or "不同门店" in question:
        result["store_count"] = int(df["Store"].nunique()) if "Store" in df.columns else None
        answer = f"train.csv 共有 {result['row_count']} 条样本，不同门店数量为 {result['store_count']}。"
    elif "StoreType" in question and "平均" in question:
        grouped = df.groupby("StoreType")["Sales"].mean().to_dict()
        result["avg_sales_by_store_type"] = {str(k): float(v) for k, v in grouped.items()}
        answer = f"不同 StoreType 的平均 Sales 为：{result['avg_sales_by_store_type']}。"
    elif "缺失值" in question:
        missing = df.isna().sum().sort_values(ascending=False)
        result["missing_values"] = {str(k): int(v) for k, v in missing.items()}
        result["missing_top3"] = {str(k): int(v) for k, v in missing.head(3).items()}
        answer = f"缺失值最多的前三个字段为：{result['missing_top3']}。"
    elif "最大" in question or "max" in question.lower():
        idx = int(sales.idxmax())
        row = df.loc[idx].to_dict()
        answer = f"训练集中最大销售额为 {result['sales_max']}，对应 Id={row.get('Id')}。"
        result["max_row"] = row
    elif "平均" in question or "mean" in question.lower():
        answer = f"训练集 Sales 平均值为 {result['sales_mean']:.2f}。"
    else:
        answer = f"训练集共 {result['row_count']} 行，Sales 均值为 {result['sales_mean']:.2f}。"

    return {"status": "success", "answer": answer, "calculation": "pandas descriptive statistics", "result": result, "message": ""}


@app.post("/visualize")
def visualize(payload: QuestionRequest) -> dict[str, Any]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    csv_path = _resolve_path(payload.csv_path, DEFAULT_TRAIN_CSV)
    output_dir = _resolve_path(payload.output_dir, DEFAULT_OUTPUT_DIR / "charts")
    output_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(csv_path)
    if "Sales" not in df.columns:
        return {"status": "failed", "image_path": "", "message": "csv missing Sales column"}

    fig, ax = plt.subplots(figsize=(8, 4.5))
    question = payload.question
    if "CompetitionDistance" in question and "Sales" in df.columns and "CompetitionDistance" in df.columns:
        ax.scatter(df["CompetitionDistance"], df["Sales"], s=8, alpha=0.3)
        ax.set_title("CompetitionDistance vs Sales")
        ax.set_xlabel("CompetitionDistance")
        ax.set_ylabel("Sales")
        chart_type = "scatter"
    elif "DayOfWeek" in question and "DayOfWeek" in df.columns:
        df.groupby("DayOfWeek")["Sales"].mean().plot(kind="bar", ax=ax)
        ax.set_title("Average Sales by DayOfWeek")
        ax.set_xlabel("DayOfWeek")
        ax.set_ylabel("Average Sales")
        chart_type = "bar"
    elif "Promo" in question and "Promo" in df.columns:
        df.groupby("Promo")["Sales"].mean().plot(kind="bar", ax=ax)
        ax.set_title("Average Sales by Promo")
        ax.set_xlabel("Promo")
        ax.set_ylabel("Average Sales")
        chart_type = "bar"
    elif "Date" in df.columns and ("趋势" in question or "time" in question.lower()):
        tmp = df.copy()
        tmp["Date"] = pd.to_datetime(tmp["Date"], errors="coerce")
        series = tmp.groupby("Date")["Sales"].mean().sort_index()
        series.plot(ax=ax)
        ax.set_title("Average Sales Trend")
        ax.set_xlabel("Date")
        ax.set_ylabel("Average Sales")
        chart_type = "line"
    else:
        df["Sales"].hist(ax=ax, bins=40)
        ax.set_title("Sales Distribution")
        ax.set_xlabel("Sales")
        ax.set_ylabel("Count")
        chart_type = "histogram"

    image_path = output_dir / f"chart_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
    fig.tight_layout()
    fig.savefig(image_path)
    plt.close(fig)

    return {
        "status": "success",
        "image_path": str(image_path),
        "chart_type": chart_type,
        "summary": "chart generated by baseline visualize tool",
        "message": "",
    }


@app.post("/generate_report_mock")
def generate_report_mock(payload: ReportRequest) -> dict[str, Any]:
    output_dir = _resolve_path(payload.output_dir, DEFAULT_OUTPUT_DIR / "report")
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "baseline_report.md"
    run_log_path = output_dir / "run_log.json"
    report_path.write_text(
        "\n".join(
            [
                "# 销售额预测研究报告",
                "",
                "## 任务理解",
                "本报告由 baseline mock agent 生成，用于验证评测链路。",
                "",
                "## 工具调用说明",
                "真实参赛作品应由 Dify Workflow 调用预测、问答和可视化工具。",
            ]
        ),
        encoding="utf-8",
    )
    run_log_path.write_text(
        json.dumps(
            {
                "tool_calls": [
                    {"tool": "predict_sales_pipeline", "status": "expected"},
                    {"tool": "doc_qa", "status": "expected"},
                    {"tool": "data_qa", "status": "expected"},
                    {"tool": "visualize", "status": "expected"},
                ]
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "status": "success",
        "report_path": str(report_path),
        "assets_dir": str(output_dir),
        "run_log_path": str(run_log_path),
        "message": "mock report generated",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8001)
