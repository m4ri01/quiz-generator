const passwordToggle = document.querySelector("[data-password-toggle]");

if (passwordToggle) {
    const passwordInput = document.getElementById(passwordToggle.getAttribute("aria-controls"));

    if (passwordInput) {
        passwordToggle.hidden = false;
        passwordToggle.addEventListener("click", () => {
            const showPassword = passwordInput.type === "password";
            passwordInput.type = showPassword ? "text" : "password";
            passwordToggle.textContent = showPassword ? "Sembunyikan" : "Tampilkan";
        });
    }
}
