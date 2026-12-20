const thread = document.querySelector("[data-updates]");
const status = document.querySelector("[data-chat-status]");
const statusWrap = document.querySelector("[data-chat-status-wrap]");
const interval = 5000;
const idleLimit = 120000;
let cursor = thread.dataset.cursor;
let timer;
let polling = false;
let pollAgain = false;
let stopped = false;
let failures = 0;
let quietChecks = 0;
let lastActivity = Date.now();

function setStatus(message = "") {
  status.textContent = message;
  status.hidden = !message;
  if (statusWrap) statusWrap.hidden = !message;
}

function schedule(delay) {
  clearTimeout(timer);
  if (document.hidden || stopped || !navigator.onLine) return;
  const remaining = idleLimit - (Date.now() - lastActivity);
  timer = setTimeout(poll, Math.max(0, Math.min(delay, remaining)));
}

function appendMessages(messages) {
  if (!messages.length) return;
  const nearBottom = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 55;
  const content = thread.querySelector(".dm-thread-content");
  const template = document.querySelector("#dm-message-template");
  const timezone = thread.dataset.timezone;
  const dayKey = new Intl.DateTimeFormat("en-GB", {
    timeZone: timezone, year: "numeric", month: "2-digit", day: "2-digit",
  });
  const dayLabel = new Intl.DateTimeFormat("en-GB", { timeZone: timezone, dateStyle: "medium" });
  let previousDay = content.querySelector(".dm-thread-date:last-of-type")?.dataset.day;
  thread.querySelector("[data-empty-thread]")?.remove();
  for (const message of messages) {
    if (message.sent_at) {
      const date = new Date(message.sent_at);
      const parts = dayKey.formatToParts(date);
      const part = (type) => parts.find((item) => item.type === type).value;
      const day = `${part("year")}-${part("month")}-${part("day")}`;
      if (day !== previousDay) {
        const marker = document.createElement("time");
        marker.className = "dm-thread-date";
        marker.dateTime = message.sent_at;
        marker.dataset.day = day;
        marker.textContent = dayLabel.format(date);
        content.append(marker);
        previousDay = day;
      }
    }
    const article = template.content.firstElementChild.cloneNode(true);
    article.classList.toggle("own", message.own);
    if (message.own) article.querySelector(".dm-avatar").remove();
    article.querySelector("strong").textContent = message.own ? "You" : message.author;
    article.querySelector("p").textContent = message.body;
    content.append(article);
    cursor = message.id;
  }
  if (nearBottom) thread.scrollTop = thread.scrollHeight;
}

async function poll() {
  if (document.hidden || polling || stopped || !navigator.onLine) return;
  if (Date.now() - lastActivity >= idleLimit) {
    setStatus("Updates paused.");
    return;
  }
  polling = true;
  let delay;
  let retryAfter = 0;
  try {
    const response = await fetch(`${thread.dataset.updates}?after=${encodeURIComponent(cursor)}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    if (response.status === 401 || response.status === 404) {
      stopped = true;
      setStatus(response.status === 401
        ? "Sign in again to receive new messages."
        : "This conversation is unavailable. Refresh to check the booking.");
      return;
    }
    if (!response.ok) {
      retryAfter = Number(response.headers.get("Retry-After")) * 1000 || 0;
      throw new Error();
    }
    const updates = await response.json();
    appendMessages(updates.messages);
    failures = 0;
    setStatus();
    if (updates.messages.length) {
      lastActivity = Date.now();
      quietChecks = 0;
    } else {
      quietChecks += 1;
    }
    delay = updates.more ? 0 : Math.min(30000, interval * 2 ** quietChecks) + Math.random() * 1000;
  } catch {
    failures += 1;
    delay = Math.max(retryAfter, Math.min(60000, interval * 2 ** failures)) + Math.random() * 1000;
    setStatus("Reconnecting to this conversation…");
  } finally {
    polling = false;
    schedule(pollAgain ? 0 : delay);
    pollAgain = false;
  }
}

function resume() {
  if (document.hidden) {
    clearTimeout(timer);
    return;
  }
  lastActivity = Date.now();
  quietChecks = 0;
  if (polling) pollAgain = true;
  else schedule(0);
}

document.addEventListener("visibilitychange", resume);
window.addEventListener("online", resume);
window.addEventListener("offline", () => clearTimeout(timer));
const composer = document.querySelector(".message-composer");
composer?.addEventListener("focusin", resume);
const refresh = document.querySelector("[data-chat-refresh]");
refresh?.addEventListener("click", (event) => {
  if (stopped) return;
  event.preventDefault();
  resume();
});

if (composer?.querySelector) {
  const field = composer.querySelector("textarea");
  const requestId = composer.querySelector('[name="request_id"]');
  const button = composer.querySelector("button");
  const sendStatus = composer.querySelector("[data-send-status]");
  let attemptedText;
  thread.scrollTop = thread.scrollHeight;
  let atBottom = true;
  thread.addEventListener("scroll", () => {
    atBottom = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 55;
  }, { passive: true });
  const resize = new ResizeObserver(() => {
    if (atBottom) thread.scrollTop = thread.scrollHeight;
  });
  resize.observe(thread);
  const viewport = window.visualViewport;
  if (viewport) {
    const fitComposer = () => {
      const inset = window.innerHeight - viewport.height;
      if (document.activeElement === field && viewport.scale === 1 && inset > 1) {
        document.body.style.setProperty("--dm-visible-height", `${viewport.height}px`);
      } else {
        document.body.style.removeProperty("--dm-visible-height");
      }
    };
    viewport.addEventListener("resize", fitComposer);
    field.addEventListener("blur", fitComposer);
  }
  composer.addEventListener("submit", async (event) => {
    if (!globalThis.crypto?.randomUUID) return;
    event.preventDefault();
    if (button.disabled) return;
    if (!navigator.onLine) {
      sendStatus.textContent = "You’re offline. Your message is still here. Send it when you reconnect.";
      return;
    }
    if (attemptedText !== undefined && attemptedText !== field.value) requestId.value = crypto.randomUUID();
    attemptedText = field.value;
    const data = new FormData(composer);
    button.disabled = field.readOnly = true;
    sendStatus.textContent = "Sending…";
    try {
      const response = await fetch(composer.action, {
        method: "POST",
        body: data,
        headers: { Accept: "application/json" },
        signal: AbortSignal.timeout(10000),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.next_request_id) {
        const notice = response.status === 403 ? "Your session expired. Copy your message before reloading."
          : typeof payload.detail === "string" ? payload.detail : "Couldn’t confirm delivery. Tap Send to retry.";
        sendStatus.textContent = notice;
        return;
      }
      field.value = "";
      attemptedText = undefined;
      requestId.value = payload.next_request_id;
      sendStatus.textContent = "Message sent.";
      resume();
    } catch {
      sendStatus.textContent = "Couldn’t confirm delivery. Your message is still here. Tap Send to retry.";
    } finally {
      button.disabled = field.readOnly = false;
    }
  });
}
schedule(interval + Math.random() * 1000);
