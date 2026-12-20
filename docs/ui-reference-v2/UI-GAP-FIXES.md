# UI gap fixes and implementation checks

| Screen | Revised behavior |
|---|---|
| Landing and sign-in | Keep hiring, creator onboarding and manual locality search in the first mobile section. Use email OTP. Label the hero booking as an example. Use the copy “Agree on the scope, shoot date, and price before the shoot.” |
| Quick campaign | Start with goal, locality, shoot date and budget. Show matches first. Before Send invite, require explicit Create only / Create + post, deliverable, payout, revisions and usage terms. Keep this selector even where board 02 omits it. |
| Discovery | Show portfolio samples, availability, language and the reason for the match. Display separate rates for video only and video + creator post where offered, with starting prices clearly labeled. Distinguish shoot locality from audience city. Show source and date for known metrics and Unknown otherwise. Offer a larger radius on empty results. |
| Creator offer | Show payout, deliverable, shoot date, content usage and payment condition as distinct fields. Expose the agreed review deadline. After “I'm interested”, show “Waiting for business to book”. Business sees “Review & pay” after selection. Handle expired invites. |
| Booking chat | Keep message sending separate from draft review. Show only actions allowed for the current role and booking state. Business can request a revision or approve. Creator can upload a revised draft, submit a live link for Create + post, or deliver the final file for Create only. On mobile use Messages, Details and Terms tabs. Keep unsent text after a failed request and confirm when the same send key has been accepted. Render the revision limit from the agreed terms everywhere. Board 05 has conflicting illustrative counts. |
| Checkout and payout | Show creator payout, platform fee and total before payment. Distinguish pending/failed payment from confirmed booking. Display payout Pending, Processing or Settled independently. Surface support for overdue review, disputes and cancellation. Use policy and provider state for refunds and settlement copy. Enable completion actions according to the booking contract. |
| Notifications and account | Offer email and notification links should open the relevant offer, draft or payout. Use Offers, Bookings and Profile for creator navigation and keep notification access consistent. Show a readable unread state, an empty state, preferences, a reminder while account details are incomplete, install entry and sign-out confirmation. |

## Browser checks

- At 360 px, 390 px and desktop widths, a business owner can find a creator within a ₹3,000 budget for a video that the creator posts, explain the difference between the two posting options, and send the invite after reviewing the brief.
- A creator can identify payout, review deadline, usage rights and scope before responding, then tell whether the shoot is confirmed.
- Verify draft review by both roles, mobile chat with the keyboard open, and checkout and payout states against the implemented flow. The boards have had a visual walkthrough. These browser checks apply to the future implementation.
