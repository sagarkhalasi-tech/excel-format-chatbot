# SchemaCheck

Excel uploads fail quietly in a lot of ops and finance workflows: wrong headers, dates as text, currency symbols in amount columns, a title row above the real header. SchemaCheck is a small chat UI that validates a workbook against a declared schema, lists every problem in plain language, and returns the rows as JSON.

This repo is a portfolio project by **Sagar Khalasi** (Sr. Staff SDET / QE → AI engineering & AI testing). The focus is deterministic validation you can unit test and eval, with an optional LLM hook later for friendlier replies / fuzzy header mapping.

## What it does

1. You pick a schema (`employees` or `invoices`) and upload `.xlsx`, `.xls`, or `.csv`.
2. The bot checks sheet name, headers, column order, required values, types, dates, enums, duplicates, empty rows, and title rows above the header.
3. Issues show up in the chat transcript with severity and row/column context.
4. Valid rows are returned as JSON in the response payload (and rendered in the UI).

Auto-fix / corrected Excel download ships in a follow-up change. Evals and Playwright coverage come after that.

## Architecture

```
browser (static chat UI)
        │  multipart upload
        ▼
FastAPI  `/api/chat`
        │
        ├─ parser   (.xlsx / .xls / .csv → sheet matrices)
        ├─ schema   (YAML under schemas/)
        └─ validator (issues + coerced records)
```

Schemas are plain YAML. No API key is required for the default path.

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

## API sketch

- `GET /api/health` — liveness
- `GET /api/schemas` — available schemas
- `POST /api/chat` — `message`, `schema_id`, optional `file`

## Project status

- [x] Schema-driven validator + chat upload UI
- [ ] Auto-fix + Excel/JSON downloads
- [ ] Eval suite (10 input formats × multiple cases)
- [ ] Playwright E2E + CI
