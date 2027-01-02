"use strict";

// Copy buttons, dialogs, locked buttons while something is sent, ticking off, search while typing, and lists that refresh while a video is being read.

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

// Quick answers need no hint, slower ones get one well before half a second.
const HINT_AFTER = 150;
const GIVE_UP_AFTER = 15000;

function setBusyLabel(button, isBusy) {
  if (!button.dataset.busyLabel) return;
  button.dataset.label ??= button.textContent;
  button.textContent = isBusy ? button.dataset.busyLabel : button.dataset.label;
}

// Nothing may be sent twice, and a second choice must not overtake the first one.
function setLocked(form, isLocked) {
  for (const button of form.querySelectorAll("button:not([type=button])")) button.disabled = isLocked;
}

document.addEventListener("submit", (event) => {
  const form = event.target;
  if (form.method !== "post" || "inPlace" in form.dataset) return;
  const { submitter } = event;
  // Only after the browser has collected the values: a disabled button would not be sent.
  setTimeout(() => {
    setLocked(form, true);
    if (submitter) setBusyLabel(submitter, true);
  });
});

// The back button shows the page as it was left, with the button still locked.
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});

const selected = document.querySelector(".entry[aria-current]");
if (selected && matchMedia("(min-width: 900px)").matches) {
  selected.scrollIntoView({ block: "nearest" });
}

// Fetches list and video from an address of the archive. The search field stays as it is.
async function load(address) {
  const response = await fetch(address, { signal: AbortSignal.timeout(GIVE_UP_AFTER) });
  if (!response.ok || response.redirected) return null;
  const page = new DOMParser().parseFromString(await response.text(), "text/html");
  return () => {
    const main = document.querySelector("main");
    const next = page.querySelector("main");
    // A failed save stays announced while the page refreshes itself.
    for (const message of document.querySelectorAll("[id^=not-saved]:not([hidden])")) {
      page.getElementById(message.id)?.removeAttribute("hidden");
    }
    for (const id of ["list", "detail"]) {
      const [old, fresh] = [document.getElementById(id), page.getElementById(id)];
      if (old.innerHTML !== fresh.innerHTML) old.innerHTML = fresh.innerHTML;
    }
    main.className = next.className;
    main.toggleAttribute("data-busy", next.hasAttribute("data-busy"));
  };
}

// Ticking a video off must not jump back to the top of list and page.
document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!("inPlace" in form.dataset)) return;
  event.preventDefault();
  const { submitter } = event;
  const address = location.href;
  const message = form.dataset.inPlace;
  document.getElementById(message).hidden = true;
  const body = new URLSearchParams(new FormData(form, submitter));
  setLocked(form, true);
  const hint = setTimeout(() => setBusyLabel(submitter, true), HINT_AFTER);
  try {
    const signal = AbortSignal.timeout(GIVE_UP_AFTER);
    const response = await fetch(form.action, { method: "POST", body, signal });
    if (!response.ok) throw new Error("not saved");
  } catch {
    clearTimeout(hint);
    setLocked(form, false);
    setBusyLabel(submitter, false);
    document.getElementById(submitter.id)?.focus({ preventScroll: true });
    // Looked up again: the page may have refreshed itself in the meantime.
    document.getElementById(message)?.removeAttribute("hidden");
    return;
  }
  try {
    const show = await load(address);
    if (!show) throw new Error("not loaded");
    if (address !== location.href) return;
    show();
    document.getElementById(submitter.id)?.focus({ preventScroll: true });
  } catch {
    // It is saved, only the new state could not be fetched.
    location.reload();
  }
});

const search = document.getElementById("search");
let searches = 0;

function showSearching(isSearching) {
  clearTimeout(search.hint);
  document.getElementById("list").toggleAttribute("data-searching", isSearching);
  setBusyLabel(search.querySelector("button"), isSearching);
}

async function searchNow() {
  const number = ++searches;
  const values = [...new FormData(search)].filter(([, value]) => value.trim());
  const address = values.length ? `/status?${new URLSearchParams(values)}` : "/status";
  const failed = document.getElementById("search-failed");
  clearTimeout(search.hint);
  search.hint = setTimeout(() => showSearching(true), HINT_AFTER);
  let show = null;
  try {
    show = await load(address);
  } catch {
    // Offline or too slow: the message below the field says so.
  }
  // An older answer must not replace a newer one.
  if (number !== searches) return;
  showSearching(false);
  failed.hidden = show !== null;
  if (!show) return;
  show();
  history.replaceState(null, "", address);
}

// The button loads the whole page, so an answer still on its way no longer counts.
search?.addEventListener("submit", () => {
  clearTimeout(search.timer);
  searches++;
  showSearching(true);
});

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
