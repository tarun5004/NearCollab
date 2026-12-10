const form = document.querySelector(".search");
const preview = document.getElementById("locality-preview");

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const locality = form.elements.namedItem("locality").value;
  const url = new URL(window.location.href);
  url.searchParams.set("locality", locality);
  window.history.replaceState(null, "", url);
  preview.hidden = false;
  preview.textContent = `Selected locality: ${locality}. Creator search is coming soon.`;
});
