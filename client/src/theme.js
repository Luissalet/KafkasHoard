// Dark by default; the choice is kept on this device and shared with the page through <html data-theme>.
const KEY = "hoard-theme";

export const currentTheme = () => (document.documentElement.dataset.theme === "light" ? "light" : "dark");

export function applyTheme(theme) {
  if (theme === "light") document.documentElement.dataset.theme = "light";
  else delete document.documentElement.dataset.theme;
  document.querySelector("meta[name=theme-color]")?.setAttribute("content", theme === "light" ? "#ececea" : "#212120");
}

export function saveTheme(theme) {
  applyTheme(theme);
  try { localStorage.setItem(KEY, theme); } catch { /* the choice lasts while the page is open */ }
}

export function startTheme() {
  let saved = null;
  try { saved = localStorage.getItem(KEY); } catch { /* private window */ }
  if (saved) applyTheme(saved);
  // The edge light of a button follows the pointer.
  window.addEventListener("pointermove", (event) => {
    const button = event.target.closest?.(".h-btn");
    if (button) button.style.setProperty("--x", `${event.clientX - button.getBoundingClientRect().x}px`);
  }, { passive: true });
}
