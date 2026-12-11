# NearCollab capacity test and Azure handoff

Measured 2026-12-11 on an isolated Cloud workspace. Application, PostgreSQL/PostGIS, the FFmpeg worker where enabled, and the load generator shared a 2 vCPU quota and 8 GiB memory limit. The app used two Uvicorn workers. Data included 2,000 unique sessions, 1,000 published creator profiles in the Noida area, 1,000 campaigns and confirmed bookings, payment-order records, notifications and chat history. No production traffic or provider credentials were used.

## Results

| Run | Virtual users | Requests | Error rate | p95 of successful requests | Total req/s | Peak HTTP requests in flight | Mean shared vCPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 1,000 | 1,668 | 32.2% | 14.94 s | 38 | 842 | 1.72 |
| Original | 2,000 | 2,567 | 72.1% | 15.62 s | 59 | 1,808 | 2.00 |
| Connection pool only | 1,000 | 3,732 | 0% | 2.77 s | 124 | 323 | 1.56 |
| Connection pool only | 2,000 | 4,159 | 3.2% | 13.44 s | 117 | 1,639 | 1.65 |
| Pool, discovery cache, booking index and separate video worker | 1,000 | 4,916 | 0% | 0.74 s | 155 | 183 | 1.39 |
| Same tuning | 2,000 | 7,032 | 0% | 5.26 s | 202 | 1,120 | 1.79 |
| Same tuning, all requests dispatched together, feed only | 2,000 | 2,000 | 0% | 5.33 s | 324 | 2,000 | 1.92 |

The closed-loop mixed workload used a staggered start and about five seconds of think time. With zero processing delay, 1,000/2,000 users would start about 200/400 actions per second. Slow responses reduced achieved request rates. The original and pool-only scenarios ran 22-second action windows and the tuned scenarios ran 25-second windows, then drained in-flight work. Throughput includes the drain. Failures are excluded from latency percentiles. Separate tests covered single-operation retry and authorization. Post-test API worker RSS was roughly 90–110 MiB per process before media stress. Workspace aggregate peak memory was about 2.5 GiB across benchmark phases, including the load generator, database and background processes. This shared measurement gives no per-service memory peak or cloud sizing guarantee.

The mix covered authenticated workspace, search, feed HTML, campaign and offer pages, booking and checkout views, profile editing pages, alerts, chat reads and writes, and local media reserve, transfer and publish or queue requests. The timed media mix used a short 7 KB MP4 and a minimal image so it could isolate API and SQL capacity. A separate browser flow tested larger media. Static and public landing requests were also included. OTP email delivery, live payments, signed Blob playback under load, continuous CDN bandwidth, 1,000 persistent socket connections, and sustained production traffic require separate provider/staging checks. Current booking chat uses HTTP polling.

**Capacity conclusion.** Against a proposed staging gate of p95 at or below 1 second and errors below 0.5%, the tuned workspace passed the short 1,000-user mixed scenario. The 2,000-user scenario completed every request and missed the latency gate. At 2,000 users, slow paths included media transfer, campaign/offer activity and checkout/profile reads. Use managed Container Apps ingress to balance replicas. A separate Azure Load Balancer is unnecessary for the proposed single-region staging app. A staging re-test with separate generators, longer steady windows, representative media and the expected socket/polling mix should set the actual production replica and DB limits.

## Media verification

Chromium uploaded a 4,588,168-byte source JPEG. The feed stored 858,748 bytes and the creator avatar stored 132,156 bytes. A 6,381,710-byte, three-second test MP4 became a playable 283,399-byte H.264 MP4. The source images and clip were synthetic. Compression ratios vary with content and source encoding. The browser checked the profile and feed at 360, 390 and 1440 px. Existing booking drafts use their original storage and upload path.

## Starting Azure sizes and estimated cost

Central India, USD retail rates retrieved on 2026-12-11. Illustrative sizes for staging and cost planning, subject to measurement. Use Container Apps Consumption with HTTP ingress and TLS. Start with one web replica minimum and room to burst to four web replicas for the first run. Test two active 1 vCPU/2 GiB replicas for 1,000 users and four for 2,000, with room to test more if quotas and database budget allow. Start with PostgreSQL Flexible Server General Purpose 2 vCore and compare 4 vCore at higher load. Set the app pool to six connections per web replica with one Uvicorn process per container. Four web replicas and a worker pool of two use up to 26 app-side connections. Reserve additional capacity for migrations, jobs and maintenance. Use one 1 vCPU/2 GiB FFmpeg worker to start, then tune separately by queue age. If many users open chat simultaneously, include up to around 180 or 360 extra polling requests per second at 1,000 or 2,000 open chat tabs when modeling a different mix.

| Monthly component | 1,000-user peak scenario | 2,000-user peak scenario |
| --- | ---: | ---: |
| Web and one worker, net of one assumed subscription-level free grant | $57.46 | $70.42 |
| 43.2M / 86.4M HTTP requests, first 2M included | $16.48 | $33.76 |
| PostgreSQL D2ads_v5 / D4ads_v5 and 64 GiB storage | $191.61 | $374.84 |
| Hot LRS Blob storage, 100 GB / 300 GB | $2.00 | $6.00 |
| Internet egress, 500 GB / 1,500 GB with first 100 GB free | $48.00 | $168.00 |
| **Estimated monthly subtotal** | **$315.55** | **$653.02** |

Assumes 730 provisioned hours, 60 peak hours per month, 200 / 400 HTTP requests per second during peaks, one idle web replica outside the peak and one worker active for 60 hours. Background HTTP requests outside the peak are excluded. Actual Container Apps idle versus active billing depends on measured replica usage. Standard active rates used are $0.000024 per vCPU-second and $0.000003 per GiB-second. The model uses $0.000003 per idle vCPU-second, $0.40 per million paid requests, $0.251 or $0.502 per database hour, $0.131 per GiB-month DB storage, $0.02 per GB-month Blob storage, and $0.12 per GB outbound above the assumed allowance. Excludes Blob operation charges, logs/metrics, registry, SMTP, payment fees, private networking, snapshots beyond included allowances, HA and taxes. Higher video delivery or persistent peak traffic changes the bill materially. Set a budget alert and measure media transfer and logs before choosing capacity commitments.

Sources: [Azure Retail Prices API](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices), [Container Apps pricing](https://azure.microsoft.com/pricing/details/container-apps/), [PostgreSQL Flexible Server pricing](https://azure.microsoft.com/pricing/details/postgresql/flexible-server/), [Bandwidth pricing](https://azure.microsoft.com/pricing/details/bandwidth/).

## Access and manual setup

| You provide or approve | What it is used for |
| --- | --- |
| Azure tenant ID, subscription ID, resource group, and region | Target and scope. Use a dedicated staging resource group. Confirm Central India or specify a different region. |
| Azure role assignment or interactive Azure CLI sign-in | Grant Contributor on the staging resource group. An admin can make the RBAC assignments below or temporarily grant Role Based Access Control Administrator at the required scope. |
| Billing budget and alert recipients | Approve the initial spend limit and create alerts before the longer cloud test. |
| Optional hostname and DNS access | Use the managed Container Apps hostname initially. Add domain, certificate and exact Blob CORS origin when a custom hostname is requested. |
| Email provider hostname, port and verified From address | Configure OTP delivery with `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` and `SMTP_STARTTLS`. Provide credentials only if your provider requires them. |
| Optional mail credentials and sandbox payment approval | Put `SMTP_USERNAME` and `SMTP_PASSWORD` in Key Vault when needed. Keep `PAYMENTS_MODE=disabled` by default. A sandbox rehearsal can use a generated `PAYMENT_WEBHOOK_SECRET`. Live payment integration is separate. |

Provision PostgreSQL Flexible Server with PostGIS enabled in `azure.extensions`, protected networking, a migration principal and a least-privilege runtime principal. Store the SSL runtime DSN in Key Vault as `DATABASE_URL` and generate a distinct application `OTP_SECRET` with at least 32 characters. Use Container Apps secret references and managed identity. The deployment operator can generate these. Keep raw secrets out of chat, source control and container build arguments.

Provision Azure Container Registry and a private Blob container. Build the `web` and `worker` Docker targets as separate images. The application identity needs `AcrPull` for the image, `Key Vault Secrets User` for referenced secrets, `Storage Blob Data Contributor` on the private container, and `Storage Blob Delegator` on the storage account to mint user-delegation SAS. For a user-assigned identity, set `AZURE_CLIENT_ID`. Define `FEED_BLOB_ACCOUNT_URL` and `FEED_BLOB_CONTAINER`. Blob CORS must allow the exact app origin for PUT and allow `Content-Type`, `x-ms-blob-type` and `If-None-Match`. Allow GET/HEAD for media use where browser CORS is required. Expire the `pending/` prefix after one day. Upload SAS grants create only. Azure Blob does not enforce the app’s byte limit at PUT time. The app checks blob size before downloading it for validation and publication. Track quarantine growth and upload quotas in staging.

Set `APP_PUBLIC_URL`, `COOKIE_SECURE=1`, `DEMO_SIGN_IN=0`, `DB_POOL_MAX_SIZE=6`, and optionally `PUBLIC_SEARCH_CACHE_SECONDS=10` on the web app. Run `python -m app.db.migrate` as a one-off job before switching traffic. Start the separately deployed worker with `python -m app.features.feed.video_worker`, the same storage settings and `DB_POOL_MAX_SIZE=2`. Enable `FEED_VIDEO_WORKER=1` when the worker is healthy. Keep S3 credentials and `FEED_MEDIA_BUCKET` out of the Azure configuration. On Container Apps run a separate scheduled job for `python -m app.features.notifications.application` once a verified sender is configured. Scale web replicas on HTTP concurrency and monitor app p95, database CPU and active connections, worker CPU, queue age, storage egress and errors.

## Repeat the local test

Use a fresh, disposable PostgreSQL/PostGIS database on loopback. Run migrations and load `scripts/load-fixtures.sql` with `psql -v ON_ERROR_STOP=1`. Install `aiohttp` alongside the application dependencies in the load-generator environment. Start the app on `127.0.0.1:3010` with two Uvicorn workers, and set `NEARCOLLAB_LOAD_DATABASE_URL` for the generator. The fixture tokens are synthetic and expire after 12 hours.

```bash
python scripts/loadtest.py --users 1000 --seconds 25 --video /tmp/test.mp4
python scripts/loadtest.py --users 2000 --seconds 25 --video /tmp/test.mp4
python scripts/loadtest.py --users 2000 --burst
```

Use a separate staging runner and service metrics to measure sustained capacity after provisioning. Repeat with open-loop rates and longer windows so slow responses cannot hide unserved demand.
