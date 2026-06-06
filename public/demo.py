import argparse
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import mean_squared_error


def rmspe(y_true, y_pred):
    """Root Mean Squared Percentage Error, ignoring zero-sales rows."""
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    mask = y_true != 0
    if mask.sum() == 0:
        raise ValueError("RMSPE cannot be computed because all y_true values are zero.")
    return np.sqrt(np.mean(np.square((y_true[mask] - y_pred[mask]) / y_true[mask])))


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create model features from already-merged sample files."""
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])

    df["Year"] = df["Date"].dt.year
    df["Month"] = df["Date"].dt.month
    df["Day"] = df["Date"].dt.day
    df["WeekOfYear"] = df["Date"].dt.isocalendar().week.astype(int)
    df["Quarter"] = df["Date"].dt.quarter
    df["IsMonthStart"] = df["Date"].dt.is_month_start.astype(int)
    df["IsMonthEnd"] = df["Date"].dt.is_month_end.astype(int)

    df["Open"] = df["Open"].fillna(1)
    df["CompetitionDistance"] = df["CompetitionDistance"].fillna(df["CompetitionDistance"].median())
    df["CompetitionOpenSinceMonth"] = df["CompetitionOpenSinceMonth"].fillna(0)
    df["CompetitionOpenSinceYear"] = df["CompetitionOpenSinceYear"].fillna(0)
    df["Promo2SinceWeek"] = df["Promo2SinceWeek"].fillna(0)
    df["Promo2SinceYear"] = df["Promo2SinceYear"].fillna(0)
    df["PromoInterval"] = df["PromoInterval"].fillna("None")

    df["CompetitionOpenSince"] = pd.to_datetime(
        df["CompetitionOpenSinceYear"].astype(int).astype(str)
        + "-"
        + df["CompetitionOpenSinceMonth"].astype(int).astype(str)
        + "-01",
        errors="coerce",
    )
    df["CompetitionDaysOpen"] = (
        (df["Date"] - df["CompetitionOpenSince"]).dt.days.fillna(0).clip(lower=0)
    )

    df["Promo2Since"] = pd.to_datetime(
        df["Promo2SinceYear"].astype(int).astype(str)
        + "-"
        + df["Promo2SinceWeek"].astype(int).astype(str)
        + "-1",
        format="%Y-%W-%w",
        errors="coerce",
    )
    df["Promo2Days"] = (df["Date"] - df["Promo2Since"]).dt.days.fillna(0).clip(lower=0)

    month_map = {
        1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
        7: "Jul", 8: "Aug", 9: "Sept", 10: "Oct", 11: "Nov", 12: "Dec"
    }
    df["Promo2Active"] = 0
    for month_num, month_name in month_map.items():
        active = (df["Month"] == month_num) & (df["PromoInterval"].astype(str).str.contains(month_name, na=False))
        df.loc[active, "Promo2Active"] = 1

    categorical_cols = ["StateHoliday", "StoreType", "Assortment", "PromoInterval"]
    for col in categorical_cols:
        df[col] = df[col].astype("category")

    return df


def split_train_valid_by_date(df: pd.DataFrame, valid_days: int = 42):
    """
    从 train.csv 内部按时间切分训练集和验证集。
    默认使用最后 42 天作为验证集，模拟 Rossmann 预测未来 6 周销售额的任务。
    """
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])

    unique_dates = sorted(df["Date"].unique())

    if len(unique_dates) <= valid_days:
        # 如果数据量太少，就用最后 20% 日期做验证集
        split_idx = int(len(unique_dates) * 0.8)
        valid_dates = unique_dates[split_idx:]
    else:
        valid_dates = unique_dates[-valid_days:]

    train_df = df[~df["Date"].isin(valid_dates)].copy()
    valid_df = df[df["Date"].isin(valid_dates)].copy()

    return train_df, valid_df


def train_and_predict(train_path: Path, unlabelled_path: Path, output_dir: Path):
    train_full_df = pd.read_csv(train_path)
    unlabeled_df = pd.read_csv(unlabelled_path)

    # 1. 从 train.csv 内部切分训练集和验证集
    train_df, valid_df = split_train_valid_by_date(train_full_df, valid_days=42)

    # 2. 特征工程
    train_df = add_features(train_df)
    valid_df = add_features(valid_df)
    unlabeled_df = add_features(unlabeled_df)

    features = [
        "Store",
        "DayOfWeek",
        "Open",
        "Promo",
        "StateHoliday",
        "SchoolHoliday",
        "Year",
        "Month",
        "Day",
        "WeekOfYear",
        "Quarter",
        "IsMonthStart",
        "IsMonthEnd",
        "CompetitionDistance",
        "CompetitionDaysOpen",
        "Promo2",
        "Promo2Days",
        "Promo2Active",
        "StoreType",
        "Assortment",
        "PromoInterval",
    ]

    categorical_features = [
        "StateHoliday",
        "StoreType",
        "Assortment",
        "PromoInterval",
    ]

    # 3. 只使用开店且销售额大于 0 的样本训练
    train_mask = (train_df["Open"] == 1) & (train_df["Sales"] > 0)
    X_train = train_df.loc[train_mask, features]
    y_train = np.log1p(train_df.loc[train_mask, "Sales"])

    # 4. 验证集同样只在销售额大于 0 的样本上计算 RMSPE
    valid_mask = (valid_df["Open"].fillna(1) == 1) & (valid_df["Sales"] > 0)
    X_valid = valid_df.loc[valid_mask, features]
    y_valid = valid_df.loc[valid_mask, "Sales"]

    lgb_train = lgb.Dataset(
        X_train,
        label=y_train,
        categorical_feature=categorical_features,
        free_raw_data=False,
    )

    lgb_valid = lgb.Dataset(
        X_valid,
        label=np.log1p(y_valid),
        categorical_feature=categorical_features,
        reference=lgb_train,
        free_raw_data=False,
    )

    params = {
        "objective": "regression",
        "metric": "rmse",
        "boosting_type": "gbdt",
        "learning_rate": 0.03,
        "num_leaves": 63,
        "max_depth": -1,
        "min_data_in_leaf": 30,
        "feature_fraction": 0.9,
        "bagging_fraction": 0.8,
        "bagging_freq": 5,
        "lambda_l1": 0.1,
        "lambda_l2": 0.1,
        "seed": 42,
        "verbosity": -1,
    }

    model = lgb.train(
        params,
        lgb_train,
        num_boost_round=3000,
        valid_sets=[lgb_train, lgb_valid],
        valid_names=["train", "valid"],
        callbacks=[
            lgb.early_stopping(stopping_rounds=200),
            lgb.log_evaluation(period=100),
        ],
    )

    # 5. 验证集预测
    valid_pred = np.expm1(
        model.predict(X_valid, num_iteration=model.best_iteration)
    )
    valid_pred = np.clip(valid_pred, a_min=0, a_max=None)

    valid_metrics = {
        "rmse": float(np.sqrt(mean_squared_error(y_valid, valid_pred))),
        "rmspe": float(rmspe(y_valid, valid_pred)),
        "best_iteration": int(model.best_iteration),
        "train_rows": int(len(train_df)),
        "valid_rows": int(len(valid_df)),
    }

    # 6. 保存验证集预测结果
    valid_prediction_df = valid_df.copy()

    if "Id" not in valid_prediction_df.columns:
        valid_prediction_df["Id"] = valid_prediction_df.index

    valid_prediction_df = valid_prediction_df[["Id", "Date", "Store", "Sales"]].copy()
    valid_prediction_df.rename(columns={"Sales": "ActualSales"}, inplace=True)

    valid_prediction_df["PredictedSales"] = 0.0
    valid_prediction_df.loc[valid_mask, "PredictedSales"] = valid_pred
    valid_prediction_df.loc[~valid_mask, "PredictedSales"] = 0.0

    # 7. 对 unlabelled.csv 预测
    X_unlabeled = unlabeled_df[features].copy()

    unlabeled_pred = np.expm1(
        model.predict(X_unlabeled, num_iteration=model.best_iteration)
    )
    unlabeled_pred = np.clip(unlabeled_pred, a_min=0, a_max=None)

    # 关店时销售额强制设为 0
    unlabeled_pred[unlabeled_df["Open"].fillna(1).to_numpy() == 0] = 0.0

    submission = pd.DataFrame({
        "Id": unlabeled_df["Id"],
        "Sales": unlabeled_pred,
    })

    # 8. 保存输出
    output_dir.mkdir(parents=True, exist_ok=True)

    valid_prediction_df.to_csv(output_dir / "valid_predictions.csv", index=False)
    submission.to_csv(output_dir / "submission.csv", index=False)
    pd.DataFrame([valid_metrics]).to_csv(output_dir / "metrics.csv", index=False)
    model.save_model(str(output_dir / "model.txt"))

    print(f"Validation RMSE:  {valid_metrics['rmse']:.4f}")
    print(f"Validation RMSPE: {valid_metrics['rmspe']:.6f}")
    print(f"Best iteration:   {valid_metrics['best_iteration']}")
    print(f"Train rows:       {valid_metrics['train_rows']}")
    print(f"Valid rows:       {valid_metrics['valid_rows']}")
    print(f"Saved: {output_dir / 'valid_predictions.csv'}")
    print(f"Saved: {output_dir / 'submission.csv'}")
    print(f"Saved: {output_dir / 'metrics.csv'}")
    print(f"Saved: {output_dir / 'model.txt'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train a Rossmann sales model on sample data and generate predictions.")
    parser.add_argument("--data-dir", required=True, help="Directory containing sample train.csv, test.csv, unlabelled.csv")
    parser.add_argument("--output-dir", required=True, help="Directory to save model and prediction outputs")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    train_and_predict(
        train_path=data_dir / "train.csv",
        unlabelled_path=data_dir / "unlabelled.csv",
        output_dir=Path(args.output_dir),
    )
