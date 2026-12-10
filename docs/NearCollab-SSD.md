# NearCollab V1 Software System Design
Draft baseline · 10 December 2026

## Architecture
One FastAPI modular monolith with four layers. Presentation owns Jinja pages, API handlers and request/response validation. Application owns use cases and transactions. Domain owns booking, matching and payment rules. Infrastructure owns SQL, AWS and payment integrations. Domain stays independent of framework and storage. Version reusable JSON endpoints under /api/v1.

CloudFront routes static assets to a private S3 origin and application routes to API Gateway HTTP API → Lambda (FastAPI ASGI adapter). Disable shared caching for account and booking responses. Use responsive HTML/CSS and modular JavaScript. Same-origin PWA manifest and service worker cache public static assets and an offline shell. Campaign data and checkout require a connection.

Aurora PostgreSQL Serverless v2 + PostGIS is the database candidate. Start with one writer in Mumbai, a compatible engine, and test RDS Data API adapter and transactional behavior before selecting production connectivity. Validate PostGIS extensions, auto-pause and cold-resume latency with a deployment spike. Avoid persistent connections and RDS Proxy if zero-ACU auto-pause is required. Lambda is request/event driven. Storage, backups, logging, delivery and database activity still cost money. Use AWS SAM, CloudWatch alarms, budgets and separate dev/prod config. Track p95 warm/cold search, DB ACU, media egress and notification failures.

## Search and matching
- Ask for one-time location permission or allow locality selection. Store the creator's chosen service-area center and range and the merchant's campaign location. Publicly show locality only. Search uses campaign location as origin. Use a 10 km default and 50 km ceiling.
- Store geography(Point,4326) and GiST index on discoverable creator locations. Use ST_DWithin with request radius to bound candidates, then enforce creator travel radius. Apply active status, format, budget and availability filters. Rank by text relevance, niche and audience fit, then distance with stable ID tie-breaker. Use keyset pagination. Unknown audience data remains unknown.
- Start with GIN on normalized creator search text for name, niche and curated aliases (including common Roman Hindi terms). Evaluate pg_trgm after typo tests. Add B-tree indexes for high-use booking/invite feeds and unique business constraints. Inspect EXPLAIN ANALYZE on realistic datasets before adding indexes or external search.
- Empty results explain why and offer a larger radius or alternative filters. Never silently relax eligibility.

## Media, notifications and payment
- FastAPI authorizes uploads, issues short-lived presigned uploads with unique object keys and size/type constraints. S3 quarantine event triggers validation and preview publication. Verify actual bytes and access policy. Private drafts use short-lived authorized delivery. Abort incomplete uploads and expire abandoned objects.
- Store notification/outbox row with the originating transaction. Dispatch after commit with recovery polling for stranded rows; relay to SQS → Lambda → SES. Use retry/backoff, deduplication and DLQ. Persist per-recipient delivery status. SES account production access and verified sender are launch dependencies. Browser push can follow email/in-app delivery.
- Provider adapter supports authorization/capture status, payout, refund and reconciliation. Verify signature against raw webhook payload, check amount/currency/order, enforce event uniqueness and handle out-of-order delivery. Booking updates and payout commands must be idempotent. Verify Razorpay Route eligibility, linked account onboarding, supported settlement holds and refunds before enabling live checkout. Use test mode first.

## Security and acceptance
Server-enforced ownership and role checks, secure cookie sessions, CSRF on writes, OTP and invite limits, schema validation, parameterized queries and least-privilege IAM. Keep secrets outside source control. Audit sensitive changes and omit private locations, tokens and payment details from logs. Redact or delete location and media per documented retention and support workflow.
Test cross-account access, radius boundaries, unknown metrics, concurrent selection, expired checkout, webhook replay/out-of-order delivery, invalid upload, retries and mobile install/sign-out. Run a staging flow with two accounts and a provider sandbox before enabling payments.

Sources: [AWS Aurora auto-pause](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html), [Data API compatibility](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Concepts.Aurora_Fea_Regions_DB-eng.Feature.Data_API.html), [ST_DWithin](https://postgis.net/docs/ST_DWithin.html), [S3 presigned uploads](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html), [Razorpay Route](https://razorpay.com/docs/payments/route/).
