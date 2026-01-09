document.addEventListener("DOMContentLoaded", () => {
  const loginForm = document.getElementById("loginForm");
  const usernameInput = document.getElementById("username");
  const passwordInput = document.getElementById("password");
  const togglePassword = document.getElementById("togglePassword");

  if (togglePassword) {
    togglePassword.addEventListener("click", () => {
      const isPassword = passwordInput.type === "password";
      passwordInput.type = isPassword ? "text" : "password";
      const icon = togglePassword.querySelector("i");
      icon.className = isPassword ? "fa-regular fa-eye" : "fa-regular fa-eye-slash";
    });
  }

  if (loginForm) {
    loginForm.addEventListener("submit", (event) => {
      if (!usernameInput.value.trim() || !passwordInput.value.trim()) {
        event.preventDefault();
      }
    });
  }
});
