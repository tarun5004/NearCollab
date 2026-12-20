# NearCollab V1 Process and Data Contract
Draft baseline · 10 December 2026

## Actors and flow
1. Business posts a funded-intent brief with campaign location, date, scope and payout. Creator opts in to invitations and sets availability. Ranking proposes eligible creators and shows reasons.
2. Business sends targeted invites. Creator accepts interest or declines. An expired invitation cannot create a new booking.
3. Business selects a creator and checks out. Persist an immutable terms snapshot. Confirm only on verified payment capture. Booking confirmation releases coordination details to both parties.
4. Creator submits draft in the booking workspace. Business approves or requests an in-scope revision. For create + post, require a live URL after approval. For create only, record accepted file delivery.
5. Release payout after the applicable condition and confirm settlement from the provider. Issue a review invitation and enable rebook from the old brief.
6. If a deadline passes, notify both parties and route to support. Before pilot, publish review-window length and cancellation rules. V1 uses manual review for contested cases and late approvals, with audited support decisions.

## Canonical entities
| Entity | Required meaning and constraints |
|---|---|
| users, business_profiles | Verified identity channel, role, owner, business name, category, locality. |
| account_details | One setup record per user. Full name, locality, specialty and role-specific details. Creator social links appear on a published creator profile. Legacy users keep access with a reminder. New registrations finish setup before opening protected workflows. |
| google_identities, google_sign_in_attempts | Google subject linked to one local user. Single-use, browser-bound sign-in attempts expire after 10 minutes. |
| social_connections, social_connection_attempts | Provider-confirmed Instagram and YouTube profile links. Connection attempts bind a single-use state to the member session and expire after 10 minutes. Provider access tokens are discarded after lookup. |
| creator_profiles | Locality, private service center, travel radius, niches, languages, rates, availability, moderation state. |
| social_accounts, audience_snapshots | Platform/external ID, ownership status, source and observed date. Null metrics mean unknown. Ownership and metric verification are separate. |
| portfolio_items, media_assets | Actual work, creator role, tags, language, asset owner, object key, moderation/visibility. |
| campaigns, campaign_invites | Business, location, category, audience, schedule, payout, slot, invite status. Unique invite per creator per campaign. V1 campaign has one booking slot. |
| bookings, terms_snapshots | Business/creator/campaign IDs, immutable agreed terms, price and policy version. Lock slot transactionally and enforce one active booking per campaign. |
| feed_posts, feed_local_media | Both roles can reserve and publish an account-owned media post. Captions are up to 2,200 characters and optional. Published rows appear newest first with an immutable timestamp and ID cursor. Local PostgreSQL stores preview media. AWS stores media in private S3. |
| messages, deliverables | Booking-scoped authorship and visibility. Draft version, review decision, live link or accepted asset. |
| payment_orders, payment_events, payouts, refunds | Amounts as integer paise, INR, external references, provider status and unique event key. |
| disputes, reviews, audit_events | Booking-linked support record, completed-booking review, actor/action/time history. |
| notifications, outbox_events | Event ID, recipient, channel, delivery/retry state and dedupe key. |

## Status rules
- Invite: sent → interested / declined / expired. Interest records intent.
- Booking: awaiting_payment → confirmed → draft_review ↔ revision_requested → approved → delivered → completed. Capture confirms, provider settlement completes. Allow explicit cancel/dispute transitions with reason and authorized actor. Late capture on an expired slot goes to reconciliation/refund review.
- Payment: pending → captured / failed → refund_pending / refunded where applicable. Payout: pending → processing → settled / failed. Never infer payout from approval.
- Snapshot fields: amount, fee, date and timezone, posting requirement, deliverables, revisions, usage rights, approval deadline, cancellation and release conditions.

## Implementation handoff
Read PRD, then SSD, then this contract. Use these names and statuses in migrations, APIs and UI copy. Put any incompatible change into all affected files in the same revision. Unverified analytics, payment promises and new scope require explicit decisions in the contract. First implementation slice is registration → creator profile → indexed nearby search → campaign → targeted invite. Next slice is booking, media, checkout and notifications in test mode.

A feed upload reservation has a `post` or `avatar` purpose. Only an existing creator profile can own an avatar. The active avatar is exposed with the public profile or privately to the owner when the profile is unpublished. Avatar uploads never appear in the community feed. With the video worker enabled, a feed video can be pending upload, processing, published or failed. A queued video is visible in the feed after verification and conversion succeed. Repeat publication requests safely return the same state.

Booking chat acknowledges saved messages for the enhanced composer. A retry of the same request key within the same booking and author does not add a message or notification. Creator booking lists show the agreement amount and the recorded payout state as distinct concepts.
