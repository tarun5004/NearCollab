import { prepareMedia, publish, reserve, transfer } from "./media-upload.js";

const action = document.querySelector("[data-avatar-upload]");
const picker = document.querySelector("#avatar-file");
const status = document.querySelector("#avatar-status");
const avatar = document.querySelector("#avatar-photo");
const initial = document.querySelector("#avatar-initial");
const preview = document.querySelector("#avatar-preview");
const dialog = document.querySelector(".avatar-review");
const result = document.querySelector("#avatar-review-status");
const save = document.querySelector("[data-avatar-save]");
const cancel = document.querySelector("[data-avatar-cancel]");
const csrf = { "X-CSRF-Token": action.dataset.avatarUpload };
let selection;
let previewUrl;
let upload;
let transferred = false;

action.hidden = false;
action.addEventListener("click", () => picker.click());
picker.addEventListener("change", async () => {
  const file = picker.files[0];
  picker.value = "";
  if (!file) return;
  action.disabled = true;
  status.textContent = "Preparing your photo…";
  try {
    selection = await prepareMedia(file, { avatar: true });
    previewUrl = URL.createObjectURL(selection.file);
    preview.src = previewUrl;
    await preview.decode();
    result.textContent = "";
    status.textContent = "";
    dialog.showModal();
  } catch (error) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = undefined;
    status.textContent = "This photo couldn’t open. If it’s HEIC, choose a JPG, PNG or WebP copy.";
  } finally {
    action.disabled = false;
  }
});

save.addEventListener("click", async () => {
  save.disabled = cancel.disabled = true;
  result.textContent = "Saving your photo…";
  try {
    upload = upload || await reserve(selection, "", csrf, "avatar");
    if (!transferred) {
      await transfer(upload, selection, csrf);
      transferred = true;
    }
    await publish(upload, csrf);
    avatar.src = `/creator/avatar/${upload.id}`;
    avatar.hidden = false;
    initial.hidden = true;
    document.querySelector('input[name="avatar_url"]').value = "";
    status.textContent = "Profile photo saved.";
    dialog.close();
  } catch (error) {
    if ([403, 404].includes(error.status)) {
      upload = undefined;
      transferred = false;
    }
    result.textContent = error.message;
  } finally {
    save.disabled = cancel.disabled = false;
  }
});

cancel.addEventListener("click", () => dialog.close());
dialog.addEventListener("cancel", (event) => { if (save.disabled) event.preventDefault(); });
dialog.addEventListener("close", () => {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = selection = upload = undefined;
  transferred = false;
  preview.removeAttribute("src");
  action.focus();
});
