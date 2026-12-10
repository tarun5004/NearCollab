const preview = document.querySelector(".portfolio-dialog");
const image = preview.querySelector("img");
const title = preview.querySelector("h2");

document.addEventListener("click", (event) => {
  const link = event.target.closest("[data-portfolio-image]");
  if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || !preview.showModal) {
    return;
  }

  event.preventDefault();
  image.src = link.href;
  title.textContent = link.querySelector("img").alt;
  preview.showModal();
});
