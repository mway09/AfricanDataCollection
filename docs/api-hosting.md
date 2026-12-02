# API hosting

The API can run on Render's native Python service using `render.yaml`; Docker is not used. The blueprint expects `ADC_DATABASE_URL` to point to a persistent PostgreSQL database. Do not select Render's free PostgreSQL database for collected project data: Render expires that database after 30 days. Choose an external PostgreSQL provider with a durable free tier, or a paid database with backups.

Audio uploads are deliberately disabled in the Render blueprint. The API currently writes WAV files and published ZIP/JSON batches to its local filesystem, and Render's free web service has ephemeral storage. It loses those files when the service restarts, spins down, or redeploys. Keep uploads disabled until the API has S3-compatible durable file storage and batch artifacts use that same storage.

## Deploy

1. Create a PostgreSQL database with a provider that supports persistent storage and TLS. Keep its connection string private.
2. In Render, create a Blueprint from the `mway09/AfricanDataCollection` GitHub repository. Render reads `render.yaml` and asks for the `ADC_DATABASE_URL` value.
3. Leave generated `ADC_TOKEN_SECRET` private. Confirm `ADC_CORS_ORIGINS` is `https://mway09.github.io`.
4. Wait for `/api/v1/health` to return `ok`, then set the GitHub repository variable `ADC_API_URL` to the full HTTPS API URL ending in `/api/v1`.
5. Redeploy the Pages workflow. The client and admin can then use the database. Audio recording uploads remain paused until durable object storage is connected.

The first hosted database is empty; the local database and recordings are not copied during deployment. Render's free web service can sleep when idle and may take about a minute to wake up. This plan is for an initial preview, not dependable production collection.
