const thread = document.querySelector("[data-updates]");
const status = document.querySelector("[data-chat-status]");
const interval = 5000;
let cursor = thread.dataset.cursor;
let timer;
let polling = false;
let stopped = false;
let failures = 0;

function schedule(delay) {
  clearTimeout(timer);
  if (!document.hidden && !stopped) timer = setTimeout(poll, delay);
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
  if (document.hidden || polling || stopped) return;
  polling = true;
  let delay = interval + Math.random() * 1000;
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
    if (!response.ok) throw new Error();
    const updates = await response.json();
    appendMessages(updates.messages);
    failures = 0;
    status.hidden = true;
    if (updates.more) delay = 0;
  } catch {
    failures += 1;
    delay = Math.min(60000, interval * 2 ** failures) + Math.random() * 1000;
    status.textContent = "Reconnecting to this conversation…";
    status.hidden = false;
  } finally {
    polling = false;
    schedule(delay);
  }
}

document.addEventListener("visibilitychange", () => schedule(0));
window.addEventListener("online", () => schedule(0));
schedule(interval + Math.random() * 1000);
