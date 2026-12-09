# patientManagement

FastAPI teaching demo: CRUD for patient records backed by `data.json`. Everything
lives in `main.py`; there are no tests or lint/typecheck config.

## Run
- Must run from this directory — `main.py` opens `data.json` by relative path:
  `uvicorn main:app --reload --port 8000`
- Base URL http://localhost:8000. `--reload` re-reads `data.json` per request.
- Deps (requirements.txt): fastapi, uvicorn, pydantic. Do not add packages
  without asking; `pytest`/`httpx` are not installed.

## Data model / storage
- `data.json` is a dict keyed by patient ID: `{"P001": {...}}`. The ID is the key,
  never a field in the record (routes save with `model_dump(exclude=['id'])`).
- Look up with `patient_id in data`; list with `data.values()` (add `{'id': pid, **r}`
  if the caller needs the ID). Always use `load_data()` / `save_data()`, never open
  the file directly.
- `bmi` and `verdict` are Pydantic computed fields on `Patient` but are ALSO stored
  in `data.json`, and `/sort?sort_by=bmi` reads the stored value. Generate seed
  data through the `Patient` model so stored and computed values match.
- `height` is in **centimetres** (`weight / (height/100)**2`). A record stored in
  metres yields an absurd BMI (see `P001`, height 1.65) — flag it, don't "fix" silently.
- `Patient` = full record (all fields required); `PatientUpdate` = partial patch.

## Response conventions (match existing routes)
- Read: plain dict/list. Change: `JSONResponse({'message': ...})` — 201 create, 200 update/delete.
- Errors via `HTTPException`: 400 duplicate ID / bad query value, 404 unknown ID.
  Let Pydantic return 422; never raise it by hand.
- Route order: a fixed path under `/view` (e.g. `/view/stats`) must be declared
  ABOVE `/view/{patient_id}` or it's parsed as an ID.
- Path/query params use `Path(...)`/`Query(...)` with `description=` and `examples=[...]`.

## Custom OpenCode commands — read before doing these tasks
`.opencode/commands/`: `add-endpoint`, `try-api`, `reset-data`, `write-tests`.
They encode the project's conventions; follow them.
- Tests (when added): `tests/test_*.py` with `TestClient`; a `conftest.py` fixture
  must copy data into `tmp_path` and `monkeypatch.chdir(tmp_path)` so the real
  `data.json` is never touched. Run `pytest -q`. If a test exposes a `main.py` bug,
  report it — don't fix `main.py`.
