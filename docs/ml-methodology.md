# ML methodology

- Churn target: cancellation within the next 30 days from a defined snapshot date.
- LTV target: realized revenue over the following 12 months from a defined snapshot date.
- Use time-based train/validation/test splits.
- Compare simple baselines against XGBoost.
- Report PR-AUC, recall, precision, F1 and calibration for churn; MAE, RMSE and R² for LTV.
- Keep synthetic and public benchmark results clearly separated.
