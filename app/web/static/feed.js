import { prepareMedia, reserve, transfer, publish } from "./media-upload.js";

const composer = document.querySelector("#feed-composer");
const picker = document.querySelector("#feed-picker");
const pickerLabel = document.querySelector("#feed-picker-label");
const input = document.querySelector("#feed-file");
const preview = document.querySelector("#feed-preview");
const caption = document.querySelector("#feed-caption");
const status = document.querySelector("#feed-status");
const submit = composer.querySelector('button[type="submit"]');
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

composer.hidden = false;
picker.addEventListener("click", () => input.click());
input.addEventListener("change", async () => {
  const file = input.files[0];
  if (!file) return;
  picker.disabled = submit.disabled = true;
  status.textContent = "Preparing media…";
  upload = null;
  input.value = "";
  try {
    selection = await prepareMedia(file);
    status.textContent = selection.file.size < file.size
      ? `Photo optimized · ${Math.ceil(selection.file.size / 1024)} KiB`
      : file.name;
  } catch (error) {
    selection = null;
    status.textContent = error.message;
  } finally {
    picker.disabled = false;
    renderSelection();
  }
});

composer.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!selection || submit.disabled) return;
  submit.disabled = picker.disabled = caption.disabled = true;
  status.textContent = "Preparing your post…";
  try {
    const text = caption.value.trim();
    if (!upload || upload.caption !== text) {
      upload = { ...await reserve(selection, text, csrf), caption: text };
    }
    if (!upload.transferred) {
      status.textContent = "Sending your media…";
      await transfer(upload, selection, csrf);
      upload.transferred = true;
    }
    status.textContent = "Checking your media…";
    await publish(upload, csrf, () => {
      status.textContent = "Compressing your video. It will appear in the feed when it’s ready.";
    });
    window.location.assign("/feed?posted=1");
  } catch (error) {
    if (error.status === 403 || error.status === 404) upload = null;
    status.textContent = error.message;
    submit.disabled = picker.disabled = caption.disabled = false;
  }
});
