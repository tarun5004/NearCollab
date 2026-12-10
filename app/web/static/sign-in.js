const code = document.querySelector("#code");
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

const resend = document.querySelector(".resend");
const readyAt = Date.now() + Number(resend.dataset.wait) * 1000;

function updateResend() {
  const seconds = Math.ceil((readyAt - Date.now()) / 1000);
  resend.disabled = seconds > 0;
  resend.textContent = seconds > 0 ? `Resend code in ${seconds}s` : "Resend code";
  if (seconds > 0) window.setTimeout(updateResend, 250);
}
updateResend();
