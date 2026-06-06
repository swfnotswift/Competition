"""
End-to-end smoke test for Dify competition support files.

This test does not require a Dify API key. It validates the local baseline
tools and the evaluator path that Dify participants are expected to satisfy.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import yaml


ROOT_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = ROOT_DIR.parent

sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(PROJECT_DIR))

from dify_support.baseline_service import (  # noqa: E402
    PredictRequest,
    QuestionRequest,
    ReportRequest,
    data_qa,
    doc_qa,
    health,
    predict_sales_pipeline,
    visualize,
    generate_report_mock,
)
from evaluator.eval_part1_prediction import evaluate_prediction  # noqa: E402


def main() -> None:
    output_dir = ROOT_DIR / "outputs" / "smoke_test"
    output_dir.mkdir(parents=True, exist_ok=True)

    openapi_path = ROOT_DIR / "dify_support" / "openapi_tools.yaml"
    openapi = yaml.safe_load(openapi_path.read_text(encoding="utf-8"))
    required_operations = {
        "predict_sales_pipeline",
        "doc_qa",
        "data_qa",
        "visualize",
        "generate_report_mock",
    }
    operations = {
        method_def.get("operationId")
        for path_def in openapi["paths"].values()
        for method_def in path_def.values()
        if isinstance(method_def, dict)
    }
    missing = sorted(required_operations - operations)
    if missing:
        raise AssertionError(f"OpenAPI spec missing operations: {missing}")

    assert health()["status"] == "success"

    predict_json = predict_sales_pipeline(
        PredictRequest(
            input_csv_path=str(ROOT_DIR / "hidden" / "unlabelled.csv"),
            output_dir=str(output_dir / "part1"),
            train_csv_path=str(ROOT_DIR / "source_data" / "train.csv"),
        )
    )
    assert predict_json["status"] == "success", predict_json
    result_csv = Path(predict_json["result_csv_path"])
    assert result_csv.exists(), result_csv
    result_df = pd.read_csv(result_csv)
    assert list(result_df.columns) == ["Id", "Sales"]

    metrics = evaluate_prediction(
        input_csv=ROOT_DIR / "hidden" / "unlabelled.csv",
        label_csv=ROOT_DIR / "hidden" / "label.csv",
        result_csv=result_csv,
    )
    assert metrics["status"] == "success", metrics

    doc = doc_qa(QuestionRequest(question="第一部分评价指标是什么？"))
    data = data_qa(QuestionRequest(question="训练集中平均销售额是多少？"))
    chart = visualize(
        QuestionRequest(
            question="生成销售额分布图",
            csv_path=str(ROOT_DIR / "source_data" / "train.csv"),
            output_dir=str(output_dir / "charts"),
        )
    )
    report = generate_report_mock(ReportRequest(output_dir=str(output_dir / "report")))
    for response in [doc, data, chart, report]:
        assert response["status"] == "success", response

    summary = {
        "status": "success",
        "checked": [
            "OpenAPI operation ids",
            "baseline prediction endpoint",
            "part1 evaluator integration",
            "doc_qa endpoint",
            "data_qa endpoint",
            "visualize endpoint",
            "mock agent endpoint",
        ],
        "part1_metrics": metrics,
        "output_dir": str(output_dir),
    }
    summary_path = output_dir / "smoke_test_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
