# NearCollab development workflow

## Start and scope
1. Inspect git status, repo structure, and relevant code and documentation.
2. State the user outcome and 2–5 observable acceptance criteria. For changes crossing layers, make a short implementation plan.
3. Read the PRD for scope, SSD for architecture, and Process and Data Contract for entities and states. Record reversible assumptions. Resolve conflicts affecting pricing, permissions, schema, or booking behavior before implementing that part.
4. Use targeted searches and bounded logs. Verify unfamiliar APIs against official docs. Carry forward the last verified state, next task, blockers and relevant paths between threads.

## Implement and debug
- Presentation handles HTTP and templates. Application coordinates use cases and transactions. Domain owns business rules and state transitions. Infrastructure integrates databases and providers.
- Use explicit names, ordinary control flow, small scoped diffs and a single source for each rule. Reuse existing behavior. Isolate integrations at their boundary.
- Validate inputs server-side and enforce ownership, roles and valid transitions. Add structured logs with correlation IDs and redact location, contact and payment details.
- Reproduce a bug, trace the failing layer, and fix its cause. Add a regression check when existing coverage would miss it.
- Update affected contracts and docs with behavior changes. Never claim a check passed without evidence.

## UI and assets
- Open the relevant board in [ui-reference-v2](ui-reference-v2/README.md) and read the [UI gap fixes](ui-reference-v2/UI-GAP-FIXES.md). Use the current light blue and white theme and keep one obvious primary action per screen.
- Check at 360px, 390px and desktop width. Walk actual role-specific flows, including keyboard focus and loading, empty, error and success states.
- Business users can preview work and invite. Creators see payout, scope and date before expressing interest. Surface incomplete profile setup in account and notifications.
- Use professional generated artwork for the landing and categories when useful. Use actual creator work for portfolios, and label demo examples. If image generation is unavailable, record an asset brief and mark the placeholder.

## AWS from the first slice
- Keep API and worker configuration in SAM. Persist durable state in PostgreSQL, S3 or another documented service. Keep sensitive settings external to source.
- Use PostGIS radius filtering with pagination and test query plans on representative data before adding indexes.
- Use scoped uploads, validate bytes before publication, and retry notifications safely. Verify signed payment webhooks and handle duplicates and out-of-order delivery.
- Validate and build SAM, and use local API checks for rapid iteration. Verify IAM, AWS integrations, database compatibility, cold resume and costs in staging.
- Keep live payment credentials and production deployment gated by authorization.

## Build order
1. Foundation — FastAPI/Jinja shell, health endpoint, migration path, SAM validation and responsive landing.
2. Discovery — registration, profiles, indexed nearby search and match reasons.
3. Campaigns — briefs, invitations, creator responses and email/in-app alerts.
4. Booking — immutable terms, chat, drafts, revisions, approval, delivery and disputes.
5. Payments — sandbox checkout, payout, refund and webhook reconciliation.
6. Pilot — staging, mobile checks for both roles, monitoring, cost budget, migration rehearsal and rollback.
7. Production — verify prerequisites, deploy with authorization, smoke-test both roles and monitor.

## Close each slice
Run focused checks during iteration and the relevant suite before handoff. For UI use a browser. For infrastructure distinguish local simulation from cloud verification. Review the diff for unrelated changes and secret exposure. Report what changed, commands and outcomes, run instructions and pending checks.

References: [OpenAI Codex workflows](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex), [AWS SAM local API](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-cli-command-reference-sam-local-start-api.html).
