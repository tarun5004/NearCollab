# NearCollab user experience research and redesign
NearCollab helps a business owner book local content for a clear budget and helps a creator turn a paid brief into a delivered job. The interface should make it easy to find the next action, understand the commitment, and see where work and money stand on a phone.

## What we heard

The feedback came from one creator and one business owner, as relayed by the product owner. They struggled to understand the opening screen, find services, and tell what to do next. They described large text and fields on mobile, unclear navigation, unreliable-feeling messages, and a photo picker that lacked a familiar preview flow. This report uses those observations and published research. It contains no new interviews with the two participants.

## What people need

| Moment | Local business owner | Creator |
| --- | --- | --- |
| First visit | Understand that I can hire nearby and see how to start without knowing marketplace terms | Understand what paid work looks like and where to set up my profile |
| Evaluate options | Know whether the creator can shoot in my area, speaks the right language, and fits my budget | See the exact deliverable, date, posting requirement, usage, and INR payout |
| Commit | Review total payment, fee, terms, and what happens after I pay | Know whether my reply is just interest or a confirmed booking |
| Do the work | Find the conversation, latest draft and next action on a phone | Coordinate clearly, submit revisions without confusion, and know what is due |
| Close the job | Know what I approved, how to raise a problem, and where to book again | Distinguish agreed payout from pending, processing and settled money |

## What the research supports

- **Make the key choices visible.** Recognition matters more than remembering where a feature lives. A new visitor should see separate paths to hire and to earn. Signed-in users should have a visible next action and a few role-specific shortcuts. Put less frequent functions such as settings in a labelled menu. [Nielsen Norman Group on recognition](https://www.nngroup.com/articles/recognition-and-recall/) · [Progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/)
- **Guide at the point of need.** A forced tutorial delays the first useful action and asks visitors to remember steps they may never use. Offer a short page tour with Back, Next, Skip and replay, while keeping the next action usable. Keep labels specific to the task, such as “Find creators,” “New shoot brief” and “Paid offers.” [NN/g on mobile onboarding](https://www.nngroup.com/articles/mobile-app-onboarding/) · [Contextual help](https://www.nngroup.com/articles/onboarding-tutorials/)
- **Design the whole transaction.** The customer’s outcome is usable content and a completed payment. Put terms, delivery, payment progress and support within reach from the booking. Collabstr’s public documentation provides an example of how a marketplace explains packages, custom offers and the conditions for release of funds. NearCollab’s own payment rules govern its copy and behavior. [GOV.UK Service Standard](https://www.gov.uk/service-manual/service-standard/point-2-solve-a-whole-problem) · [Collabstr order documentation](https://help.collabstr.com/en/article/how-to-place-an-order-with-an-influencer-j0fgkl)
- **Use the mobile screen for the current decision.** The first viewport should answer what this app does and where to go. Keep one-column reading order where useful, compact fields and enough room for fingers and text zoom. Long forms and job history need natural scrolling, with sections that are easy to jump to. Forcing a whole booking into one screen would reduce readability. [GOV.UK form structure](https://www.gov.uk/service-manual/design/form-structure) · [WCAG 2.2 reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) · [WCAG target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)
- **Treat locality and language as part of fit.** Use locality names, familiar examples like reels and shop shoots, INR amounts and direct explanations of posting and usage rights. India-wide research describes a creator ecosystem across cities and languages. It does not establish what interface language NearCollab users prefer. Test whether participants want clear English, Hindi, or a regional language before translating the full product. [ISB and Hashfame creator economy report](https://prodcd.isb.edu/media/ykmjlwaj/india_creator_economy_interactive_report.html) · [EY India influencer marketing report](https://ey.com/content/dam/ey-unified-site/ey-com/en-in/insights/media-entertainment/ey-state-of-influencer-marketing-in-india-03-04-2024.pdf)

## Changes in this pass

The landing page leads with the two roles and puts locality search in the first mobile screen. It links directly to the steps below. Desktop shows more supporting copy. Workspaces bring frequent actions forward, and the account menu groups settings, alerts and the tour. Compact mobile headings and fields retain readable form text. Core pages have optional, replayable contextual help.

Creator bookings now show the agreed INR payout beside the actual payout state when one exists. Business bookings identify the creator on the other side. Booking messages use a visible send confirmation or retry state. The input stays populated after a request fails, and the same message can be retried using its original request key. Profile photos show a round gallery preview with an explicit Save or Cancel. A later edit keeps an existing uploaded avatar.

## What we verified locally

Chromium checked landing, navigation, discovery and the tour at 360, 390 and 1440 px. In a synthetic demo, a business created a new ₹3,000 shoot brief on mobile, found a creator and invited them at ₹2,900. The creator saw that amount on the offer. A separate seeded job went through creator acceptance and sandbox payment confirmation. Both roles exchanged messages. We deliberately dropped a response after the message was saved and verified that retrying kept one message. We also checked gallery-photo cancel, save and persistence through a later profile edit. The 42-test integration suite, JavaScript chat timer test and SAM validation and build passed. Profile and payment tasks were tested in Chromium with synthetic accounts.

## Earning-platform readiness and next user test

These changes improve orientation and task recovery. A viable marketplace also needs real creator supply in the pilot area, enough owner demand, trustworthy portfolio evidence, support for missed dates or disputes, and working payment and payout operations. The current payment experience is sandbox. Live payout receipt, fulfilment, dispute handling and repeat use remain to be evaluated.

Run two moderated sessions with the original reviewers and recruit at least four more people per role for the next pass. Include a smaller Android phone, an iPhone and a slow or interrupted network. Give tasks without naming interface labels.

| Task | Evidence to record |
| --- | --- |
| Business owner books a product reel in their area with a ₹3,000 budget | First path chosen, ability to compare fit, time to send an invite, and whether they can explain the quoted total and the next action |
| Creator sets up a profile and reviews a job | Whether they find rates, dates and gallery photo without help, and can state the payout and posting requirement before replying |
| Both sides coordinate after booking | Whether each can find Messages and recover from a lost response without a duplicate, then find the draft and agreed terms |
| Creator delivers and checks payment | Whether they can find the payout state and explain what remains before settlement |
| Business dislikes the first draft | Whether they find revision or support, understand any limit, and can explain how to continue |

Suggested pilot gates are five of six participants per role finding the correct first action within 15 seconds, four of six completing the main path unaided, no duplicate messages on retry, and both roles correctly identifying the next action and payment state. These are proposed criteria. Browser automation checks functionality and viewport behavior. It cannot substitute for watching real people attempt these tasks.
