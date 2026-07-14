"""
eval_part1_prediction.py

第一部分：预测 Pipeline MCP 自动评测脚本。

功能：
1. 调用参赛者提交的预测 Pipeline MCP，或直接读取已有 result.csv；
2. 校验 result.csv 格式；
3. 使用 hidden/label.csv 计算 RMSPE；
4. 输出 metrics.json；
5. 可选：根据一批参赛者的 RMSPE 生成 0-40 归一化分数。

推荐用法一：直接评测已有 result.csv

python evaluator/eval_part1_prediction.py \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --result-csv outputs/result.csv \
  --output-json outputs/part1_metrics.json

推荐用法二：调用 HTTP MCP / API 形式的预测服务

python evaluator/eval_part1_prediction.py \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --predict-url http://127.0.0.1:8000/predict_sales_pipeline \
  --prediction-output-dir outputs/part1_prediction \
  --output-json outputs/part1_metrics.json

说明：
- 本脚本默认使用 unlabelled.csv 命名；
- 若你的工具实际使用 result.csv 作为输出文件，脚本会自动读取；
- 若 HTTP 服务返回 result_csv_path，则脚本会优先读取该路径；
- 若 HTTP 服务直接返回 predictions 列表，也可被解析。
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


REQUIRED_RESULT_COLUMNS = ["Id", "Sales"]


def rmspe(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Root Mean Squared Percentage Error. Ignore rows with y_true == 0."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    mask = y_true != 0
    if mask.sum() == 0:
        raise ValueError("RMSPE cannot be computed because all y_true values are zero.")

    return float(np.sqrt(np.mean(np.square((y_true[mask] - y_pred[mask]) / y_true[mask]))))


def load_csv(path: Path, name: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"{name} not found: {path}")
    return pd.read_csv(path)


def validate_result_format(
    input_df: pd.DataFrame,
    label_df: pd.DataFrame,
    result_df: pd.DataFrame,
    strict_column_order: bool = True,
) -> List[str]:
    """Return a list of validation error messages."""
    errors: List[str] = []

    for col in REQUIRED_RESULT_COLUMNS:
        if col not in result_df.columns:
            errors.append(f"result.csv missing required column: {col}")

    if strict_column_order and list(result_df.columns) != REQUIRED_RESULT_COLUMNS:
        errors.append(
            f"result.csv columns must be exactly {REQUIRED_RESULT_COLUMNS}, got {list(result_df.columns)}"
        )

    if len(result_df) != len(input_df):
        errors.append(f"row count mismatch: input={len(input_df)}, result={len(result_df)}")

    if "Id" in input_df.columns and "Id" in result_df.columns:
        input_ids = input_df["Id"].tolist()
        result_ids = result_df["Id"].tolist()
        if input_ids != result_ids:
            errors.append("Id order mismatch: result.csv must keep the same Id order as input unlabelled.csv")

    if "Id" in label_df.columns and "Id" in result_df.columns:
        label_ids = label_df["Id"].tolist()
        result_ids = result_df["Id"].tolist()
        if label_ids != result_ids:
            errors.append("Id mismatch: result.csv Id order must match hidden label.csv")

    if "Sales" in result_df.columns:
        sales = pd.to_numeric(result_df["Sales"], errors="coerce")
        if sales.isna().any():
            errors.append("Sales contains missing or non-numeric values")
        if (sales < 0).any():
            errors.append("Sales contains negative values")

    if "Sales" not in label_df.columns:
        errors.append("label.csv missing required column: Sales")

    return errors


def call_prediction_http(
    predict_url: str,
    input_csv_path: Path,
    output_dir: Path,
    timeout: int = 600,
) -> Dict[str, Any]:
    """
    Call a HTTP-style prediction endpoint.

    Expected request payload:
    {
      "input_csv_path": ".../hidden/unlabelled.csv",
      "output_dir": ".../outputs/"
    }

    Expected response examples:
    {
      "status": "success",
      "result_csv_path": ".../outputs/result.csv",
      "row_count": 41088,
      "message": ""
    }

    or:
    {
      "status": "success",
      "predictions": [{"Id": 1, "Sales": 4202.0}, ...]
    }
    """
    try:
        import requests
    except ImportError as exc:
        raise ImportError("requests is required when using --predict-url. Please install requests.") from exc

    payload = {
        "input_csv_path": str(input_csv_path),
        "output_dir": str(output_dir),
    }

    response = requests.post(predict_url, json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def resolve_result_from_response(response_json: Dict[str, Any], output_dir: Path) -> Path:
    """Resolve result.csv path from service response. Supports file path or predictions list."""
    if "result_csv_path" in response_json and response_json["result_csv_path"]:
        return Path(response_json["result_csv_path"])

    if "predictions" in response_json:
        pred_df = pd.DataFrame(response_json["predictions"])
        result_path = output_dir / "result.csv"
        output_dir.mkdir(parents=True, exist_ok=True)
        pred_df.to_csv(result_path, index=False)
        return result_path

    default_result = output_dir / "result.csv"
    if default_result.exists():
        return default_result

    raise ValueError(
        "Prediction response does not contain result_csv_path or predictions, "
        "and default output result.csv was not found."
    )


def evaluate_prediction(
    input_csv: Path,
    label_csv: Path,
    result_csv: Path,
    strict_column_order: bool = True,
) -> Dict[str, Any]:
    input_df = load_csv(input_csv, "input unlabelled.csv")
    label_df = load_csv(label_csv, "label.csv")
    result_df = load_csv(result_csv, "result.csv")

    errors = validate_result_format(
        input_df=input_df,
        label_df=label_df,
        result_df=result_df,
        strict_column_order=strict_column_order,
    )

    metrics: Dict[str, Any] = {
        "status": "failed" if errors else "success",
        "errors": errors,
        "input_csv": str(input_csv),
        "label_csv": str(label_csv),
        "result_csv": str(result_csv),
        "row_count_input": int(len(input_df)),
        "row_count_result": int(len(result_df)),
        "rmspe": None,
        "rmse": None,
        "mae": None,
    }

    if errors:
        return metrics

    y_true = pd.to_numeric(label_df["Sales"], errors="coerce").to_numpy(dtype=float)
    y_pred = pd.to_numeric(result_df["Sales"], errors="coerce").to_numpy(dtype=float)

    metrics["rmspe"] = rmspe(y_true, y_pred)
    metrics["rmse"] = float(np.sqrt(np.mean(np.square(y_true - y_pred))))
    metrics["mae"] = float(np.mean(np.abs(y_true - y_pred)))
    metrics["sales_pred_min"] = float(np.min(y_pred))
    metrics["sales_pred_max"] = float(np.max(y_pred))
    metrics["sales_pred_mean"] = float(np.mean(y_pred))

    return metrics


def normalize_part1_scores(metrics_files: List[Path], output_csv: Path, max_score: float = 40.0) -> pd.DataFrame:
    """
    Normalize multiple participants' RMSPE into scores.

    Required metrics JSON fields:
    - participant_id, optional
    - rmspe
    - status
    """
    rows = []
    for path in metrics_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        participant_id = data.get("participant_id", path.stem)
        rows.append({
            "participant_id": participant_id,
            "metrics_file": str(path),
            "status": data.get("status"),
            "rmspe": data.get("rmspe"),
        })

    df = pd.DataFrame(rows)
    valid = df[(df["status"] == "success") & df["rmspe"].notna()].copy()

    df["part1_score"] = 0.0
    if len(valid) == 0:
        output_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_csv, index=False)
        return df

    min_rmspe = valid["rmspe"].min()
    max_rmspe = valid["rmspe"].max()

    if math.isclose(min_rmspe, max_rmspe):
        df.loc[valid.index, "part1_score"] = max_score
    else:
        df.loc[valid.index, "part1_score"] = (
            (max_rmspe - valid["rmspe"]) / (max_rmspe - min_rmspe) * max_score
        )

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_csv, index=False)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Part 1 Sales Forecasting Pipeline MCP outputs.")

    parser.add_argument("--input-csv", type=Path, default=Path("organizer/private/hidden/unlabelled.csv"))
    parser.add_argument("--label-csv", type=Path, default=Path("organizer/private/hidden/label.csv"))
    parser.add_argument("--result-csv", type=Path, default=None, help="Existing result.csv path. If provided, skip HTTP call.")
    parser.add_argument("--predict-url", type=str, default=None, help="HTTP endpoint for prediction pipeline.")
    parser.add_argument("--prediction-output-dir", type=Path, default=Path("outputs/part1_prediction"))
    parser.add_argument("--output-json", type=Path, default=Path("outputs/part1_metrics.json"))
    parser.add_argument("--participant-id", type=str, default=None)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--allow-extra-columns", action="store_true", help="Allow result.csv to contain extra columns.")
    parser.add_argument("--normalize", nargs="*", type=Path, help="Optional metrics JSON files to normalize.")
    parser.add_argument("--normalized-output-csv", type=Path, default=Path("outputs/part1_scores.csv"))

    args = parser.parse_args()

    if args.normalize:
        normalize_part1_scores(args.normalize, args.normalized_output_csv)
        print(f"Saved normalized scores to {args.normalized_output_csv}")
        return

    if args.result_csv is None and args.predict_url is None:
        parser.error("Either --result-csv or --predict-url must be provided.")

    result_csv = args.result_csv

    if result_csv is None:
        response_json = call_prediction_http(
            predict_url=args.predict_url,
            input_csv_path=args.input_csv,
            output_dir=args.prediction_output_dir,
            timeout=args.timeout,
        )
        result_csv = resolve_result_from_response(response_json, args.prediction_output_dir)

    metrics = evaluate_prediction(
        input_csv=args.input_csv,
        label_csv=args.label_csv,
        result_csv=result_csv,
        strict_column_order=not args.allow_extra_columns,
    )

    if args.participant_id:
        metrics["participant_id"] = args.participant_id

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(metrics, ensure_ascii=False, indent=2))

    if metrics["status"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    main()
