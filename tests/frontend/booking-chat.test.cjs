const assert = require("node:assert/strict");
const fs = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync("app/web/static/booking-chat.js", "utf8");

test("quiet chat backs off, pauses and resumes when focused", async () => {
  let elapsed = 0;
  let timeout;
  let requests = 0;
  let responseStatus = 200;
  const handlers = {};
  const status = { hidden: true };
  const network = { onLine: true };
  const doc = {
    hidden: false,
    querySelector(selector) {
      return ({
        "[data-updates]": { dataset: { cursor: "0", updates: "/messages" } },
        "[data-chat-status]": status,
        ".message-composer": { addEventListener: (name, fn) => handlers[name] = fn },
      })[selector];
    },
    addEventListener: (name, fn) => handlers[name] = fn,
  };
  vm.runInNewContext(script, {
    document: doc,
    window: { addEventListener: (name, fn) => handlers[name] = fn },
    navigator: network,
    Date: { now: () => elapsed },
    Math: { ...Math, max: Math.max, min: Math.min, random: () => 0 },
    AbortSignal,
    setTimeout: (fn, delay) => { timeout = { fn, delay }; },
    clearTimeout: () => { timeout = undefined; },
    fetch: async () => {
      requests += 1;
      return {
        status: responseStatus,
        ok: responseStatus === 200,
        headers: new Headers({ "Retry-After": "22" }),
        json: async () => ({ messages: [], more: false }),
      };
    },
  });
  async function tick(delay) {
    assert.equal(timeout.delay, delay);
    const next = timeout.fn;
    timeout = undefined;
    elapsed += delay;
    await next();
  }
  for (const delay of [5000, 10000, 20000, 30000, 30000, 25000]) await tick(delay);
  assert.equal(requests, 5);
  assert.equal(timeout, undefined);
  assert.match(status.textContent, /paused/);

  handlers.focusin();
  responseStatus = 503;
  await tick(0);
  assert.equal(requests, 6);
  assert.equal(timeout.delay, 22000);
  doc.hidden = true;
  handlers.visibilitychange();
  assert.equal(timeout, undefined);

  doc.hidden = false;
  network.onLine = false;
  handlers.visibilitychange();
  assert.equal(timeout, undefined);
  network.onLine = true;
  handlers.online();
  responseStatus = 200;
  await tick(0);
  assert.equal(requests, 7);
  assert.equal(status.hidden, true);
});
