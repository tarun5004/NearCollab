const composer = document.querySelector("#feed-composer");
const picker = document.querySelector("#feed-picker");
const pickerLabel = document.querySelector("#feed-picker-label");
const input = document.querySelector("#feed-file");
const preview = document.querySelector("#feed-preview");
const caption = document.querySelector("#feed-caption");
const status = document.querySelector("#feed-status");
const submit = composer.querySelector('button[type="submit"]');
const mimeTypes = new Map([
  ["jpg", "image/jpeg"], ["jpeg", "image/jpeg"], ["png", "image/png"], ["webp", "image/webp"],
  ["mp4", "video/mp4"], ["mov", "video/quicktime"],
]);
const csrf = { "X-CSRF-Token": composer.dataset.csrf };
let objectUrl;
let selection;
let upload;

function renderSelection() {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  preview.replaceChildren();
  preview.hidden = !selection;
  submit.disabled = !selection;
  pickerLabel.textContent = selection ? "Choose a different photo or video" : "Choose photo or video";
  if (!selection) return;
  objectUrl = URL.createObjectURL(selection.file);
  const media = document.createElement(selection.type.startsWith("video/") ? "video" : "img");
  if (media instanceof HTMLVideoElement) {
    media.controls = true;
    media.playsInline = true;
    media.preload = "metadata";
  } else {
    media.alt = "Preview of selected photo";
  }
  media.src = objectUrl;
  preview.append(media);
}

async function checked(response) {
  if (response.ok) return response;
  const body = await response.json().catch(() => null);
  const error = new Error(typeof body?.detail === "string" ? body.detail : "Couldn’t post your media. Try again.");
  error.status = response.status;
  throw error;
}

composer.hidden = false;
picker.addEventListener("click", () => input.click());
input.addEventListener("change", () => {
  const file = input.files[0];
  if (!file) return;
  const types = new Set(mimeTypes.values());
  const type = types.has(file.type) ? file.type : mimeTypes.get(file.name.split(".").at(-1).toLowerCase());
  upload = null;
  selection = type && file.size > 0 && file.size <= 25 * 1024 * 1024 ? { file, type } : null;
  status.textContent = selection ? file.name : "Choose a JPG, PNG, WebP, MP4 or MOV file up to 25 MiB.";
  input.value = "";
  renderSelection();
});

composer.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!selection || submit.disabled) return;
  submit.disabled = picker.disabled = caption.disabled = true;
  status.textContent = "Preparing your post…";
  try {
    const text = caption.value.trim();
    if (!upload || upload.caption !== text) {
      const response = await checked(await fetch("/feed/uploads", {
        method: "POST",
        headers: { ...csrf, "Content-Type": "application/json" },
        body: JSON.stringify({ caption: text, media_type: selection.type, size: selection.file.size }),
      }));
      upload = { ...await response.json(), caption: text };
    }
    if (!upload.transferred) {
      status.textContent = "Sending your media…";
      if (upload.fields) {
        const fields = new FormData();
        Object.entries(upload.fields).forEach(([key, value]) => fields.append(key, value));
        fields.append("file", selection.file);
        await checked(await fetch(upload.url, { method: "POST", body: fields }));
      } else {
        await checked(await fetch(upload.url, { method: "PUT", headers: csrf, body: selection.file }));
      }
      upload.transferred = true;
    }
    status.textContent = "Checking your media…";
    await checked(await fetch(`/feed/uploads/${upload.id}/publish`, { method: "POST", headers: csrf }));
    window.location.assign("/feed?posted=1");
  } catch (error) {
    if (error.status === 403 || error.status === 404) upload = null;
    status.textContent = error.message;
    submit.disabled = picker.disabled = caption.disabled = false;
  }
});
