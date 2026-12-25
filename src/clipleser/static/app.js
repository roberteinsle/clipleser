"use strict";

// Copy buttons, dialogs, and lists that refresh while a video is being read.

async function copy(button) {
  const source = document.getElementById(button.dataset.copy);
  const label = button.dataset.label ?? (button.dataset.label = button.textContent);
  try {
    await navigator.clipboard.writeText(source.value ?? source.textContent);
    button.textContent = "Kopiert ✓";
  } catch {
    button.textContent = "Kopieren ging nicht";
  }
  clearTimeout(button.timer);
  button.timer = setTimeout(() => (button.textContent = label), 2000);
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.dataset.copy) copy(button);
  if (button.dataset.open) document.getElementById(button.dataset.open).showModal();
  if ("close" in button.dataset) button.closest("dialog").close();
});

document.addEventListener("submit", (event) => {
  const label = event.target.dataset.busyLabel;
  if (!label) return;
  const button = event.target.querySelector("button");
  button.disabled = true;
  button.textContent = label;
});

// The back button shows the page as it was left, with the button still locked.
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});

const selected = document.querySelector(".entry[aria-current]");
if (selected && matchMedia("(min-width: 900px)").matches) {
  selected.scrollIntoView({ block: "nearest" });
}

async function refresh() {
  const main = document.querySelector("main[data-busy]");
  if (!main) return;
  const isEditing = document.querySelector("dialog[open]") || document.getElementById("new-tag")?.value;
  if (!document.hidden && !isEditing) {
    try {
      const response = await fetch(location.href);
      if (response.ok && !response.redirected) {
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const next = page.querySelector("main");
        for (const id of ["list", "detail"]) {
          const [old, fresh] = [document.getElementById(id), page.getElementById(id)];
          if (old.innerHTML !== fresh.innerHTML) old.innerHTML = fresh.innerHTML;
        }
        main.toggleAttribute("data-busy", next.hasAttribute("data-busy"));
      }
    } catch {
      // Offline or the server restarts: simply try again.
    }
  }
  setTimeout(refresh, 3000);
}

setTimeout(refresh, 3000);
