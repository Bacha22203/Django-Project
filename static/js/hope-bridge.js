/**
 * Hope Bridge — navbar dropdown fallback, table row animation, session safety.
 */

/* Reload if the browser restores a cached page from history (prevents post-logout back button). */
window.addEventListener("pageshow", (event) => {
  if (event.persisted && document.body.dataset.hbAuth === "1") {
    window.location.reload();
  }
});

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".hb-table tbody tr").forEach((row, i) => {
    row.style.animationDelay = `${Math.min(i * 0.03, 0.4)}s`;
    row.classList.add("hb-row-animate");
  });

  const nav = document.querySelector(".hb-navbar");
  if (!nav) return;

  nav.querySelectorAll(".dropdown-toggle").forEach((toggle) => {
    toggle.addEventListener("click", (e) => {
      const parent = toggle.closest(".dropdown");
      const menu = parent?.querySelector(".dropdown-menu");
      if (!menu) return;

      const bs = typeof bootstrap !== "undefined" && bootstrap.Dropdown;
      if (bs) return;

      e.preventDefault();
      const open = menu.classList.contains("show");
      nav.querySelectorAll(".dropdown-menu.show").forEach((m) => m.classList.remove("show"));
      if (!open) menu.classList.add("show");
    });
  });

  document.addEventListener("click", (e) => {
    if (!nav.contains(e.target)) {
      nav.querySelectorAll(".dropdown-menu.show").forEach((m) => m.classList.remove("show"));
    }
  });
});
