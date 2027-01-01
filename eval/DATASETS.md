# Evaluation Datasets

All evaluation datasets are stored in JSONL format under `eval/data/` and validated against `eval.datasets.EvalSample`.

## Split Rules
- `train`: used for few-shot examples and development tuning.
- `dev`: used for iterative prompt/model selection.
- `test`: held-out evaluation split; never used for few-shot examples.

## Active & Planned Datasets
- `eval/data/promises/` *(P1.3)*: `gold_v1.jsonl` (20 annotated transcripts seeded across `train`/`dev`/`test`, expanding toward 50; plus `annotator_b_subset.jsonl` 10-item two-annotator subset) for promise extraction (`F1 > 0.85`).
- `eval/data/invoices/` *(P3.3)*: Real public invoice/payment datasets with documented licences for Cash Guardian evaluation (`AUC > 0.75`).
