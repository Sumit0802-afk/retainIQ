import type { ModelInfo } from "@/types";

/** Placeholder evaluation figures. Replace with the output of ml/evaluation. */
export const models: ModelInfo[] = [
  {
    id: "churn", name: "Leaving risk model", target: "Cancels within 30 days of the snapshot date", algorithm: "XGBoost classifier",
    baselineAlgorithm: "Logistic regression", version: "churn-0.4.0", split: "Time-based: train to Aug, validate Sep, test Oct",
    features: 24, trainedOn: "2026-12-08", status: "healthy", statusReason: "PR-AUC is above the 0.55 floor and calibration error is under 5 points.",
    primaryMetric: "PR-AUC",
    metrics: [
      { id: "prauc", label: "PR-AUC", help: "How well the model ranks customers who cancel above those who stay.", value: 0.61, baseline: 0.47, format: "decimal", higherIsBetter: true },
      { id: "recall", label: "Recall", help: "Share of cancelling customers the model caught.", value: 0.72, baseline: 0.58, format: "decimal", higherIsBetter: true },
      { id: "precision", label: "Precision", help: "Share of flagged customers who did cancel.", value: 0.54, baseline: 0.41, format: "decimal", higherIsBetter: true },
      { id: "f1", label: "F1", help: "Balance of precision and recall.", value: 0.62, baseline: 0.48, format: "decimal", higherIsBetter: true },
    ],
    runs: [
      { version: "churn-0.4.0", date: "2026-12-08", algorithm: "XGBoost", rows: 81_400, durationMinutes: 14, score: 0.61, status: "deployed" },
      { version: "churn-0.3.2", date: "2026-11-10", algorithm: "XGBoost", rows: 78_900, durationMinutes: 13, score: 0.59, status: "archived" },
      { version: "churn-0.3.1", date: "2026-11-03", algorithm: "XGBoost", rows: 78_100, durationMinutes: 2, score: 0, status: "failed" },
      { version: "churn-0.3.0", date: "2026-10-12", algorithm: "XGBoost", rows: 75_200, durationMinutes: 13, score: 0.57, status: "archived" },
      { version: "churn-0.2.0", date: "2026-09-14", algorithm: "Random forest", rows: 71_800, durationMinutes: 21, score: 0.52, status: "archived" },
      { version: "churn-0.1.0", date: "2026-08-17", algorithm: "Logistic regression", rows: 68_300, durationMinutes: 3, score: 0.47, status: "archived" },
    ],
    evaluationTitle: "Calibration",
    evaluation: [
      { label: "0.1", predicted: 0.1, actual: 0.08 }, { label: "0.2", predicted: 0.2, actual: 0.17 }, { label: "0.3", predicted: 0.3, actual: 0.28 },
      { label: "0.4", predicted: 0.4, actual: 0.41 }, { label: "0.5", predicted: 0.5, actual: 0.47 }, { label: "0.6", predicted: 0.6, actual: 0.63 },
      { label: "0.7", predicted: 0.7, actual: 0.74 }, { label: "0.8", predicted: 0.8, actual: 0.78 }, { label: "0.9", predicted: 0.9, actual: 0.86 },
    ],
    importance: [
      { label: "Engagement score", value: 0.31 }, { label: "Failed payments, 90 days", value: 0.19 }, { label: "Days since last active", value: 0.16 },
      { label: "Support tickets, 90 days", value: 0.11 }, { label: "Plan", value: 0.08 }, { label: "Account age", value: 0.06 },
    ],
  },
  {
    id: "ltv", name: "LTV model", target: "Revenue over the 12 months after the snapshot date", algorithm: "XGBoost regressor",
    baselineAlgorithm: "Last 12 months carried forward", version: "ltv-0.2.1", split: "Time-based: train to Sep 2025, test Oct to Dec 2025",
    features: 19, trainedOn: "2026-11-24", status: "watch", statusReason: "The highest-value group is under-predicted by 12%. Review before using it for pricing.",
    primaryMetric: "R²",
    metrics: [
      { id: "mae", label: "MAE", help: "Average size of the error.", value: 2_840, baseline: 4_120, format: "currency", higherIsBetter: false },
      { id: "rmse", label: "RMSE", help: "Error with large misses weighted more.", value: 5_310, baseline: 7_960, format: "currency", higherIsBetter: false },
      { id: "r2", label: "R²", help: "Share of the variation in revenue the model explains.", value: 0.74, baseline: 0.52, format: "decimal", higherIsBetter: true },
    ],
    runs: [
      { version: "ltv-0.2.1", date: "2026-11-24", algorithm: "XGBoost", rows: 42_600, durationMinutes: 11, score: 0.74, status: "deployed" },
      { version: "ltv-0.2.0", date: "2026-10-26", algorithm: "XGBoost", rows: 41_200, durationMinutes: 11, score: 0.71, status: "archived" },
      { version: "ltv-0.1.1", date: "2026-09-28", algorithm: "Ridge regression", rows: 39_800, durationMinutes: 2, score: 0.63, status: "archived" },
      { version: "ltv-0.1.0", date: "2026-08-31", algorithm: "Carry forward", rows: 38_500, durationMinutes: 1, score: 0.52, status: "archived" },
    ],
    evaluationTitle: "Predicted and actual revenue by value group",
    evaluation: [
      { label: "Lowest", predicted: 4_100, actual: 3_800 }, { label: "Low", predicted: 10_600, actual: 10_900 }, { label: "Middle", predicted: 14_900, actual: 14_200 },
      { label: "High", predicted: 38_200, actual: 39_700 }, { label: "Highest", predicted: 79_400, actual: 90_200 },
    ],
    importance: [
      { label: "Current monthly revenue", value: 0.42 }, { label: "Account age", value: 0.18 }, { label: "Seats", value: 0.14 },
      { label: "Engagement score", value: 0.12 }, { label: "Billing cycle", value: 0.06 }, { label: "Failed payments, 90 days", value: 0.04 },
    ],
  },
];
