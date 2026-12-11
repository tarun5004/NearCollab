const thread = document.querySelector("[data-updates]");
const status = document.querySelector("[data-chat-status]");
const interval = 5000;
const idleLimit = 120000;
let cursor = thread.dataset.cursor;
let timer;
let polling = false;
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
    schedule(delay);
  }
}

function resume() {
  if (document.hidden) {
    clearTimeout(timer);
    return;
  }
  lastActivity = Date.now();
  quietChecks = 0;
  schedule(0);
}

document.addEventListener("visibilitychange", resume);
window.addEventListener("online", resume);
window.addEventListener("offline", () => clearTimeout(timer));
document.querySelector(".message-composer")?.addEventListener("focusin", resume);
schedule(interval + Math.random() * 1000);
