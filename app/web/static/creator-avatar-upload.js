import { prepareMedia, publish, reserve, transfer } from "./media-upload.js";

const action = document.querySelector("[data-avatar-upload]");
const picker = document.querySelector("#avatar-file");
const status = document.querySelector("#avatar-status");
const avatar = document.querySelector("#avatar-photo");
const csrf = { "X-CSRF-Token": action.dataset.avatarUpload };

action.hidden = false;
action.addEventListener("click", () => picker.click());
picker.addEventListener("change", async () => {
  const file = picker.files[0];
  if (!file) return;
  picker.value = "";
  action.disabled = true;
  status.textContent = "Optimizing your photo…";
  try {
    const selection = await prepareMedia(file, { avatar: true });
    const upload = await reserve(selection, "", csrf, "avatar");
    await transfer(upload, selection, csrf);
    await publish(upload, csrf);
    avatar.src = `/creator/avatar/${upload.id}`;
    avatar.hidden = false;
    status.textContent = "Profile photo saved.";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    action.disabled = false;
  }
});
