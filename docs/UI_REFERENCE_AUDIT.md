# HuddleMate visual reference audit

[HuddleMate public homepage](https://huddlemate.ai/) was inspected in Chrome. Computed CSS, layout rectangles, native animation events from the Chrome DevTools Protocol, IntersectionObserver callbacks and scroll samples were captured in Chromium. Viewports were 1440 × 900, 834 × 1112 and 390 × 844 CSS pixels. Tablet and phone runs used touch-enabled contexts. A second phone run requested reduced motion. Coordinates below are CSS pixels from the top of the document unless noted. Media and responsive variants can change height during initialization, so scroll coordinates are specific to the recorded run.

## Section hierarchy and composition

| Order | Region | Observed composition and interaction |
| --- | --- | --- |
| 1 | Global header | Brand, section links and account/download actions on desktop. Compact fixed brand/menu on tablet and mobile. |
| 2 | Hero | Small offer row, a centered headline with one blue phrase, short centered copy and one primary CTA. A separate rounded tab rail controls five demo scenarios. A wide rounded visual stage follows. |
| 3 | Integrations | Centered heading and compatibility content. Hidden at 390 px. |
| 4 | Problem | Centered heading and supporting copy, followed by four numbered cards in a sticky stack and a link into the solution. |
| 5 | Solution | Centered introduction and three product story panels with illustrations and a conversion link. |
| 6 | Features | Grid of feature tiles with a larger front/background comparison tile and a feature-directory link. |
| 7 | How it works | Three large illustrated steps, alternating on desktop and stacked at tablet/phone widths. |
| 8 | Comparison | Heading followed by a multi-column competitor feature matrix. |
| 9 | Pricing and conversion | Three plan cards followed by a larger conversion panel. |
| 10 | Testimonials | Testimonial and avatar strip, with responsive review variants. |
| 11 | FAQ | Disclosure-style question list, initially showing its first answer, and a support CTA. |
| 12 | Closing CTA and footer | Centered CTA with supporting details, then grouped product, legal and comparison links. |

## Computed visual system

| Property | 1440 px | 834 px | 390 px |
| --- | --- | --- | --- |
| H1, Inter 600 | 65 / 71.5, tracking −2.6, 756 px wide | 45 / 49.5, tracking −1.8, 535.5 px wide | 36 / 39.6, tracking −1.44, 360 px wide |
| Main H2, Inter 600 | 50 / 60, tracking −2 | 40 / 48, tracking −1.6 | 30 / 36, tracking −1.2 |
| Hero paragraph, Satoshi 400 | 18 / 25.2, tracking −0.36, 720 px wide | 14 / 19.6, tracking −0.28, 560 px wide | 14 / 19.6, tracking −0.28, 360 px wide |
| Primary CTA label, Inter 600 | 17 / 20.4, tracking −0.51 | Same | Same |
| Main section content | 1200 px, 120 px outer gutter | 700 px, 67 px outer gutter | 360 px, 15 px outer gutter |
| Hero demo stage | 1392 × 703, x24/y639 | 786 × 397, x24/y583 | 386 × 180.4, x2/y544 |
| Hero demo tab rail | 667.3 × 50, centered | 667.3 × 50, centered | 386 × 44, scrollable within rail |
| Fixed header | 1200 × 65.8, x120, top 10 | 629 × 62, x102.5, top 10 | 360 × 62, x15, top 10 |

Primary colors from computed styles include canvas `#F9FBFF`, title `#000000`, body `#666666`, accent `#0066FF`, white `#FFFFFF`, secondary slate `#4B5563`, and translucent accent `rgba(0,102,255,.15)`. Near-black showcase controls use `#0B0B0D` and translucent `rgba(10,16,28,.72)`. The visible stage artwork is separate from these CSS colors. Desktop nav labels compute to Inter 400, 17 / 23.8, tracking −0.68. The promotion copy uses Inter 500, 14 / 22.4, tracking −0.42. The page loads Inter 400/500/600 and Satoshi 400, with Satoshi 500 and Chocolate Classical Sans 400 also observed in the desktop run. The main desktop section groups use 70 px top and 50 px bottom padding with a 50 px internal gap. FAQ uses a 30 px gap. Heading groups use a 15 px gap. Desktop step columns measured approximately 548 and 573 px and collapsed to one column at 834 px.

Stylesheet rules expose main ranges below 810, 810–1199.98, 1200–1439.98 and 1440+. Embedded widgets also declare 600 px and 768 px thresholds. Widths represent distinct layout variants. Desktop links were visible at 1440 px, while tablet and phone showed a hamburger. The fixed header stays near the top during scrolling. Measurements recorded no document-wide overflow in the three baseline captures.

## Motion and interaction

| Behavior | Browser observation |
| --- | --- |
| Demo visibility | At desktop load the demo wrapper began at y575 and intersected at about 41%. At scroll y486 it was fully visible. Observed IntersectionObserver thresholds were 0, .1 and .5 with a zero-pixel root margin. The callback samples establish activation ranges and do not establish the internal media state at every threshold. |
| Sticky problem cards | Computed top offsets are 110, 120, 130 and 140 px at all three widths. In the desktop scroll run the first card moved from 159 px at scroll 2050 to its 110 px stop by 2170. Later cards had different rotation matrices as scroll advanced. Card two varied from roughly 1.7° at y1750 to 2.9° at y2900 while opacity stayed 1. The rotations updated with scroll and do not have an elapsed-time stagger. At y3300 the stack had begun exiting its sticky region. |
| Problem link reveal | An observer reported the arrow fully intersecting at scroll y3402 with viewport top 436 px, threshold 0 and zero root margin. This is the first recorded callback in the sampled sequence, not an exact frame boundary. |
| Testimonial Web Animations | Both animations were registered on a `Review Main` element at scroll y0 in all four runs. The 10,000 ms linear two-keyframe effect holds `translateX(-240px) translateY(90px) scale(0)` at both ends. The 400 ms effect goes from the same transform to `none` using 41 sampled keyframes. Both effects have zero delay and linear timing between samples. No opacity channel was present. The registration timestamp does not establish when the effects become visible. |
| Hero tabs | Five interactive choices and one active panel. Selecting Interview updated the active tab on desktop. Tablet and mobile controls were present and interacted with, but the selected state was false by the later sample, so persistent selection was not verified there. Captured CSS transitions use 180 ms ease with no delay for background/color and desktop shadow. |
| Before/after comparison | A single reveal bar was initialized at 50. Mouse dragging moved it to about 63.1. An ArrowRight press did not change its recorded value in the sample. |
| Testimonials | Tablet/phone variants registered viewport observers on review elements at approximately .01 increments. Their exact visual easing or timing could not be resolved from the observer records. |
| Reduced motion | At 390 px, the two native Web Animation events and sticky-position rules were still visible in the reduced-motion run. The audit did not establish reduced-motion behavior inside embedded media. |

Desktop visuals, mobile visuals, fixed positioning and interaction were checked in Chromium. A general headline stagger, independent parallax timeline, FAQ animation curve, and every browser hover variant were not verified. The proposed dark color palette and example Motion timings supplied separately are design suggestions and were not used as measurement evidence.

## Transfer to NearCollab

NearCollab borrows the centered entry, one prominent search action, a compact navigation surface, controlled showcase tabs and a layered panel with soft background graphics. Existing brand colors, typefaces, demo photography, content, role paths and server forms determine the resulting presentation. The launch page moves directly from search to role paths and a booking example, then to the existing workflow steps. NearCollab uses a short, optional reveal for lower sections and a user-controlled tab change, avoiding continuous scroll motion in marketplace workflows.
