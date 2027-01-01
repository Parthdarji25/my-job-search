---
name: build-screen
description: Build or change any screen or shared component in apps/web. Use for all user interface work, including states, mobile layout and screenshots.
---

# Build a screen
Finish and test its API first.

1. Read `docs/design.md`. Use its tokens and existing components. Add a component only when none fits.
2. Write down the screen's one main job. It gets the most visual weight and the only accent-colored button.
3. Design desktop and mobile as separate layouts, following the layout table in the main prompt.
4. Build every state: loading, empty, error, offline, server waking, and very long or missing content.
5. Everything works by keyboard. Every field has a label, and errors say how to fix the problem.
6. Every link and button does something real. No placeholder text.

## Check
1. Screenshot at 375, 768 and 1440px, light and dark, with realistic seed data. Look at every image.
2. Look for cut-off text, uneven spacing, weak contrast, sideways scrolling, and controls hidden by the keyboard or bottom bar.
3. Score 1 to 5 for hierarchy, spacing, readability, consistency, states, mobile comfort and distinctiveness. Fix anything under 4 and repeat.
4. Save final images and scores in `docs/design-review/`.

## Avoid
Cards inside cards, gradients, oversized headings, emoji icons, a row of identical statistic cards, centered body text, and default component styling left unchanged.
