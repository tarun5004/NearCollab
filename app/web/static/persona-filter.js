const search = document.querySelector(".persona-search");
const input = document.querySelector("#persona-filter");
const result = document.querySelector(".persona-result");
const personas = [...document.querySelectorAll(".persona-card")].map((element) => ({
  element,
  description: element.querySelector(".persona-identity").textContent.toLowerCase(),
}));

search.hidden = false;
input.addEventListener("input", () => {
  const words = input.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
  let visible = 0;
  for (const { element, description } of personas) {
    const matches = words.every((word) => description.includes(word));
    element.hidden = !matches;
    if (matches) visible += 1;
  }

  result.textContent = words.length ? `${visible} matching ${visible === 1 ? "persona" : "personas"}` : "";
});
