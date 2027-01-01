# Evaluation Datasets

All evaluation datasets are stored in JSONL format under `eval/data/` and validated against `eval.datasets.EvalSample`.

## Split Rules
- `train`: used for few-shot examples and development tuning.
- `dev`: used for iterative prompt/model selection.
- `test`: held-out evaluation split; never used for few-shot examples.

## Planned Datasets
- `eval/data/promises/` *(P1.3)*: 50+ annotated transcripts (meeting notes, emails, voice transcripts) for promise extraction (`F1 > 0.85`).
- `eval/data/invoices/` *(P3.3)*: Real public invoice/payment datasets with documented licences for Cash Guardian evaluation (`AUC > 0.75`).
