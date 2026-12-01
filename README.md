# African Data Collection
MIT-licensed, local-first software for collecting African language sentence and speech data. This is an active development build; see `PROJECT_PROGRESS.md` for verified status. Docker is not used.

## Start locally

In PowerShell, from `AfricanDataCollection`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd web
npm install
cd ..
.\scripts\start-local.ps1
```

Open the dashboard at http://127.0.0.1:5173 and API docs at http://127.0.0.1:8011/docs. On a fresh local database, use **Set up initial administrator** from the sign-in screen. The setup route locks after an admin exists. PostgreSQL is kept on `127.0.0.1:55432`; the project writes its generated database password to the ignored local file `data/local-db.env`. Configure `ADC_TOKEN_SECRET` to a long random secret before sharing access.

## Current implementation

The API runs on local PostgreSQL with SQLAlchemy models and Alembic migrations for the 20 requested domain entities. The schema has been applied to PostgreSQL 18 and the complete API integration workflow passed on a migrated PostgreSQL test database. The initial API operations now use PostgreSQL through a transitional DB-API adapter while those endpoints are refactored to SQLAlchemy sessions. SQLite remains available for isolated tests.

The API supports dynamic languages/dialects, one-time bulk accounts, Argon2id password hashes, expiry and suspension, language-assigned sentence entry with paired English translations, reviewer queues and decisions, exclusive one-sentence assignments, validated WAV upload with measured PCM metadata, consent records, and consent-gated language-specific JSON and training ZIP exports. Sentence ID, recording ID and WAV filename are identical; each sentence is recorded once. The React dashboard supports sentence authoring, language creation, contributor management, review, credential generation, and selectable training downloads. The Android Compose app shows the account-assigned language and task, collects contributor name/contact details on first sign-in, and guides recorders through a location check and local-only ten-second noise test before WAV capture/playback/retake and confirmed upload. Noise-test audio and location coordinates are never saved or uploaded.

See [data storage and training exports](docs/data-and-training-exports.md) for the database links, WAV storage location, training ZIP modes and sample metadata.
