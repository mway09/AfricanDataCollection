# Free hosting setup

The public React/Vite site is ready for Cloudflare Pages, which offers a free static hosting plan. The project is configured with `web` as the build root:

- Build command: `npm ci && npm run build`
- Output directory: `dist`
- Build variable: `VITE_API_URL=https://<your-public-api-host>/api/v1`

Do not deploy the site with the default local API URL. The language list and public ZIP/JSON downloads call the API, which must be reachable over HTTPS from the public website. Set `ADC_CORS_ORIGINS` on the API service to include the final `https://<your-project>.pages.dev` origin (and any custom domain).

## Data service requirements

The current collection service and PostgreSQL/audio files are local to the project. A public website alone cannot expose them. Before enabling live collection or downloads, deploy the FastAPI service, connect a persistent PostgreSQL database, and configure durable storage for submitted WAV files. Keep `ADC_TOKEN_SECRET` private and set it to a strong random value. Use a public host that supports persistent storage for the API and audio; temporary local disks are not suitable for contributor recordings.

Render's free web services can sleep after inactivity and its free PostgreSQL instances expire, so that combination is suitable for a preview rather than a dependable long-term collection store. A free static front end can be launched separately, but persistent API, database and audio storage must be selected and configured before the live data portal is operational.

No account secrets or database credentials should be committed to this repository.
