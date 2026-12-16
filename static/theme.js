(() => {
  const key = "internship-tracker-theme";
  const root = document.documentElement;

  function apply(theme) {
    root.dataset.theme = theme === "dark" ? "dark" : "light";
  }

  // Apply a saved choice before the page renders.
  try {
    apply(localStorage.getItem(key));
  } catch {
    apply("light");
  }

  document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.querySelector(".theme-toggle");
    toggle.hidden = false;
    toggle.addEventListener("click", () => {
      const theme = root.dataset.theme === "light" ? "dark" : "light";
      apply(theme);
      try {
        localStorage.setItem(key, theme);
      } catch {
        // The current page can still switch themes if storage is unavailable.
      }
    });
  });

  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) apply(event.newValue);
  });
})();
