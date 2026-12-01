# Data storage, release batches and training exports

## Collection records

Every sentence belongs to one language project. Its `text` field stores the sentence in that language; `english` stores the matching English meaning. An approved sentence can be assigned to one recorder. The submitted WAV uses the sentence ID as its recording ID and filename. The database stores review, contributor and audio metadata; the WAV itself is stored under `data/audio/` on the server.

The phone keeps an unsent take in its app cache until upload succeeds. After a successful upload, the server's database and audio storage are the persistent copy.

## Completing and publishing a language batch

In the administrator workspace, open **Datasets** and select **Complete batch & publish** next to a language. The server takes a snapshot of newly approved and consented records for that language, assigns the next version (`batch-001`, `batch-002`, ...), writes a JSON dataset file and packages the JSON, transcripts and any approved WAVs in a ZIP. It stores both files beneath `data/batches/<language-code>/<batch-version>/` and records the file paths, release status, count and sample keys in `dataset_versions`.

Later batches contain only newly eligible items. Previously released sample keys are tracked in each database manifest so unchanged content is not repeatedly repackaged. Text can be released before its audio; if that recording is approved and consented later, it can appear in a later batch with the same sentence ID.

The ZIP contains:

- `dataset.json`: language, batch, stable IDs, target-language sentence, English meaning and optional audio metadata.
- `audio/<sample-id>.wav`: included when an approved recording has the required public consent.
- `transcripts/<language-code>/<sample-id>.txt` and `transcripts/en/<sample-id>.txt`.
- `README.txt`: language, version and package notes.

The separate JSON download contains the same structured metadata and transcript text without the WAV bytes. Contributor account IDs, personal details and local storage paths are excluded.

Only approved sentences whose creators granted `PUBLIC_DATASET` consent are eligible. Audio is included only when it is approved and its recorder granted the same consent.

## How the client finds a download

The public client requests `GET /api/v1/datasets/catalog`. Each language entry includes its database language ID, published batch count, availability flag and latest published batch ID/version. The page uses that `latest_batch.id` to request `GET /api/v1/datasets/batches/{batch_id}/download/zip` or `/json`. The language ID keeps the catalogue row matched to the language project, and the batch ID selects the stored immutable package.

When a language has no published batch, the page shows **Still in collection** and does not show download buttons. The admin can publish the next batch after approved and consented records are ready. The admin API is `GET /api/v1/datasets/batches` and `POST /api/v1/datasets/batches/{language_id}/publish`.

The legacy language JSON/ZIP URLs resolve to the latest published batch and return a collection-in-progress message when none exists. They no longer build an export from unbatched live records.

## Database migration and storage

PostgreSQL installations apply migration `0008_dataset_batch_artifacts` through the normal Alembic migration workflow. SQLite creates the `dataset_versions` table when its schema initializes. Set `ADC_BATCH_DIR` to a durable path when the API is hosted; the default is the project `data/batches/` folder. Preserve this directory together with the database and `data/audio/` when backing up or moving the project.
