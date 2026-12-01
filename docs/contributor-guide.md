# Contributor guide

## Adding sentence text

Contributors with the **CREATE_SENTENCES** task use **Create sentences** in the workspace. Enter the sentence in the assigned language and its matching English translation. The two texts are stored together on one language-scoped sentence record and sent for review. The language reviewer checks the pair before the sentence can be assigned for recording.

## Recording

1. Sign in with the account ID and password issued by the administrator. The app displays your assigned language and explains the task attached to your ID.
2. On first sign-in, enter your full name. Phone, email and country are optional. These details are linked to your account ID and shown to project administrators.
3. For voice-recording accounts, allow location and microphone access. The app verifies a location fix and measures background noise for ten seconds before showing recording tasks. Location coordinates stay on the phone. The noise check keeps only a temporary relative level in memory; no test audio is saved or uploaded.
4. If you move more than about 150 metres from the checked location, the app asks you to verify the new place and repeat the noise check. A noisy result asks you to move somewhere quieter and try again.
5. Open an assigned sentence task. The recording screen shows only the sentence in its assigned language; the English translation stays in the database for review and dataset exports.
6. Hold the phone about 15–20 cm from your mouth, keep the microphone uncovered, and speak naturally. Stop and listen; retake when needed.
7. Choose **Submit** to confirm upload. Uploads are not sent automatically.

Sentence-contributor accounts show a form to enter a sentence in the assigned language and its matching English translation. Review accounts display their assigned review task.

The phone keeps a finished take in the app cache until submission. After a successful upload, the server saves the WAV file under `data/audio/<sample_id>.wav` and stores its language, sentence ID, recording ID, review status, duration and sample rate in the database. The assignment is exclusive: a sentence appears in only one contributor account and can be recorded once. Its sentence ID, recording ID and training `sample_id` are the same, so the uploaded file is `data/audio/<sentence_id>.wav`. If upload fails, the take remains on the recording screen for retry, but there is no durable offline queue yet. Keep the app open until upload succeeds.
