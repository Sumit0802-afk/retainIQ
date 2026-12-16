# RetainIQ ML workspace

Planned pipeline:
1. Generate reproducible synthetic SaaS customer histories.
2. Build point-in-time customer features.
3. Train churn classification and 12-month revenue regression models.
4. Evaluate on time-based holdout data.
5. Save versioned model artifacts for backend inference.

Avoid target leakage: features must only use information available at each prediction timestamp.
