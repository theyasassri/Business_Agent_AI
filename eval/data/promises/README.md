# Promise Extraction Gold Dataset (`eval/data/promises/`)

## Format (`gold_v1.jsonl`)
Each line is a JSON object conforming to `eval.datasets.EvalSample`:
- `id`: unique sample identifier (e.g. `prom-001`)
- `split`: `"train"` | `"dev"` | `"test"` (keep `"test"` strictly held out from few-shot prompts)
- `input_text`: raw transcript, email, chat, or voice-note text
- `expected`: `{"promises": [...]}` where each item has:
  - `owner`: `"me"` | `"them"`
  - `counterparty`: string or `null`
  - `description`: concise action summary
  - `category`: `"draft"` | `"quote"` | `"deliverable"` | `"revision"` | `"meeting_follow_up"` | `"invoice_send"` | `"other"`
  - `strength`: `"hard"` | `"soft"` | `"conditional"`
  - `due_text`: verbatim raw due-date phrase from `input_text`, or `null`
  - `evidence_quote`: **exact verbatim substring** of `input_text`
- `metadata`: `{"source_type": "email" | "meeting_note" | "voice_transcript" | "chat", "language": "en" | "si" | "ta"}`

## Two-Annotator Agreement (`annotator_b_subset.jsonl`)
Contains independent annotations from Annotator B on a 10-item subset of `gold_v1.jsonl` to measure inter-annotator agreement (`eval.agreement`).
