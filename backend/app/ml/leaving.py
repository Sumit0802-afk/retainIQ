"""The Leaving Risk model: will a customer cancel in the next 30 days?

Compares a simple baseline (logistic regression) with XGBoost, using a time-based split:
the model learns from older snapshots and is graded on newer ones it has never seen.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.ml.dataset import FEATURES, LEAVING_WINDOW_DAYS, Dataset

LABELS = {
    "engagement_score": "Engagement score", "payment_failures_90d": "Failed payments, 90 days", "last_active_days": "Days since last active",
    "support_tickets_90d": "Support tickets, 90 days", "usage_change": "Change in usage", "sessions_30d": "Sessions, 30 days",
    "sessions_previous_30d": "Sessions, previous 30 days", "tenure_days": "Account age", "mrr": "Monthly revenue", "seats": "Seats",
    "revenue_to_date": "Revenue to date", "annual_billing": "Annual billing", "plan_free": "Free plan", "plan_premium": "Premium plan",
    "plan_business": "Business plan",
}


@dataclass
class Split:
    train: Dataset
    validation: Dataset
    test: Dataset
    description: str


def time_split(data: Dataset, as_of: date) -> Split:
    """Only snapshots whose 30 days have fully passed have a known answer. The newest two are the test."""
    known = sorted({d for d in data.snapshots if d + timedelta(days=LEAVING_WINDOW_DAYS) <= as_of})
    test_days, validation_days, train_days = known[-2:], known[-4:-2], known[:-4]
    pick = lambda days: data.where(np.isin(data.snapshots, days))
    return Split(
        pick(train_days), pick(validation_days), pick(test_days),
        f"Time-based: train {train_days[0]:%b %Y} to {train_days[-1]:%b %Y}, validate {validation_days[0]:%b} to {validation_days[-1]:%b %Y}, "
        f"test {test_days[0]:%b} to {test_days[-1]:%b %Y}",
    )


def baseline_model():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))


def xgboost_model():
    return XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9, eval_metric="aucpr", random_state=42)


def best_threshold(y: np.ndarray, p: np.ndarray) -> float:
    """The cut-off with the best F1 on validation data. Customers above it are flagged."""
    candidates = np.unique(np.round(p, 3))
    scores = [(f1_score(y, p >= t, zero_division=0), t) for t in candidates]
    return max(scores)[1]


def scores(y: np.ndarray, p: np.ndarray, threshold: float) -> dict:
    flagged = p >= threshold
    return {
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "recall": round(float(recall_score(y, flagged, zero_division=0)), 4),
        "precision": round(float(precision_score(y, flagged, zero_division=0)), 4),
        "f1": round(float(f1_score(y, flagged, zero_division=0)), 4),
    }


def calibration(y: np.ndarray, p: np.ndarray, bins: int = 10) -> list[dict]:
    """Groups customers by predicted risk and compares it with the share who actually left."""
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    points = []
    for low, high in zip(edges[:-1], edges[1:]):
        inside = (p >= low) & (p <= high)
        if inside.any():
            points.append({"label": f"{p[inside].mean() * 100:.1f}%", "predicted": round(float(p[inside].mean()), 4), "actual": round(float(y[inside].mean()), 4)})
    return points


def train(data: Dataset, as_of: date) -> dict:
    split = time_split(data, as_of)
    y_train, y_val, y_test = split.train.left_soon, split.validation.left_soon, split.test.left_soon

    baseline = baseline_model().fit(split.train.X, y_train)
    model = xgboost_model().fit(split.train.X, y_train)

    results = {}
    for name, m in (("baseline", baseline), ("xgboost", model)):
        threshold = best_threshold(y_val, m.predict_proba(split.validation.X)[:, 1])
        results[name] = {"threshold": threshold, **scores(y_test, m.predict_proba(split.test.X)[:, 1], threshold)}

    importance = sorted(zip(FEATURES, model.feature_importances_), key=lambda pair: -pair[1])[:6]
    return {
        "model": model,
        "split": split,
        "baseline": results["baseline"],
        "xgboost": results["xgboost"],
        "calibration": calibration(y_test, model.predict_proba(split.test.X)[:, 1]),
        "importance": [{"label": LABELS[name], "value": round(float(value), 3)} for name, value in importance],
    }
