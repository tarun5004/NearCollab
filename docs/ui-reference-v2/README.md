# NearCollab responsive UI references

Use these boards for V1 layout and hierarchy. Each board shows the main desktop and mobile views, with supporting state panels where relevant. See [UI gap fixes](UI-GAP-FIXES.md) for the exact interaction and copy decisions. The [PRD](../NearCollab-PRD.md) and [process/data contract](../NearCollab-Process-and-Data-Contract.md) define scope and business rules. [Earlier concepts](../ui-reference/README.md) are archived references.

| Board | Flow |
|---|---|
| [01 Landing and sign-in](01-landing-and-sign-in.png) | Location, discovery CTA, email OTP, role selection |
| [02 Business and quick campaign](02-business-and-quick-campaign.png) | Four-field search setup, creator matches, brief review and invite |
| [03 Search and work samples](03-search-and-work-samples.png) | Radius, budget, portfolio previews, fit reasons and empty results |
| [04 Creator offers and onboarding](04-creator-offers-and-onboarding.png) | Payout, posting scope, usage, availability and portfolio upload |
| [05 Booking chat and drafts](05-booking-chat-and-drafts.png) | Messages, terms, review, revised draft, live URL and file delivery |
| [06 Checkout, payout and support](06-checkout-payout-and-support.png) | Fee breakdown, payment confirmation, payout, issues and rebooking |
| [07 Notifications and account](07-notifications-and-account.png) | Alerts, preferences, install, tour and sign out |

## Theme

| Token | Value |
|---|---|
| Canvas | Warm green-white `#F7F9F4` |
| Headings and wordmark | Deep green `#162F23` |
| Primary actions | Yellow `#F8D958` with dark text |
| Cards | White with soft green borders and clear active states |
| Typography | Manrope for body text and Bricolage Grotesque for titles and wordmark |

Use the boards above for screen hierarchy. A 40 px search or locality control fits the mobile entry panel. Keep the primary button and media picker at least 44 px tall. Start two-line editors at 60 px and booking messages at 48 px. Allow vertical resize and respect reduced-motion preferences.

Keep location easy to find. Use side-by-side content on desktop where useful. Stack mobile content, keep role-specific navigation and make the primary action easy to reach. Label example content as sample data. Use real work and verified provenance for live profiles and claims.
