"""The LTV model: how much will a customer pay over the next 12 months?

Compared with a simple baseline: today's monthly revenue times 12, as if nobody ever left or changed plan.
"""

from datetime import date, timedelta

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

from app.ml.dataset import FEATURES, LTV_WINDOW_DAYS, Dataset
from app.ml.leaving import LABELS, Split

MRR = FEATURES.index("mrr")


def time_split(data: Dataset, as_of: date) -> Split:
    """Only snapshots at least a year old have a known 12-month answer."""
    known = sorted({d for d in data.snapshots if d + timedelta(days=LTV_WINDOW_DAYS) <= as_of})
    test_days, validation_days, train_days = known[-2:], known[-4:-2], known[:-4]
    pick = lambda days: data.where(np.isin(data.snapshots, days))
    return Split(
        pick(train_days), pick(validation_days), pick(test_days),
        f"Time-based: train {train_days[0]:%b %Y} to {train_days[-1]:%b %Y}, validate {validation_days[0]:%b} to {validation_days[-1]:%b %Y}, "
        f"test {test_days[0]:%b} to {test_days[-1]:%b %Y}",
    )


def baseline_predict(X: np.ndarray) -> np.ndarray:
    return X[:, MRR] * 12


def xgboost_model():
    return XGBRegressor(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9, random_state=42)


def scores(y: np.ndarray, p: np.ndarray) -> dict:
    return {
        "r2": round(float(r2_score(y, p)), 4),
        "mae": round(float(mean_absolute_error(y, p)), 2),
        "rmse": round(float(np.sqrt(mean_squared_error(y, p))), 2),
    }


def by_group(y: np.ndarray, p: np.ndarray, groups: int = 5) -> list[dict]:
    """Splits paying customers into groups by predicted value and compares averages."""
    order = np.argsort(p)
    names = ["Lowest", "Low", "Middle", "High", "Highest"]
    return [
        {"label": names[i], "predicted": round(float(p[part].mean()), 2), "actual": round(float(y[part].mean()), 2)}
        for i, part in enumerate(np.array_split(order, groups))
    ]


def train(data: Dataset, as_of: date) -> dict:
    split = time_split(data, as_of)
    y_train, y_test = split.train.revenue_next_12m, split.test.revenue_next_12m
    model = xgboost_model().fit(split.train.X, y_train)
    predicted = np.clip(model.predict(split.test.X), 0, None)
    paying = split.test.X[:, MRR] > 0
    importance = sorted(zip(FEATURES, model.feature_importances_), key=lambda pair: -pair[1])[:6]
    return {
        "model": model,
        "split": split,
        "baseline": scores(y_test, baseline_predict(split.test.X)),
        "xgboost": scores(y_test, predicted),
        "groups": by_group(y_test[paying], predicted[paying]),
        "importance": [{"label": LABELS[name], "value": round(float(value), 3)} for name, value in importance],
    }
