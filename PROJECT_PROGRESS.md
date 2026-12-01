# Project progress — African Data Collection

Updated: 2026-12-01 (Africa/Nairobi)

## Current status

Phase 1 is complete. The local FastAPI API uses a UTF-8 project-local PostgreSQL database by default; SQLite remains available for isolated tests. The web workspace and Android app are present. The latest Android APK builds successfully; the phone was not connected during this update, so this APK could not be installed on the device.

Docker is not used. Local services run as ordinary Windows processes. The PostgreSQL cluster and generated credentials stay under ignored `data/` files.

## Completed and verified

- Inspected installed tools: Git, Python 3.14, Node 26/npm 11, Chrome, Android Studio, Android SDK/emulator, PostgreSQL 14/18. Docker and the `code` command were unavailable. Android Studio's bundled Java and Gradle cache were used.
- Initialized Git, added the MIT project license, and created the `AfricanDataCollection` source layout in Documents/Codex.
- API: PostgreSQL-backed one-time admin setup, login, Argon2id password hashes, dynamic language records, role/permission-gated sentence authorship with English translation, review queues and decisions, exclusive one-sentence assignments, PCM WAV validation with measured audio metadata, consent, and language-specific JSON/ZIP exports. SQLite fallback remains for tests.
- Web: responsive React/TypeScript/Vite workspace with login/setup, overview, language creation, paired sentence/English entry, contributor account listing/status controls, bulk credential generation/CSV export, sentence and recording review queues with audio, and language-scoped training ZIP download choices.
- Android: Modern Compose login and task cards with the account's language and clear task instructions; first-sign-in contributor profile; location verification; a local-only ten-second noise check; recheck after moving; 48 kHz mono WAV recording; and a distinct African language/audio launcher icon. Noise samples and location coordinates are not stored or uploaded.
- Data model: SQLAlchemy metadata and seven Alembic migrations cover the requested domain entities plus compatibility tables. Migration `0007_contributor_profiles` is applied on the project-local PostgreSQL 18 database. A transitional DB-API adapter supports existing endpoint SQL on PostgreSQL; refactoring endpoint logic to SQLAlchemy sessions is still needed.
- Account controls: expiry-aware authentication, administrator user listing and activation/suspension, contributor name/contact profile, and one-time temporary-password reset. New generated IDs use 48-bit random suffixes.
- Integration coverage now also checks Argon2id hashes, suspension invalidates existing tokens, and consent withdrawal removes the contributor's records from the public export.
- Documentation: local setup and current administrator, contributor and reviewer guides.
- Verified in the latest change: web production build passed; Android debug APK build passed; API health and new profile/reset-password routes are available; profile columns and migration `0007_contributor_profiles` are present; APK metadata points to the custom launcher icon. Earlier SQLite and PostgreSQL workflow checks passed before the profile/password additions.

## Environment limitations

- Android `gradlew.bat --offline assembleDebug` passed. No phone or emulator was visible to ADB during this update, so the new APK has not been installed on a device yet.
- `scripts/start-local.ps1` configures ADB reverse when a USB phone is connected.

## Remaining work

- Refactor the transitional PostgreSQL DB-API adapter into SQLAlchemy sessions and freeze the initial migration rather than deriving it from current metadata at runtime.
- Add refresh-token rotation, role/permission administration, credential reset, and secure credential export workflow.
- Finish reviewer assignment queues, second-level reviews, review UI, task allocation controls, dialect restrictions and contributor/reviewer analytics.
- Add offline durable recording queue, Room metadata, WorkManager retry and upload progress.
- Add dataset versioning and FLAC releases; approved, consented data now exports in language-scoped ZIPs with audio-only, language-text-only, parallel text, and full paired audio/text modes.
- Add mobile sentence creation/reviewer screens, native language controls, optional location/consent management UI, noise calibration and device-specific audio validation.
- Add database backup/withdrawal workflows, HTTPS-ready deployment, rate limiting, broader audit coverage and security testing.
- Create and run the full requested Android, web and integration scenario on the emulator/browser; build the remaining manuals and release report.

## Exact next steps

1. Refactor API persistence to SQLAlchemy sessions and freeze the initial Alembic revision while preserving the passing dual-database workflow test.
2. Add a persistent WorkManager-backed offline upload queue and Android consent controls.
3. Complete reviewer/admin operations in the web UI and connect them to API endpoints.
4. Refactor the transitional PostgreSQL adapter and expand contributor management controls.
5. Add dataset versioning/audio packages, extend tests, and rerun all builds.
