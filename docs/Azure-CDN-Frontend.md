# CDN-first public pages for NearCollab

Azure Static Web Apps can serve the homepage, the two role pages, and the public assets without starting the Container App. Use the static site's URL as the link people share. First load needs no request to the API, Neon, or a worker. [Azure Static Web Apps](https://learn.microsoft.com/en-us/azure/static-web-apps/overview)

## Request flow

1. The CDN returns complete HTML, CSS, fonts and the public demo assets.
2. Selecting Search, Sign in, Create account, or Feed starts a normal navigation to the Container App. The CDN page shows a short opening message while that navigation waits.
3. If the Container App has scaled to zero, Azure wakes it on the operation. Discovery and session routes connect to Neon where required. Cookies, CSRF, Google OAuth callbacks, payment webhooks, and authenticated HTML stay on the existing app origin.

The public site can be usable before the app wakes. The first dynamic operation can still wait for cold startup. Use a prebuilt image for the backend to eliminate the runtime source download and pip install identified in the release audit. Keep the existing scale floor if zero-idle server costs are the priority. [Release audit](UI_RELEASE_AUDIT.md)

## Build and publish

The export uses the same Jinja pages and built assets as the backend. It contains no private media, secrets, personalized pages, or service worker registration. Copy the output to an Azure Static Web Apps Free site in the intended subscription. Keep the backend origin as the existing HTTPS Container Apps host.

```bash
pnpm --dir frontend build
python -m scripts.export_public_site \
  --backend-origin https://YOUR-CONTAINER-APP.azurecontainerapps.io \
  --output path/to/empty-public-output
```

Use the Azure Static Web Apps CLI with an authenticated deployment token and the output directory as its app location. This supports a manual deployment independently of GitHub Actions. Keep the deployment token in an environment variable supplied outside source control. Verify the static homepage, both role pages, real CSS and fonts, and the destination of Search and Sign in. Pick a separate static hostname and test it before changing any public links or DNS. [Manual deployment](https://learn.microsoft.com/en-us/azure/static-web-apps/static-web-apps-cli-deploy)

## Background work

The existing application already records notification work and optional video processing in PostgreSQL. Preserve those durable records and keep them independent of web replica lifetime. The foreground sign-in code currently uses synchronous SMTP and remains an interactive request.

For video processing, use a Storage Queue and an event-driven Azure Container Apps Job scaled from queue length. Publish a job ID from a committed outbox so an interrupted publish can be retried. The worker should process one bounded batch, claim records using the existing lease, persist the result before acknowledging, and retry or quarantine exhausted messages. Start with the video worker disabled until finite execution, queue handoff, and retry behaviour are verified. A scheduled job can drain the existing notification outbox if asynchronous email is enabled. [Container Apps Jobs](https://learn.microsoft.com/en-us/azure/container-apps/jobs)
