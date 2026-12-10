const form = document.querySelector("[data-creator-setup]");
const sections = [...form.querySelectorAll(".setup-section")];
const links = [...form.querySelectorAll(".setup-index a")];
const progress = form.querySelector(".setup-progress");
const navigation = form.querySelector(".setup-navigation");
const actions = form.querySelector(".setup-actions");
const back = navigation.querySelector("[data-setup-back]");
const next = navigation.querySelector("[data-setup-next]");
let step = 0;

function show(index, focus = true) {
  step = index;
  form.dataset.setupStep = String(step + 1);
  sections.forEach((section, position) => {
    section.hidden = position !== step;
    if (position === step) {
      links[position].setAttribute("aria-current", "step");
    } else {
      links[position].removeAttribute("aria-current");
    }
  });
  progress.textContent = `Step ${step + 1} of ${sections.length}`;
  actions.hidden = step < sections.length - 1;
  next.hidden = step === sections.length - 1;
  back.hidden = step === 0;
  if (focus) {
    const legend = sections[step].querySelector("legend");
    legend.tabIndex = -1;
    legend.focus();
  }
}

function goTo(destination) {
  for (let index = step; index < destination; index += 1) {
    const field = [...sections[index].elements].find(element => element.willValidate && !element.validity.valid);
    if (field) {
      show(index, false);
      field.reportValidity();
      return;
    }
  }
  show(destination);
}

links.forEach((link, position) => {
  link.addEventListener("click", (event) => {
    event.preventDefault();
    goTo(position);
  });
});
next.addEventListener("click", () => goTo(step + 1));
back.addEventListener("click", () => goTo(step - 1));
form.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.isComposing && step < sections.length - 1
      && event.target.matches("input:not([type=date])")) {
    event.preventDefault();
    goTo(step + 1);
  }
});
form.addEventListener("submit", (event) => {
  if (step < sections.length - 1) {
    event.preventDefault();
    goTo(step + 1);
  }
});
form.addEventListener("invalid", (event) => {
  const index = sections.indexOf(event.target.closest(".setup-section"));
  if (index >= 0 && index !== step) {
    show(index, false);
  }
  const collapsed = event.target.closest("details");
  if (collapsed) collapsed.open = true;
}, true);

progress.hidden = false;
navigation.hidden = false;
show(0, false);
