# Creator and business walkthrough

## Paths to repeat

Use separate browser sessions for the creator and business. In the preview,
use the two demo accounts. For a clean signup test use the local SMTP inbox
and separate test email addresses.

1. Creator signs up by email, publishes a profile with rates and availability,
   and opens the creator workspace.
2. Business finds the creator by locality, budget and posting format, selects
   a shoot date, reviews the brief and sends an invite.
3. Creator reviews the payout, scope, usage and review window, then responds.
   Business checks the replies, opens checkout and simulates capture.
4. Business sends a booking message. Creator opens it from the notification,
   follows Details to upload a playable MP4, and submits a revision after
   the business requests one.
5. Business checks Terms and approves the latest draft. Repeat this part for
   both delivery paths. Create + post requires a live URL. Create only
   requires a final MP4 and explicit acceptance by the business.
6. Creator checks payout and simulates settlement. Business submits a review
   and opens Book again to confirm its previous campaign details carry over.

Check the workspaces, review controls and revised-draft panel at 360 px,
390 px and desktop width.

## Gaps corrected during the walkthrough

| What interrupted the flow | What changed |
|---|---|
| Account pages listed destinations without explaining where the creator or owner should resume. | Each role has a workspace. Fresh accounts get a first action. In-progress campaigns, bookings and offers give context to the next action. |
| Draft review, file history and chat shared the same surface. | Details opens on the next role-specific action. Messages has its own composer. Terms shows the agreed scope and revision limit. |
| Notifications for different bookings used identical message headlines, and the message link landed on booking details. | New booking notifications name the counterparty and project. The messages action opens the right conversation. |
| A creator could still see the previous draft-submitted confirmation after receiving a revision request. | Confirmation text is shown only while the current booking state supports it. |
| The person waiting for another participant had to know when to reload. | Campaigns and bookings show context-specific controls for checking replies, feedback and delivery. |
| A submitted review led back to the same empty review form. | The completed booking shows the saved rating and review text. |

## Current boundaries

Payment and payout checks use the sandbox simulator. Private MP4 uploads use
the current 4 MiB limit. This walkthrough covers Chromium viewport sizes and
the two product roles. Real-device keyboard behavior and provider settlement
remain separate verification steps.
