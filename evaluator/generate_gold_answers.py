import argparse
import json
from pathlib import Path

import pandas as pd


def safe_float(x):
    if pd.isna(x):
        return None
    return float(x)


def safe_int(x):
    if pd.isna(x):
        return None
    return int(x)


def generate_answers(train_csv: Path):
    df = pd.read_csv(train_csv)
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"])

    answers = {}

    max_row = df.loc[df["Sales"].idxmax()]
    answers["max_sales_row"] = {
        "Id": safe_int(max_row["Id"]),
        "Store": safe_int(max_row["Store"]),
        "Date": str(max_row["Date"].date()) if "Date" in df.columns else str(max_row.get("Date", "")),
        "Sales": safe_float(max_row["Sales"])
    }

    answers["dataset_summary_with_date_range"] = {
        "row_count": int(len(df)),
        "store_count": int(df["Store"].nunique()),
        "date_min": str(df["Date"].min().date()) if "Date" in df.columns else None,
        "date_max": str(df["Date"].max().date()) if "Date" in df.columns else None
    }

    closed_count = int((df["Open"].fillna(1) == 0).sum())
    answers["closed_store_count_ratio"] = {
        "closed_count": closed_count,
        "total_count": int(len(df)),
        "closed_ratio": closed_count / len(df) if len(df) > 0 else None
    }

    promo_stats = df.groupby("Promo")["Sales"].mean().to_dict()
    mean_promo0 = safe_float(promo_stats.get(0))
    mean_promo1 = safe_float(promo_stats.get(1))
    uplift_ratio = None
    if mean_promo0 not in (None, 0) and mean_promo1 is not None:
        uplift_ratio = (mean_promo1 - mean_promo0) / mean_promo0
    answers["promo_comparison"] = {
        "mean_sales_promo_0": mean_promo0,
        "mean_sales_promo_1": mean_promo1,
        "uplift_ratio": uplift_ratio
    }

    df_tmp = df.copy()
    df_tmp["Month"] = df_tmp["Date"].dt.to_period("M").astype(str)
    top10 = (
        df_tmp.groupby(["Store", "Month"], as_index=False)["Sales"]
        .mean()
        .rename(columns={"Sales": "avg_sales"})
        .sort_values("avg_sales", ascending=False)
        .head(10)
    )
    answers["top10_store_month_avg_sales"] = [
        {
            "Store": safe_int(row["Store"]),
            "Month": row["Month"],
            "avg_sales": safe_float(row["avg_sales"])
        }
        for _, row in top10.iterrows()
    ]

    answers["dataset_summary"] = {
        "row_count": int(len(df)),
        "store_count": int(df["Store"].nunique())
    }

    answers["avg_sales_by_store_type"] = {
        str(k): safe_float(v) for k, v in df.groupby("StoreType")["Sales"].mean().to_dict().items()
    }

    missing_counts = df.isna().sum().sort_values(ascending=False).head(3)
    answers["missing_top3"] = [
        {"field": str(k), "missing_count": int(v)} for k, v in missing_counts.items()
    ]

    return answers


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-csv", required=True, help="Path to train.csv")
    parser.add_argument("--output", required=True, help="Path to output gold_answers.json")
    args = parser.parse_args()

    answers = generate_answers(Path(args.train_csv))
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(answers, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved gold answers to {out_path}")


if __name__ == "__main__":
    main()
