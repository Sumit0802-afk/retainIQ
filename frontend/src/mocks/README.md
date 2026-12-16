# Sample data

Everything in this folder is invented. No record describes a real person or company, and no score comes from a trained model.

- `customers.ts` generates a fixed set of customers from a seed, so every page shows the same numbers on every load.
- `metrics.ts` calculates every dashboard, churn, LTV and segment figure from those customers.
- `models.ts` holds placeholder evaluation figures for the Model Monitor layout.

Only files in `src/services` may import from here. Components call services.
