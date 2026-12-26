"use strict";

// Copy buttons, dialogs, project marks, search while typing, and lists that refresh while a video is being read.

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

// The projects stay folded or unfolded from one video to the next.
const UNFOLDED = "projects-unfolded";

function foldProjects(page) {
  const list = page.getElementById("project-list");
  if (list) list.open = localStorage.getItem(UNFOLDED) === "1";
}

foldProjects(document);

// This event does not bubble.
document.addEventListener(
  "toggle",
  ({ target }) => {
    if (target.id === "project-list") localStorage.setItem(UNFOLDED, target.open ? "1" : "0");
  },
  true,
);

// Fetches list and video from an address of the archive. The search field stays as it is.
async function load(address) {
  const response = await fetch(address);
  if (!response.ok || response.redirected) return null;
  const page = new DOMParser().parseFromString(await response.text(), "text/html");
  foldProjects(page);
  return () => {
    const main = document.querySelector("main");
    const next = page.querySelector("main");
    for (const id of ["list", "detail"]) {
      const [old, fresh] = [document.getElementById(id), page.getElementById(id)];
      if (old.innerHTML !== fresh.innerHTML) old.innerHTML = fresh.innerHTML;
    }
    main.className = next.className;
    main.toggleAttribute("data-busy", next.hasAttribute("data-busy"));
  };
}

// Marking several projects in a row must not jump back to the top of the page each time.
document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!("inPlace" in form.dataset)) return;
  event.preventDefault();
  const { submitter } = event;
  const address = location.href;
  try {
    const body = new URLSearchParams(new FormData(form, submitter));
    const response = await fetch(form.action, { method: "POST", body });
    const show = response.ok && (await load(address));
    if (!show) throw new Error("not saved");
    if (address !== location.href) return;
    show();
    document.getElementById(submitter.id)?.focus({ preventScroll: true });
  } catch {
    // The page then shows what is really stored, or that the server cannot be reached.
    location.reload();
  }
});

const search = document.getElementById("search");
let searches = 0;

async function searchNow() {
  const number = ++searches;
  const values = [...new FormData(search)].filter(([, value]) => value.trim());
  const address = values.length ? `/status?${new URLSearchParams(values)}` : "/status";
  try {
    const show = await load(address);
    // An older answer must not replace a newer one.
    if (!show || number !== searches) return;
    show();
    history.replaceState(null, "", address);
  } catch {
    // Offline: the button still works once the server is back.
  }
}

search?.addEventListener("input", () => {
  clearTimeout(search.timer);
  search.timer = setTimeout(searchNow, 250);
});

async function refresh() {
  const main = document.querySelector("main[data-busy]");
  if (!main) return;
  const isEditing = document.querySelector("dialog[open]") || document.getElementById("new-tag")?.value;
  if (!document.hidden && !isEditing) {
    try {
      const address = location.href;
      const show = await load(address);
      if (show && address === location.href) show();
    } catch {
      // Offline or the server restarts: simply try again.
    }
  }
  setTimeout(refresh, 3000);
}

setTimeout(refresh, 3000);
