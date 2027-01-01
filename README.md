# SchemaCheck

Excel uploads fail quietly in a lot of ops and finance workflows: wrong headers, dates as text, currency symbols in amount columns, a title row above the real header. SchemaCheck is a small chat UI that validates a workbook against a declared schema, lists every problem in plain language, auto-fixes what it can, and returns the rows as JSON.

This repo is a portfolio project by **Sagar Khalasi** (Sr. Staff SDET / QE → AI engineering & AI testing). The focus is deterministic validation you can unit test and eval, with an optional LLM hook later for friendlier replies / fuzzy header mapping.

![SchemaCheck chat UI validating an Excel upload](docs/schemacheck-chat.png)

## What it does

1. You pick a schema (`employees` or `invoices`) and upload `.xlsx`, `.xls`, or `.csv`.
2. The bot checks sheet name, headers, column order, required values, types, dates, enums, duplicates, empty rows, and title rows above the header.
3. Issues show up in the chat transcript with severity and row/column context.
4. When auto-fix is on, recoverable problems are repaired (alias headers, column order, dates/numbers, empty/duplicate rows, title rows).
5. Corrected Excel, JSON data, and a validation report are downloadable from the chat reply.

## Architecture

```
browser (static chat UI)
        │  multipart upload
        ▼
FastAPI  `/api/chat`
        │
        ├─ parser    (.xlsx / .xls / .csv → sheet matrices)
        ├─ schema    (YAML under schemas/)
        ├─ validator (issues + coerced records)
        ├─ fixer     (deterministic repairs)
        └─ exporters (xlsx / json / report downloads)
```

Schemas are plain YAML. Chat copy goes through a small responder interface: rule-based by default, optional `OPENAI_API_KEY` for a smarter path later. No key is required for local use, tests, or evals.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000

Or with Docker:

```bash
docker compose up --build
```

## Schemas

| Schema id   | Sheet       | Columns                                                                 |
|-------------|-------------|-------------------------------------------------------------------------|
| `employees` | `Employees` | employee_id, full_name, email, hire_date, salary, department            |
| `invoices`  | `Invoices`  | invoice_id, vendor, invoice_date, amount, currency, due_date            |

Edit or add files under `schemas/`.

## Tests

```bash
pytest tests/unit -q
```

### Playwright

```bash
cd e2e
npm install
npx playwright install chromium
npm test
```

The Playwright config boots the app automatically. Coverage includes valid uploads, each major format failure class, downloads, unsupported files and empty uploads. Page objects live under `e2e/pages/`.

## Evals

Ten intentionally different input formats, each with multiple cases (31 total):

1. correct file
2. wrong / alias header names
3. shuffled column order
4. missing required column
5. extra columns
6. mixed date formats
7. numbers as text / currency symbols
8. blank and duplicate rows
9. multiple / wrong sheets
10. title row above headers + CSV uploads

```bash
python scripts/generate_eval_fixtures.py
python evals/runner.py
```

### Latest scores

| Format | Cases | Detection | Fix | JSON | Overall |
|---|---:|---:|---:|---:|---:|
| correct_file | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| wrong_header_names | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| shuffled_column_order | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| missing_required_column | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| extra_columns | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| mixed_date_formats | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| numbers_as_text_currency | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| blank_and_duplicate_rows | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| multi_sheet_wrong_sheet | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| title_row_and_csv | 4 | 1.00 | 1.00 | 1.00 | 1.00 |

**Overall: 100%** across detection accuracy, fix accuracy and JSON correctness. Full detail is in `evals/report.md`.

## CI

GitHub Actions (`.github/workflows/ci.yml`) runs on pull requests:

1. `pytest` unit tests
2. `python evals/runner.py`
3. Playwright Chromium (headless)

## API sketch

- `GET /api/health` — liveness
- `GET /api/schemas` — available schemas
- `POST /api/chat` — `message`, `schema_id`, optional `file`, `autofix`

## Downloads

After a successful validate/fix, the API stores a short-lived artifact and returns `artifact_id`:

- `GET /api/download/{id}.xlsx` — corrected workbook
- `GET /api/download/{id}.json` — row data
- `GET /api/download/{id}.report.json` — validation/fix report

## Project status

- [x] Schema-driven validator + chat upload UI
- [x] Auto-fix + Excel/JSON downloads
- [x] Eval suite (10 input formats × multiple cases)
- [x] Playwright E2E + CI
