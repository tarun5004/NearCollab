const guide = document.querySelector("[data-page-guide]");
const main = document.querySelector("[data-guide-screen]");
const dialog = guide.querySelector("dialog");
const invite = guide.querySelector(".guide-invite");
const nav = ".workspace-mobile-nav, .workspace-desktop-nav";
const stepsByPage = {
  home: [
    [".business-entry", "Book a creator", "Choose this if you run a shop or brand and want a reel or product shoot."],
    [".creator-entry", "Get paid to create", "Start a creator profile with your rates and work samples so nearby businesses can invite you."],
    [".market-quick", "Search by shoot locality", "Pick where the shoot will happen, then compare creators before signing in."],
  ],
  "business-entry": [
    [".public-search", "Find local creators", "Pick the shoot locality to see creators, their rates and examples of their work."],
    [".entry-secondary", "Start with a shoot brief", "If you already know the date and budget, create a brief and find matching creators."],
  ],
  "creator-entry": [
    [".entry-action", "Set up your creator profile", "Sign in and add the work, rates and dates you want businesses to see."],
    [".role-steps", "From offer to payout", "Review the brief and payout before replying. Follow the booked job through delivery."],
  ],
  "creator-home": [
    [".workspace-hero", "Your next action", "This card shows the profile, offer or booking task you can do next."],
    [".workspace-quick", "Find your paid work", "Open Paid offers to review a brief or Bookings & payouts to track confirmed work."],
    [nav, "Move between sections", "Use Offers to reply, Bookings to chat and deliver, and Alerts for updates."],
  ],
  "business-home": [
    [".workspace-hero", "Your next action", "Start a shoot brief or pick up an existing campaign or booking."],
    [".workspace-quick", "Start with your goal", "Find creators to compare options, or open a shoot brief if you know the date and budget."],
    [nav, "Follow a job", "Use Campaigns for invitations and replies. Open Bookings for messages, drafts and delivery."],
  ],
  discover: [
    [".discovery-filters", "Find creators near the shoot", "Search by locality, date or budget to see people who fit the job."],
    [".creator-match, .creator-card", "Compare work and rates", "Open a sample, compare format and starting price, then review the brief before inviting."],
  ],
  campaign: [
    [".campaign-fields, .campaign-panel", "Build your shoot brief", "Add the date, locality and budget. Review the deliverable and payout before sending an invite."],
  ],
  offers: [["main h1", "Review paid offers", "Open an invitation and check payout, shoot date, posting and usage before replying."]],
  offer: [["main h1", "Read the offer before replying", "Check what you’ll make, if you’ll post it, and how much you’ll be paid."]],
  bookings: [["main h1", "Find booked work", "Open a booking to find the next action, conversation and agreed terms."]],
  booking: [
    [".booking-tabs", "Choose a booking section", "Messages are for chat, Details for drafts and next actions, and Terms for the agreed scope and payout."],
    [".booking-details, .message-composer", "Pick up where you left off", "Follow the current booking action or use Messages to coordinate with the other person."],
  ],
  profile: [
    [".setup-heading", "Let businesses find you", "Fill in your locality, rates and availability. Save privately or publish when you’re ready."],
    [".profile-photo", "Add a photo", "Tap your photo, choose one from your gallery and save the preview."],
    [".setup-index", "Jump to a section", "Use these links to find portfolio links, rates and availability."],
  ],
  feed: [["#feed-title", "Share an update", "Choose a photo or video, add a caption and post it for signed-in members."]],
  alerts: [["main h1", "Find what needs attention", "Open an alert to go straight to its offer, booking, draft or payout."]],
  settings: [["main h1", "Manage your account", "Change communication and privacy settings from this screen."]],
  checkout: [["main h1", "Check the total", "Review the creator payout, any platform fee and the full amount before paying."]],
  "creator-public": [["main h1", "Review the creator’s work", "Check rates, work samples and available dates before starting a brief."]],
  saved: [["main h1", "Compare saved creators", "Open a saved profile to revisit their work and rates before inviting them."]],
  signIn: [["main h1", "Use email to sign in", "Follow the steps to verify your email and open the workspace for your role."]],
  tour: [
    ["main h1", "Learn your workspace", "Read the quick steps for your role on this page."],
    [".tour", "Continue when ready", "Use Continue to see work for your role or Skip tour to return to your account."],
  ],
};
const screen = main?.dataset.guideScreen;
const steps = (stepsByPage[screen] || []).flatMap(([selector, title, body]) => {
  const target = [...document.querySelectorAll(selector)].find((element) =>
    element.getClientRects().length && !element.closest("[hidden]"));
  return target ? [{ target, title, body }] : [];
});

if (steps.length && typeof dialog.showModal === "function") {
  const key = "nearcollab-guide-v1:" + screen;
  const next = dialog.querySelector("[data-guide-next]");
  const back = dialog.querySelector("[data-guide-back]");
  let index = 0;
  let highlighted;
  let opener;
  let seen = false;
  const inline = main.hasAttribute("data-guide-inline");
  const replay = document.querySelector("[data-guide-replay]");
  try { seen = localStorage.getItem(key) === "seen"; } catch {}
  if (!inline) {
    invite.hidden = seen;
    main.before(invite);
  }

  function remember() {
    try { localStorage.setItem(key, "seen"); } catch {}
    invite.hidden = true;
    if (replay && !inline) replay.hidden = false;
  }

  function showStep() {
    highlighted?.removeAttribute("data-guide-highlight");
    const step = steps[index];
    highlighted = step.target;
    highlighted.setAttribute("data-guide-highlight", "");
    dialog.querySelector("[data-guide-progress]").textContent = "Step " + (index + 1) + " of " + steps.length;
    dialog.querySelector("h2").textContent = step.title;
    dialog.querySelector("#guide-body").textContent = step.body;
    back.hidden = index === 0;
    next.textContent = index + 1 === steps.length ? "Done" : "Next";
    highlighted.scrollIntoView({ block: "center", behavior: "instant" });
    dialog.querySelector("h2").focus();
  }

  for (const control of document.querySelectorAll("[data-guide-open]")) {
    if (inline && invite.contains(control)) continue;
    control.hidden = false;
    control.addEventListener("click", (event) => {
      if (dialog.open) return;
      event.preventDefault();
      opener = control;
      index = 0;
      dialog.showModal();
      showStep();
    });
  }
  if (replay && !inline) {
    replay.hidden = !seen;
    main.before(replay);
    replay.addEventListener("click", () => {
      opener = replay;
      index = 0;
      dialog.showModal();
      showStep();
    });
  }
  invite.querySelector("[data-guide-dismiss]").addEventListener("click", remember);
  dialog.querySelector("[data-guide-skip]").addEventListener("click", () => dialog.close());
  back.addEventListener("click", () => { if (index > 0) { index -= 1; showStep(); } });
  next.addEventListener("click", () => {
    index += 1;
    if (index === steps.length) dialog.close();
    else showStep();
  });
  dialog.addEventListener("close", () => {
    highlighted?.removeAttribute("data-guide-highlight");
    const restoreFocus = opener && !invite.contains(opener) ? opener : main.querySelector("h1");
    remember();
    if (restoreFocus?.tagName === "H1") restoreFocus.setAttribute("tabindex", "-1");
    restoreFocus?.focus({ preventScroll: true });
  });
}
