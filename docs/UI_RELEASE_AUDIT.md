# NearCollab release and latency audit

## Public endpoint measurements

Measured from the Cloud environment against the existing public Azure Container Apps URL. This is a small synthetic sample from one network. The first request followed a period without audit traffic. Azure replica telemetry was unavailable during the measurements, so the idle state is inferred from the timing and the previously provisioned settings.

| Public route | Time to first byte | Result |
| --- | ---: | --- |
| Homepage, first request | 22.74 s | HTTP 200 |
| Homepage, immediate repeat | 0.56 s | HTTP 200 |
| Homepage, first visitor after another idle interval | 33.57 s | HTTP 200 |
| Homepage, second immediate repeat | 0.61 s | HTTP 200 |
| Health, after the app responded | 0.55 s | HTTP 200 |
| Discover, first request in the run | 3.86 s | HTTP 200 |
| Discover, subsequent Chromium navigation | 0.99 s | HTTP 200 |
| Sign in | 0.56 s | HTTP 200 |
| Create account | 0.59 s | HTTP 200 |

The first homepage request completed TLS in 0.19 seconds, then waited for its first byte. The homepage renders without a PostgreSQL query. The original Azure configuration used zero minimum replicas and a generic Python image that downloaded the source and ran pip before Uvicorn started. Subsequent source revisions kept the bootstrap. This explains why idle startup is the first place to intervene. Discovery adds a separate database-dependent delay.

A 390 px Chromium pass covered the homepage, both role pages, Discover, sign in and create account. All six public routes returned HTTP 200 without horizontal overflow or page-level JavaScript exceptions. The warm homepage reached largest contentful paint in 1.88 seconds on that pass.

## Gaps and actions

| Priority | Finding | Action |
| --- | --- | --- |
| P0 | Public homepage waited over 22 seconds before returning any HTML on the first request. | Keep one minimum web replica in Azure Container Apps Consumption. Verify warm capacity after an idle window. |
| P0 | A new replica depends on GitHub and the package index before it can serve traffic. | Publish the existing Dockerfile web target as a release image. Deploy its digest with the image's own startup command. Keep existing environment settings, HTTPS ingress, and health probes. |
| P0 | Public site serves the earlier design. The reviewed homepage, signup and booking inbox are in the release candidate. | Verify migrations 016 and 017 on a disposable PostGIS database before exposing account setup or social connections. Smoke-test the candidate and verify the active Azure revision before marking the release live. |
| P1 | Discovery took 3.86 seconds on its first sample even after the homepage was warm. | Measure database connection and query time independently. Inspect the current pool and search-cache settings and whether Neon had slept. |
| P1 | Mobile auth fetched a 62 KB image that only appears on desktop and a 33 KB Google icon displayed at 18 px. | Restrict the image to the desktop CSS breakpoint and ship a smaller copy of the icon. |
| P1 | The candidate downloaded about 196 KB of showcase JavaScript during the first homepage visit. | Load the interactive showcase when its stage enters view. Keep the initial example and navigation available in server-rendered HTML. |
| P1 | The live signup and Google buttons render. An external OTP delivery or OAuth exchange has yet to be verified on the active revision. | Run one authorized inbox test and one test-user OAuth flow, then inspect the provider and application logs for failures. |

## Hosting decision

Keep Azure Container Apps Consumption and configure one minimum web replica for the public release. This removes routine scale-to-zero wake-ups while preserving autoscaling. One replica reduces startup delays but does not provide redundancy. A second minimum replica can be evaluated if availability requirements and budget justify it. Idle replica usage can be billed after the monthly free allowance. Confirm the Malaysia West estimate in Azure before approving ongoing spend. [Scaling](https://learn.microsoft.com/en-us/azure/container-apps/scale-app) · [Billing](https://learn.microsoft.com/en-us/azure/container-apps/billing)

A fixed-size Azure App Service plan or VM also stays running and changes the cost model. A static homepage on a CDN can serve the first page fast while leaving discovery and authentication dependent on app and database startup. Neither move is necessary to address the measured first-response gap. [Azure cold-start guidance](https://learn.microsoft.com/en-us/azure/container-apps/cold-start)

Post-release verification should compare the first homepage and discovery requests after an idle window with repeated requests. Record TTFB, HTTP status and active revision. Then check signup, an OTP received in the test inbox, Google sign-in with a test user, and a complete two-participant booking message round trip. Avoid treating warm reachability as evidence that the cold-start gap is closed.

## Candidate verification

Chromium passed the deferred demo, keyboard tab switching, no-JavaScript fallback, and overflow checks at 360, 390, 834, and 1440 px. The 390 px homepage transferred 35.4 KB of assets during its initial pass with the interactive showcase bundle absent. The desktop auth artwork made no network request at 360, 390, or 834 px, and still appeared at 1440 px. The signup form transferred 122 KB of assets at 390 px after the changes. The frontend build and chat polling test passed. The Python suite ran 52 cases with 34 skipped because the Cloud disk had no space to create a disposable database. Building the Docker image also requires available disk or a remote builder.
