const thread = document.querySelector("[data-updates]");
const status = document.querySelector("[data-chat-status]");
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

function schedule(delay) {
  clearTimeout(timer);
  if (document.hidden || stopped || !navigator.onLine) return;
  const remaining = idleLimit - (Date.now() - lastActivity);
  timer = setTimeout(poll, Math.max(0, Math.min(delay, remaining)));
}

function appendMessages(messages) {
  if (!messages.length) return;
  const nearBottom = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 55;
  thread.querySelector("[data-empty-thread]")?.remove();
  for (const message of messages) {
    const article = document.createElement("article");
    article.className = message.own ? "chat-message own" : "chat-message";
    const name = document.createElement("strong");
    name.textContent = message.author;
    const body = document.createElement("p");
    body.textContent = message.body;
    article.append(name, body);
    thread.append(article);
    cursor = message.id;
  }
  if (nearBottom) thread.scrollTop = thread.scrollHeight;
}

async function poll() {
  if (document.hidden || polling || stopped || !navigator.onLine) return;
  if (Date.now() - lastActivity >= idleLimit) {
    status.textContent = "Updates paused. Refresh conversation to check for new messages.";
    status.hidden = false;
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
      status.textContent = response.status === 401
        ? "Sign in again to receive new messages."
        : "This conversation is unavailable. Refresh to check the booking.";
      status.hidden = false;
      return;
    }
    if (!response.ok) {
      retryAfter = Number(response.headers.get("Retry-After")) * 1000 || 0;
      throw new Error();
    }
    const updates = await response.json();
    appendMessages(updates.messages);
    failures = 0;
    status.hidden = true;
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
    status.textContent = "Reconnecting to this conversation…";
    status.hidden = false;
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
