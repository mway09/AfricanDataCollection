# Administrator guide

1. Open the local web workspace and create the first administrator on a new install.
2. Add language projects from **Languages**. Each sentence, assignment and recording is linked to its language project.
3. Generate contributor accounts from **Bulk ID generation**. Choose the language and task for each batch. Credentials are returned once; download the CSV and deliver it securely.
4. After a contributor's first app sign-in, their full name and any optional contact details appear beside their account ID in **Users**. The ID remains the account key for contributions and assignments.
5. Sentence authors use **Create sentences** to enter a sentence in the project language and its matching English translation. Both fields are stored on one sentence record. Sentence reviewers see both fields and approve or reject the pair.
6. Assign approved sentences to recording contributors from the assignment API. The Android recording task receives only the sentence text; the translation is not sent to the recorder.
7. Review the recording against the linked sentence. Approved, consented recordings remain associated with that sentence and language.
8. Use **Datasets** or the public portal to create a language-specific ZIP. Choose full paired data, audio only, language sentences only, or language and English text. Only approved items with the required public dataset consent are included.

If a contributor forgets a password, choose **Reset password** beside their account in **Users**. The administrator receives a newly generated temporary password once and should share it securely. Existing passwords are stored as hashes and cannot be viewed.

## Training ZIP structure

Each download is scoped to the chosen language and named with that language's code. Each sentence is assigned once and recorded by one contributor. In full packages, `sample_id`, `recording_id` and `sentence_id` match; the WAV and its Swahili and English transcript sidecars share that filename stem. `metadata.jsonl` contains one record per sample with relative file paths, language code, sentence ID, transcripts and audio metadata. Account IDs and local file paths are excluded.

The legacy JSON download remains available for approved metadata. The public ZIP endpoint is `GET /api/v1/datasets/{language_id}.zip?mode=full|audio|swahili|parallel`.
