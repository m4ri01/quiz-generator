const dropZone = document.querySelector("[data-upload-drop]");

if (dropZone) {
    const input = dropZone.querySelector('input[type="file"]');
    const hint = dropZone.querySelector("[data-upload-hint]");
    const feedback = dropZone.querySelector("[data-upload-feedback]");
    const selectedFiles = dropZone.querySelector("[data-upload-selection]");

    function showFeedback(message, isError = false) {
        feedback.textContent = message;
        feedback.toggleAttribute("data-error", isError);
    }

    function updateSelection() {
        const names = Array.from(input.files, (file) => {
            const item = document.createElement("li");
            item.textContent = file.name;
            return item;
        });
        selectedFiles.replaceChildren(...names);
        selectedFiles.hidden = names.length === 0;
        showFeedback(names.length ? `${names.length} file dipilih.` : "");
    }

    hint.hidden = false;
    dropZone.classList.add("upload-drop--enabled");

    input.addEventListener("change", updateSelection);

    dropZone.addEventListener("dragover", (event) => {
        if (!event.dataTransfer?.types.includes("Files")) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = "copy";
        dropZone.classList.add("upload-drop--active");
    });

    dropZone.addEventListener("dragleave", (event) => {
        if (!dropZone.contains(event.relatedTarget)) {
            dropZone.classList.remove("upload-drop--active");
        }
    });

    dropZone.addEventListener("drop", (event) => {
        const files = event.dataTransfer?.files;
        dropZone.classList.remove("upload-drop--active");
        if (!files?.length) return;
        event.preventDefault();

        try {
            const selection = new DataTransfer();
            const uniqueFiles = new Map();
            for (const file of [...input.files, ...files]) {
                uniqueFiles.set(JSON.stringify([file.name, file.size, file.lastModified]), file);
            }
            for (const file of uniqueFiles.values()) {
                selection.items.add(file);
            }
            input.files = selection.files;
        } catch {
            showFeedback("Browser ini tidak bisa menerima file yang diseret. Gunakan tombol pilih file.", true);
            return;
        }

        updateSelection();
    });
}
