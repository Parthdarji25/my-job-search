// What gets in the way of people who use a keyboard, a screen reader or strong contrast, found by axe.
import axe from "axe-core";

/** @type {import("axe-core").RunOnly} */
export const ALL = { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"] };
/** @type {import("axe-core").RunOnly} */
export const CONTRAST = { type: "rule", values: ["color-contrast"] };

// region: scan
/**
 * Every problem of the page as it is now, or of one part of it: what is wrong, the name of the rule, and where.
 * @param {import("@playwright/test").Page} page
 * @param {string} [part]
 */
export async function scan(page, runOnly = ALL, part) {
  await page.evaluate(axe.source);
  const violations = await page.evaluate(
    async ([runOnly, within]) => {
      // New colors need a moment to reach every part of the page.
      for (let frame = 0; frame < 3; frame++) await new Promise(requestAnimationFrame);
      return (await globalThis.axe.run(within ?? document, { runOnly, resultTypes: ["violations"] })).violations;
    },
    [runOnly, part],
  );
  return violations.flatMap(({ id, help, nodes }) => nodes.map((node) => ({ id, help, where: node.target.join(" ") })));
}
// endregion: scan
