const quizForm = document.querySelector("[data-quiz-generator]");

if (quizForm) {
    const button = quizForm.querySelector('button[type="submit"]');
    const status = quizForm.querySelector("[data-quiz-status]");
    const dialog = document.querySelector("[data-quiz-loading]");

    quizForm.addEventListener("submit", () => {
        button.disabled = true;
        if (typeof dialog?.showModal === "function") {
            dialog.showModal();
        } else {
            status.textContent = "Sedang membaca materi dan membuat soal. Tunggu sebentar.";
        }
    });

    dialog?.addEventListener("cancel", (event) => event.preventDefault());

    window.addEventListener("pageshow", () => {
        button.disabled = false;
        status.textContent = "";
        if (dialog?.open) dialog.close();
    });
}
