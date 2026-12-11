const types = new Map([
  ["jpg", "image/jpeg"], ["jpeg", "image/jpeg"], ["png", "image/png"], ["webp", "image/webp"],
  ["mp4", "video/mp4"], ["mov", "video/quicktime"],
]);
const mediaTypes = new Set(types.values());
const maxBytes = 25 * 1024 * 1024;

export function mediaType(file) {
  return mediaTypes.has(file.type) ? file.type : types.get(file.name.split(".").at(-1).toLowerCase());
}

export async function prepareMedia(file, { avatar = false } = {}) {
  const type = mediaType(file);
  if (!type || !file.size || file.size > maxBytes || (avatar && !type.startsWith("image/"))) {
    throw new Error(avatar ? "Choose a JPG, PNG or WebP photo up to 25 MiB." : "Choose a JPG, PNG, WebP, MP4 or MOV file up to 25 MiB.");
  }
  if (!type.startsWith("image/") || (file.size < 180 * 1024 && !avatar)) return { file, type };
  try {
    const image = await createImageBitmap(file);
    try {
      const edge = avatar ? 640 : 1600;
      const scale = Math.min(1, edge / Math.max(image.width, image.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.width * scale));
      canvas.height = Math.max(1, Math.round(image.height * scale));
      canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
      const compressed = await new Promise((resolve) => canvas.toBlob(resolve, "image/webp", avatar ? .8 : .82));
      if (compressed?.type === "image/webp" && compressed.size < file.size) {
        return { file: new File([compressed], "photo.webp", { type: compressed.type }), type: compressed.type };
      }
    } finally {
      image.close();
    }
  } catch {
    // The server validates and resizes the selected original when the browser cannot encode it.
  }
  return { file, type };
}

export async function checked(response) {
  if (response.ok) return response;
  const body = await response.json().catch(() => null);
  const error = new Error(typeof body?.detail === "string" ? body.detail : "Couldn’t save your media. Try again.");
  error.status = response.status;
  throw error;
}

export async function reserve(selection, caption, csrf, purpose = "post") {
  const response = await checked(await fetch("/feed/uploads", {
    method: "POST",
    headers: { ...csrf, "Content-Type": "application/json" },
    body: JSON.stringify({ caption, media_type: selection.type, size: selection.file.size, purpose }),
  }));
  return response.json();
}

export async function transfer(upload, selection, csrf) {
  if (upload.fields) {
    const fields = new FormData();
    Object.entries(upload.fields).forEach(([key, value]) => fields.append(key, value));
    fields.append("file", selection.file);
    await checked(await fetch(upload.url, { method: "POST", body: fields }));
    return;
  }
  const headers = { ...upload.headers, ...(upload.url.startsWith("/") ? csrf : {}) };
  const response = await fetch(upload.url, { method: "PUT", headers, body: selection.file });
  // A create-only Blob PUT can be replayed after a lost response.
  if (!(upload.headers && [409, 412].includes(response.status))) await checked(response);
}

export async function publish(upload, csrf, onQueued) {
  const url = `/feed/uploads/${upload.id}/publish`;
  const response = await checked(await fetch(url, { method: "POST", headers: csrf }));
  if (response.status !== 202) return;
  onQueued?.();
  for (let attempt = 0; attempt < 60; attempt += 1) {
    await new Promise((resolve) => setTimeout(resolve, 3000 + Math.random() * 500));
    const result = await checked(await fetch(`/feed/uploads/${upload.id}`));
    const state = await result.json();
    if (state.state === "published") return;
    if (state.state === "failed") throw new Error(state.detail);
  }
  throw new Error("Your video is still processing. It will appear in the feed when it’s ready.");
}
