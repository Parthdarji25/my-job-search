// Two things that the theme leaves out for people without a mouse.

/** A table that is wider than the page gets the focus, so the arrow keys move it. Others are no extra stop. */
const width = new ResizeObserver((changes) => {
  for (const { target } of changes) {
    if (target.scrollWidth > target.clientWidth) target.setAttribute("tabindex", "0");
    else target.removeAttribute("tabindex");
  }
});
for (const table of document.querySelectorAll("main table")) width.observe(table);

/** The search button is called what it shows, so people who speak to their computer can press it. */
const search = document.querySelector("button[data-open-modal]");
if (search) {
  for (const key of search.querySelectorAll("kbd")) key.before(" ");
  search.ariaLabel = search.textContent.replace(/\s+/g, " ").trim();
}
