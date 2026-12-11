# NearCollab marketplace interface refresh

This pass uses the supplied Flipkart, Substack and mobile design screenshots as references for visual hierarchy and navigation. NearCollab keeps its own forest, lime and cream palette, local creator imagery and booking workflow. The main tasks are to find nearby work, review scope and cost, and follow a booking from acceptance to payout.

## Patterns applied

| Reference | Pattern | NearCollab |
| --- | --- | --- |
| Flipkart mobile | Search and delivery location are easy to spot before browsing. Compact category links help customers start. | Creator search and shoot locality form one opening section. Category links have real search URLs. |
| Substack mobile | A clear title and icon plus label navigation. Dense metadata stays subordinate to the work or conversation. | Consistent small-screen heading scale, five labelled workspace destinations, compact cards, visibly selected tabs and quiet secondary metadata. |
| TripGlide, Hamza Akhtar | Exploration, details and booking have distinct visual priority. The detail view still makes the next action obvious. | A labelled photo example on landing. Creator cards show rates first and keep portfolio, availability and match reasons within reach. Booking details keep the relevant action prominent. |
| MediCover, Phenomenon Studio | Cards group related information and expose details when they become relevant. | Workspaces group next action, shortcuts and recent work. Discovery leads with rates and actions. Evidence can be expanded without leaving the card. |
| Velvet Passport, Empiric Infotech | A marketplace can serve businesses and creators through complementary journeys. | Different landing entries, different workspace shortcuts and a paired demonstration for the two roles. |

Sources: [TripGlide on Dribbble](https://dribbble.com/shots/26845878-Scenic-TripGlide-Modern-Travel-Booking-App-UI-Concept-Figma) · [MediCover on Dribbble](https://dribbble.com/shots/26259984-MediCover-Mobile-App-Design-with-Insurance-Dashboard) · [Velvet Passport on Dribbble](https://dribbble.com/shots/24376393-Velvet-Passport-Influencer-Businesses-Collab-Mobile-App) · [Home services booking concept on Dribbble](https://dribbble.com/shots/27292750-Home-Services-Booking-App-UI-Design-Cost-Guide-UX)

## Implementation decision

Keep the server-rendered FastAPI and Jinja pages for this delivery. Their existing forms and focused JavaScript modules already own the current search, media, chat and tour behavior. A shared marketplace stylesheet and reusable navigation icons solve the visual inconsistency without rebuilding authentication, uploads or access control. Re-evaluate React and TypeScript for an isolated component if a richer multi-step brief or inbox needs substantially more shared client-side state.

## Demo path

Start at the sandbox demo directory at `/sign-in/demo`. Open the business and creator in separate browser sessions so each keeps its own login. Search by locality, inspect a creator, send an agreed brief, accept the offer, run sandbox checkout and open the booking. Check chat, upload and revise a draft, approve it, share delivery and simulate settlement. Feed uploads, the creator profile and alerts are available from the same sandbox. Demo payments and settlements use fictional data.

Chromium checks covered landing, discovery, demo entry and creator workspace at 360, 390 and 1440 pixels. The two-role sandbox walkthrough completed checkout, chat, revision, delivery, settlement and a photo feed post. The PostGIS integration suite and the booking chat frontend test also passed.

The [previous UX research report](User-Experience-Research.md) describes the user feedback and proposes a moderated pilot with both roles. Technical demo checks measure functionality and layout. They do not measure real-user learning or conversion.
