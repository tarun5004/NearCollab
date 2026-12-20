const code = document.querySelector("#code");
const resend = document.querySelector(".resend");
let updateResend;

if (code) {
  const cells = document.querySelectorAll(".otp-cells span");
  code.parentElement.classList.add("enhanced");

  function showDigits() {
    code.value = code.value.replace(/[^0-9]/g, "");
    cells.forEach((cell, index) => {
      cell.textContent = code.value[index] ?? "";
    });
  }

  code.addEventListener("input", showDigits);
  showDigits();

  const readyAt = Date.now() + Number(resend.dataset.wait) * 1000;
  updateResend = () => {
    const seconds = Math.ceil((readyAt - Date.now()) / 1000);
    resend.disabled = seconds > 0;
    resend.textContent = seconds > 0 ? `Resend code in ${seconds}s` : "Resend code";
    if (seconds > 0) window.setTimeout(updateResend, 1000);
  };
  updateResend();
}

const emailForms = document.querySelectorAll("[data-email-send]");
for (const form of emailForms) {
  form.addEventListener("submit", (event) => {
    if (form.dataset.sending) {
      event.preventDefault();
      return;
    }
    const button = form.querySelector("button");
    const status = form.querySelector("[role=status]");
    form.dataset.sending = "true";
    button.disabled = true;
    status.textContent = "Sending the code…";
    status.hidden = false;
  });
}

window.addEventListener("pageshow", (event) => {
  if (!event.persisted) return;
  for (const form of emailForms) {
    delete form.dataset.sending;
    form.querySelector("button").disabled = false;
    form.querySelector("[role=status]").hidden = true;
  }
  updateResend?.();
});
