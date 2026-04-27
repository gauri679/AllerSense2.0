const form = document.getElementById("loginForm");
const statusMessage = document.getElementById("statusMessage");
const submitButton = form.querySelector("button");

form.addEventListener("submit", (event) => {
  event.preventDefault();

  const formData = new FormData(form);
  const email = formData.get("email");

  submitButton.classList.add("is-loading");
  submitButton.textContent = "Signing In...";
  statusMessage.textContent = "";

  window.setTimeout(() => {
    submitButton.classList.remove("is-loading");
    submitButton.textContent = "Log In";
    statusMessage.textContent = `Welcome back, ${email}. Login flow ready for backend integration.`;
  }, 900);
});
