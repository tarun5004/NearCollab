# NearCollab

Mobile-first marketplace for Indian local businesses to discover and book nearby creators.

## Run Foundation locally

Use Python 3.12 from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 3000
```

Open http://127.0.0.1:3000/ for the landing page or run
`curl -fsS http://127.0.0.1:3000/health` for the liveness check.
The landing page and liveness check run independently of the database.
The locality picker opens creator search for the selected shoot area. The booking card is demo data, with a generated creator photo and a storefront crop from the V2 board.
Install `requirements-dev.txt` and run `python -m unittest discover -s tests`.
Set `NEARCOLLAB_INTEGRATION_DATABASE_URL` to a disposable migrated database to
include the PostgreSQL identity and Discovery tests.

## Initialize PostgreSQL/PostGIS

Use a PostgreSQL server with the matching PostGIS package installed and an
existing database. Run the baseline with a role permitted to create the PostGIS
extension in that database. Set `DATABASE_URL` or use the usual libpq
settings, such as `PGHOST`, `PGPORT`, `PGUSER`, and `PGDATABASE`.

```sh
python -m app.db.migrate
psql -X -v ON_ERROR_STOP=1 -c 'SELECT PostGIS_Full_Version();'
```

The migration command applies pending numbered SQL files in one transaction.
It enables PostGIS and creates the identity and creator tables. Re-running it skips files
already recorded in `schema_migrations`.

## Sign in locally

After running migrations, set `OTP_SECRET` to a random value of at least 32
characters. Set `SMTP_HOST`, `SMTP_PORT` (defaults to 587) and `SMTP_FROM`.
For authenticated SMTP set `SMTP_USERNAME` and `SMTP_PASSWORD`. STARTTLS is
on by default. Set `SMTP_STARTTLS=0` only for a local mail catcher. For local
HTTP development set `COOKIE_SECURE=0`. Open `/sign-in`, enter an email, and
retrieve the six-digit code from your inbox or local mail catcher. First-time
users choose Business / Shop or Creator.

## Google sign-in

Create a [Google OAuth web application](https://console.cloud.google.com/auth/clients)
and register the exact callback, such as `http://localhost:3000/sign-in/google-callback`
for local testing. Use the staging HTTPS hostname with the same path for Azure.
Add the test accounts in Google Auth Platform while the OAuth app is in Testing.

Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `GOOGLE_REDIRECT_URI` on the
app. Put the client secret in the deployment secret store. Run the PostGIS
migrations before signing in. Both **Sign in** and **Create account** use the
same verification and role setup. Google can link verified Gmail or Google
Workspace addresses. Other addresses can use email verification.

## Gmail support and transactional email

**Email support** opens a message addressed to `hello.nearcollab@gmail.com`.
Read and reply to support requests in Gmail. The app uses outbound SMTP for
transactional email such as sign-in codes and enabled booking notifications.

To send through this Gmail account, enable
[2-Step Verification](https://myaccount.google.com/signinoptions/two-step-verification)
and create an [app password](https://myaccount.google.com/apppasswords) named
`NearCollab SMTP`. If the App Passwords page is unavailable, check
[Google's account requirements](https://support.google.com/accounts/answer/185833).
Store the generated password as a Container Apps secret named `gmail-smtp-password`
and set `SMTP_PASSWORD` to reference it. Keep the password in the deployment
secret store.

| Environment variable | Value |
| --- | --- |
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_STARTTLS` | `1` |
| `SMTP_USERNAME` | `hello.nearcollab@gmail.com` |
| `SMTP_FROM` | `NearCollab <hello.nearcollab@gmail.com>` |
| `SMTP_PASSWORD` | Secret reference to `gmail-smtp-password` |

When the signup form reports that code delivery is unavailable, check the active
revision logs for `OTP request failed`. The `stage` value identifies
configuration, database access, SMTP delivery, or database commit. For SMTP
errors the log includes the provider's numeric status when available. Gmail
status 535 indicates rejected SMTP credentials. A successful SMTP submission
still needs an inbox receipt to verify delivery.

On Azure, open the Container App's **Secrets** to add the password and its
container **Environment variables** to apply the settings in a new revision.
With PostgreSQL migrated and `OTP_SECRET` configured, request a sign-in code
for an inbox you control and check the sender and delivery. Enable scheduled
notification delivery separately once the sign-in check passes.

## Creator onboarding and Discovery

Choose Creator at sign-in, open **Complete your onboarding**, and publish a
profile with public locality, travel radius, categories, languages, rates and
availability. Work samples use public HTTPS links. Direct MP4 and WebM links
can play on the results page. Other links open the original work.

The landing form opens **Find creators**. Search uses locality centers,
PostGIS radius and creator travel eligibility. Filters include budget, posting
format, and shoot date. Audience city is shown as Unknown while metric sources
are pending.

## Campaigns and offers

A Business / Shop account can create a campaign with a goal, shoot locality,
date and budget. Open a match to review the brief and set posting, deliverables,
payout, usage, revisions and the review window before sending an invite.
Creators open **Offers** to review and respond. Invites expire after 72 hours
or at the end of the shoot date in India, whichever is earlier.

## Notifications and account

The inbox opens the relevant offer or campaign and marks the update as read.
Account settings control which categories dispatch email. The dispatcher uses
the same SMTP settings as sign-in and requires `APP_PUBLIC_URL` for deep links.

```sh
python -m app.features.notifications.application
```

SAM's scheduled dispatcher defaults to disabled. Enable it through
`SendNotificationEmails` only after configuring SMTP and the public app URL.
The PWA caches a public offline message and fetches account pages from the server.

## Booking workspace

An interested creator can be selected from a campaign. Selection reserves the
campaign's slot and records the terms at that moment. The workspace opens only
after verified capture. The booking tests use a captured-payment fixture to
exercise chat, draft review and both delivery paths.

Drafts and final files use participant-scoped playback routes. This local
implementation stores validated MP4 files up to 4 MiB in PostgreSQL. Larger
production uploads still require the S3 media adapter.

## Sandbox payments

Set `PAYMENTS_MODE=sandbox` and generate `PAYMENT_WEBHOOK_SECRET` with
`python -c 'import secrets; print(secrets.token_hex(32))'`. Start the app with
these variables. **Review & pay** opens checkout. Use the sandbox controls to
simulate failure, retry, and capture. After delivery, the creator can exercise
the independent sandbox payout states from the booking details.

Refunds require operator review. On the same sandbox database run
`python -m app.features.payments.operator BOOKING_ID refund` to approve a
reported cancellation, followed by `settle-refund` to simulate the provider
settlement. Use `resume` to return a disputed booking to its previous state.
Late captures on expired slots enter refund review automatically.

The sandbox uses a local provider simulator. No real funds move. A Razorpay
and Route integration needs separate provider credentials and staging checks.

## Open the board preview

Use a separate, empty PostgreSQL database for the preview. Set
`DATABASE_URL` to that database, run `python -m app.db.migrate`, then run
`python -m app.demo`. With sandbox payments enabled, start the app with
`DEMO_SIGN_IN=1` and choose **Choose a demo persona** under **Sign in**.
The 25 creator and 16 business fixtures are individually editable JSON files
in `demo/creators/` and `demo/businesses/`. Re-running the seeder preserves
existing persona activity. Instagram handles and audience numbers are fictional.
Use separate browser profiles to open both roles. The portraits are AI-generated, and the work
samples use reference artwork or illustrative concepts. Demo accounts are disabled by default.

## Build the Lambda package

With AWS SAM CLI, Make, and Python 3.12 available, run from the repository root.

```sh
sam validate --lint
sam build
```

The build places the FastAPI application, Jinja templates, and static assets in
the Foundation function artifact.

## Frontend build

Use Node.js 24 and pnpm 11.25.0 when editing the React, TypeScript,
Tailwind or Motion sources in `frontend/`.

```sh
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend build
```

FastAPI serves the generated files in `app/web/static/ui/`. Include those
files when committing frontend changes. The existing Python-only start,
container and SAM packaging paths use the same static assets.

## Project docs

- [Repository instructions](AGENTS.md)
- [Development workflow](docs/AI-WORKFLOW.md)
- [Product requirements](docs/NearCollab-PRD.md)
- [System design](docs/NearCollab-SSD.md)
- [Process and data contract](docs/NearCollab-Process-and-Data-Contract.md)
- [Current mobile and desktop UI references](docs/ui-reference-v2/README.md)
- [HuddleMate reference audit](docs/UI_REFERENCE_AUDIT.md)
- [NearCollab redesign and verification](docs/UI_REDESIGN.md)

### Community feed

Run the migrations before opening `/feed` from a signed-in creator or business workspace. Choose a photo or video through the browser's native picker, preview it, add a caption and post. The browser shares only the file selected through its picker. JPG, PNG, WebP, MP4 and MOV are accepted up to 25 MiB. Playback depends on the device's codec support.

The local app stores feed media in the local database. The SAM stack uses a private S3 bucket. Set `FeedMediaOrigin` to the exact serving origin, including scheme and any custom port, when configuring a stack. The member feed and its media require sign-in.

### User experience research

The [user experience research and redesign report](docs/User-Experience-Research.md) covers both marketplace roles, mobile usability and the proposed pilot tasks.

The [marketplace interface refresh](docs/Marketplace-Interface-Refresh.md) maps the mobile design references to the new layout and explains how to run the two-role demo.

### Capacity testing and Azure staging

For an initial low-traffic deployment, review the [student-budget Azure launch plan and routing diagram](docs/Azure-Student-Launch.md) before provisioning services. The earlier estimates describe sustained peak-traffic scenarios.

The [capacity report](docs/Capacity-and-Azure.md) describes the measured load, resource use, Azure estimate and access checklist. Reproduce the benchmark on an isolated PostGIS database with `scripts/load-fixtures.sql` and `scripts/loadtest.py`. The Azure `worker` image includes FFmpeg. Build it with `docker build --target worker .`. Start `python -m app.features.feed.video_worker` as a separate container before enabling `FEED_VIDEO_WORKER=1` on the web service.

### Connect Instagram and YouTube

Run the database migrations, then set `SOCIAL_CONNECT_ORIGIN` to the exact
public app origin. Register these callbacks with their respective providers.

| Provider | Environment | Callback |
| --- | --- | --- |
| Instagram | `INSTAGRAM_CLIENT_ID`, `INSTAGRAM_CLIENT_SECRET`, optional `INSTAGRAM_GRAPH_VERSION` (default `v25.0`) | `/account/social/instagram/callback` |
| YouTube | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` | `/account/social/youtube/callback` |

Set up Instagram Login for professional accounts with
`instagram_business_basic`. Enable the YouTube Data API and authorize
`https://www.googleapis.com/auth/youtube.readonly` on the Google OAuth client.
While the provider apps are in testing, sign in with an eligible test account.
NearCollab stores the provider channel identifier, profile URL and connection
date. It discards the access token after retrieving the profile. The account page
can also store public links manually.
