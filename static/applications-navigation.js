(() => {
  const main = document.querySelector("main");
  const listPath = location.pathname;
  const phone = matchMedia("(max-width: 44rem)");
  let pending;

  function isList(url) {
    return url.origin === location.origin && url.pathname === listPath && !url.hash;
  }

  async function navigate(url, { push = true, scrollToList = false } = {}) {
    pending?.abort();
    const request = new AbortController();
    pending = request;
    main.setAttribute("aria-busy", "true");

    try {
      const response = await fetch(url, { signal: request.signal, cache: "no-store" });
      if (!response.ok || !isList(new URL(response.url))) throw new Error("List unavailable");

      const page = new DOMParser().parseFromString(await response.text(), "text/html");
      if (pending !== request) return;

      const card = page.querySelector("main .applications-card");
      const currentCard = main.querySelector(".applications-card");
      if (!card || !currentCard) throw new Error("List unavailable");

      const focusWasInside = currentCard.contains(document.activeElement);
      currentCard.replaceWith(card);
      document.title = page.title;
      const activePath = page.querySelector(".actions a[aria-current=page]")?.getAttribute("href");
      const active = activePath ? new URL(activePath, response.url).href : null;
      for (const link of document.querySelectorAll(".actions a")) {
        if (link.href === active) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      }

      // Keep the chart in place unless another device changed the underlying records.
      const chart = document.querySelector("aside figure");
      const updatedChart = page.querySelector("aside figure");
      if (chart && updatedChart && chart.innerHTML !== updatedChart.innerHTML) {
        chart.replaceWith(updatedChart);
      }

      if (push && location.href !== response.url) history.pushState(null, "", response.url);
      document.dispatchEvent(new Event("applications:updated"));

      if (phone.matches && scrollToList) card.scrollIntoView({ block: "start" });
      if (focusWasInside) {
        const title = card.querySelector("h1");
        title.tabIndex = -1;
        title.focus({ preventScroll: true });
      }
    } catch {
      if (pending !== request || request.signal.aborted) return;
      if (push) location.assign(url);
      else location.reload();
    } finally {
      if (pending === request) {
        pending = undefined;
        main.removeAttribute("aria-busy");
      }
    }
  }

  document.addEventListener("click", event => {
    const link = event.target.closest("a[href]");
    if (event.defaultPrevented || !link || event.button !== 0 || event.metaKey ||
        event.ctrlKey || event.shiftKey || event.altKey || (link.target && link.target !== "_self") ||
        link.hasAttribute("download")) return;

    const url = new URL(link.href);
    if (!isList(url)) return;

    event.preventDefault();
    navigate(url, { scrollToList: Boolean(link.closest(".pagination")) });
  });

  main.addEventListener("submit", event => {
    const form = event.target;
    if (event.defaultPrevented || form.method !== "get" || form.target) return;
    const url = new URL(form.action);
    if (!isList(url)) return;

    event.preventDefault();
    url.search = new URLSearchParams(new FormData(form)).toString();
    navigate(url);
  });

  window.addEventListener("popstate", () => {
    const url = new URL(location.href);
    if (isList(url)) navigate(url, { push: false });
  });
})();
