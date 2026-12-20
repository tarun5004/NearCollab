# NearCollab redesign

The public experience uses a centered headline, one primary search action, direct business and creator paths, and an interactive example stage. The stage pairs existing NearCollab photography with an original dotted and contour-line background in warm yellow and green. Shared card styling carries the same palette and borders into registration, search, profiles, campaigns, account, feed, bookings, checkout and alerts.

## Implementation

- Jinja renders headings, content, links and native forms. The public homepage's React showcase replaces its server-rendered sample when the module loads. Both render from the same example catalog. Role landing pages and authenticated workflow views use the shared styles while keeping their existing server presentation.
- The showcase has roving keyboard focus with ArrowLeft, ArrowRight, Home and End, along with separate labelled panels. The public menu returns focus to its trigger on Escape. The menu, search and both role links work with JavaScript disabled.
- `frontend/src/ui.css` defines the public layout, palette, spacing, type and shared surfaces. Tailwind compiles alongside these rules without loading Preflight into existing forms. `frontend/src/motion.ts` sets the 220 ms tab change and 420 ms one-time lower-section reveal. The reveal starts at 16% visible, travels 12 px and adds 45 ms between items. Both use transform and opacity and respect the system reduced-motion setting. No scroll hijacking or continuous parallax is used.
- Vite builds fixed entry filenames and a hashed shared chunk. FastAPI, Docker and SAM serve the generated assets in the normal static directory. The browser does not require a separate frontend server.
- Search keeps the existing GET endpoint and query names. Role onboarding destinations, OAuth/OTP POSTs, CSRF handling, uploads, authorization, payments, notifications and persisted state all use the existing interfaces.

## Comparison

| Dimension | HuddleMate reference | NearCollab redesign |
| --- | --- | --- |
| Entry hierarchy | Centered display title, short support copy, primary CTA and demo rail | Centered display title and compact locality/search panel, with business and creator actions visible before the showcase |
| Showcase framing | Wide rounded decorative field with a product UI preview | Original green and yellow graphic surrounds a photo and readable booking or offer details |
| Mobile density | Tabs in one horizontally scrollable rail and a short media stage | Two tabs fit at 360 px, and the stage stacks readable details below the photo |
| Scroll and feedback | Sticky storytelling, continuously changing card rotations and animated reviews | Native scrolling with a short optional section reveal, simple tab feedback and no initial hidden content |
| Visual identity | Cool light canvas, blue CTA, Inter and Satoshi | Warm light canvas, forest text, yellow action, Manrope and Bricolage Grotesque |

Reference measurements and the evidence supporting the comparison are in [UI_REFERENCE_AUDIT.md](UI_REFERENCE_AUDIT.md).

## Verification

- Chromium rendered the homepage at 360, 390, 834 and 1440 px. Search preserved keyword/locality parameters, both role links were visible before the example stage, and no page-width overflow was detected. Cold-load cumulative layout shift was at most 0.0010 in the measured run.
- Keyboard tabs and menu dismissal, the creator-to-registration path, locality carryover, reduced motion and the no-script landing fallback passed. Full-page screenshot captures include the homepage at all four widths and role and signup pages at phone and desktop widths.
- The seeded business workspace at 390 px and creator workspace at 1440 px rendered, including navigation to feed, bookings, notifications and the corresponding discover or offers page. The existing Python test suite passed all 50 tests against disposable PostgreSQL/PostGIS.
- TypeScript and Vite production build passed. These browser and integration results cover the local app and sandbox fixtures.

## Product overview and profile setup update

The homepage now introduces both roles, how discovery turns into a campaign and booking, product updates, and common first-booking questions. The cool blue palette uses the HuddleMate audit as a visual reference. The two editorial photos depict a fictional local business and creator collaboration. Responsive WebP variants serve the booking and offer showcase as well as the public role pages.

After either Google or email verification, new accounts choose a role and fill out `/account/setup`. Business profiles require the owner's name, business name, activity, locality and shop or service area. Instagram is optional for a business and required for a creator. TikTok and YouTube are optional for creators. Validated creator social URLs are displayed on published profiles. Completing setup does not claim ownership of a social account.

New accounts can return to the dashboard and inbox before finishing. Protected workflows require a completed profile. Existing role accounts retain their access and receive the same inline reminder until details are saved. The reminder is rendered from persisted profile state, so it does not create duplicate inbox entries. Page-tour prompts and their scripts were removed. Old tour links redirect to the account.

Apply migration `016_account_setup.sql` before releasing the updated application to a database-backed environment.

## Social V1

The workspace now foregrounds a chronological local feed, photo and video publishing,
creator discovery, account profiles, and alerts. The post stream uses dividers and
full-width media. Mobile navigation gives Create its own entry and keeps existing
booking and offer destinations available through the account menu. Returning users
land in the feed when they have no requested continuation.

The design draws on the useful idea of a chronological photo/video feed and keeps
NearCollab’s visual system and independent business-and-creator purpose.
[Meta’s feed announcement](https://about.fb.com/news/2022/03/two-new-ways-to-control-your-instagram-feed/)

Social accounts offers provider sign-in and a public-link path. Instagram direct connection
is for professional accounts. YouTube uses its OAuth-authorized channel lookup. NearCollab
discards provider tokens after lookup and does not sync posts or metrics. The OAuth
routes require migration `017_social_connections.sql` and the provider configuration
documented in the README.
[Instagram Login](https://developers.facebook.com/docs/instagram/platform/instagram-api/changelog/)
[YouTube channels.list](https://developers.google.com/youtube/data/reference/rest/v3/channels/list)

## Scroll storytelling

The homepage keeps the headline static and plays an original silent six-second
walkthrough for the selected Example booking or Example offer tab. The video
loads on playback, starts automatically when 55% visible, and pauses when it
leaves that range or the browser tab is hidden. A manual play control remains
available with reduced motion.

Four local collaboration problems appear immediately after the showcase.
The first panel stays level and the next three rotate toward 12°, 9° and 7°
as they approach their sticky stops. The panel rotation runs only while the
section is visible. Short viewports and reduced-motion settings receive a
plain reading sequence. NearCollab sets its own scroll distance and spacing.
