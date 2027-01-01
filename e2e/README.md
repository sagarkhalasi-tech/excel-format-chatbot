# Playwright E2E

TypeScript Playwright suite for the SchemaCheck chat UI.

```bash
# from repo root
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cd e2e
npm install
npx playwright install chromium
npm test
```

The config starts the FastAPI app via `scripts/run_app_for_e2e.sh` unless `PW_SKIP_WEBSERVER=1` is set and the app is already running on port 8000.

Page objects live in `pages/`. Upload fixtures live in `fixtures/`.

