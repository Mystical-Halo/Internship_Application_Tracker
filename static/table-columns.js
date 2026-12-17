(() => {
  const desktop = matchMedia("(min-width: 44.01rem)");

  function fitColumns() {
    const table = document.querySelector("[data-adaptive-columns]");
    if (!table) return;

    const headings = Array.from(table.tHead.rows[0].cells);
    for (const heading of headings) heading.style.removeProperty("width");
    if (!desktop.matches) return;

    const rows = Array.from(table.tBodies[0].rows);
    const expanded = headings.filter(heading => heading.hasAttribute("data-expand"));
    const compactable = headings.filter(heading => heading.matches("[data-column]:not([data-expand], [data-fixed-width])"));

    // Measure the original layout with wrapping disabled. Only borrow space for clipped text.
    table.classList.add("measuring-columns");
    const widths = headings.map(heading => heading.getBoundingClientRect().width);
    const totalWidth = widths.reduce((sum, width) => sum + width, 0);
    const requests = expanded.map(({ cellIndex: index }) => {
      let extra = 0;
      for (const row of rows) {
        const text = row.cells[index].lastElementChild;
        extra = Math.max(extra, text.scrollWidth - text.clientWidth);
      }
      return { index, extra: extra > 0 ? extra + 1 : 0 };
    });
    table.classList.remove("measuring-columns");
    const needed = requests.reduce((sum, { extra }) => sum + extra, 0);
    if (!needed) return;

    // Protect narrow columns and row controls. Very long selected values can still wrap.
    const donors = compactable.map(({ cellIndex: index }) => ({
      index,
      capacity: Math.max(0, widths[index] - Math.max(44, widths[index] * .72)),
    })).sort((a, b) => a.capacity - b.capacity);
    const available = donors.reduce((sum, { capacity }) => sum + capacity, 0);
    const budget = Math.min(needed, available);
    if (!budget) return;

    let remaining = budget;
    donors.forEach(({ index, capacity }, position) => {
      const reduction = Math.min(capacity, remaining / (donors.length - position));
      widths[index] -= reduction;
      remaining -= reduction;
    });
    for (const { index, extra } of requests) widths[index] += extra * budget / needed;
    headings.forEach((heading, index) => {
      heading.style.width = (100 * widths[index] / totalWidth) + "%";
    });
  }

  fitColumns();
  document.fonts.ready.then(fitColumns);
  window.addEventListener("resize", fitColumns);
  document.addEventListener("applications:updated", fitColumns);
})();
