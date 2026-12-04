// Material wraps wide tables at startup. Make overflow reachable by keyboard.
document$.subscribe(() => {
  const observer = new ResizeObserver((entries) => {
    for (const { target } of entries) {
      if (target.scrollWidth > target.clientWidth) {
        target.tabIndex = 0;
        target.setAttribute("role", "region");
        target.setAttribute("aria-label", "Scrollable table");
      } else {
        target.removeAttribute("tabindex");
        target.removeAttribute("role");
        target.removeAttribute("aria-label");
      }
    }
  });

  for (const wrapper of document.querySelectorAll(".md-typeset__scrollwrap")) {
    observer.observe(wrapper);
  }
});
