# NearCollab repository instructions

- Start with docs/AI-WORKFLOW.md and the task-relevant sections of the PRD, SSD, and Process and Data Contract.
- Inspect the working tree and preserve existing user changes. Implement one verifiable feature slice at a time.
- Use FastAPI, Jinja2, HTML/CSS/vanilla JS, and PostgreSQL/PostGIS. Preserve the presentation, application, domain, and infrastructure layers.
- Design for AWS Lambda and SAM from the first slice. Keep durable state outside Lambda.
- For UI work, use [the current responsive reference](docs/ui-reference-v2/README.md) and [UI gap fixes](docs/ui-reference-v2/UI-GAP-FIXES.md). Open the relevant mobile and desktop board before editing. Follow the cream, forest and lime theme, role-specific navigation and screen hierarchy. Use the gap fixes and product/data contracts for behavior and copy. Verify the implemented flow at 360 px, 390 px and desktop widths.
- Ground claims in code, documentation, command output, or browser results. Distinguish passed checks from unverified behavior.
- Commit, push, or deploy to production only with explicit authorization.
