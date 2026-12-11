# NearCollab repository instructions

- Start with docs/AI-WORKFLOW.md and the task-relevant sections of the PRD, SSD, and Process and Data Contract.
- Inspect the working tree and preserve existing user changes. Implement one verifiable feature slice at a time.
- Use FastAPI, Jinja2, HTML/CSS/vanilla JS, and PostgreSQL/PostGIS. Use a feature-first modular monolith. Inside each business feature, keep presentation (HTTP), application (use cases), domain (business rules), and infrastructure (database and provider adapters) separate. Keep the Foundation entrypoints in app/main.py, app/settings.py, and app/lambda_handler.py, the shared web shell in app/web/, and shared database setup in app/db/. Keep migrations/, tests/, and template.yaml at the repository root. Add app/features/creators/ when Discovery starts and add other features as their milestones need them.
- Design for AWS Lambda and SAM from the first slice. Keep durable state outside Lambda.
- For UI work, use [the responsive reference and current theme](docs/ui-reference-v2/README.md) and [UI gap fixes](docs/ui-reference-v2/UI-GAP-FIXES.md). Open the relevant mobile and desktop board before editing. Follow the light green and yellow theme, compact controls, role-specific navigation and screen hierarchy. Use the gap fixes and product/data contracts for behavior and copy. Verify the implemented flow at 360 px, 390 px and desktop widths.
- Ground claims in code, documentation, command output, or browser results. Distinguish passed checks from unverified behavior.
- Commit, push, or deploy to production only with explicit authorization.
