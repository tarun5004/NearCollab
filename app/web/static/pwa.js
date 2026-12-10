const install = document.querySelector("[data-install]");
const status = document.querySelector("[data-install-status]");
let promptEvent;

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/service-worker.js").catch(() => {});
}

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  promptEvent = event;
});

if (install) {
  install.addEventListener("click", async () => {
    if (promptEvent) {
      await promptEvent.prompt();
      promptEvent = null;
    } else {
      status.textContent = "Use your browser’s Install or Add to Home Screen option when available.";
    }
  });
}
