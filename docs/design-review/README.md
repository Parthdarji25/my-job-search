# Design review

This page records how each screen was judged and what was changed. Images are in the folder of each phase, at 375, 768 and 1440 px, light and dark.

Scores go from 1 (poor) to 5 (excellent). Anything under 4 is fixed and photographed again.

| Screen | Hierarchy | Spacing | Readability | Consistency | States | Mobile | Distinct |
|---|---|---|---|---|---|---|---|
| Board | 5 | 4 | 4 | 5 | 5 | 4 | 4 |
| Add form | 5 | 4 | 5 | 5 | 5 | 5 | 4 |
| Application | 4 | 4 | 4 | 5 | 4 | 4 | 4 |
| Questions asked | 4 | 4 | 5 | 5 | 4 | 4 | 4 |
| Applied jobs, all applications | 4 | 4 | 4 | 5 | 5 | 4 | 4 |
| Home | 5 | 4 | 4 | 5 | 4 | 4 | 4 |
| Question bank, practice | 4 | 4 | 5 | 5 | 4 | 4 | 4 |
| Settings, setup, import, more | 4 | 4 | 4 | 5 | 4 | 4 | 4 |

## What the first round found in Phase 2
| Problem | Change |
|---|---|
| The progress marks on a board card only repeated the column name and wrapped | Cards show the place and days in the stage; the stage rail stays where stages mix |
| "Next: Interview" did not say when | "Interview in 3 days" |
| Two icon buttons on every card | One handle on large screens, one move button on phones |
| The Add form opened with Close focused | Job title has the focus |
| On phones the menu bar covered "Check questions" | An application has its own action bar there |
| Stage names and dates broke inside table cells; titles shrank to two letters at 768 px | Minimum widths, and the table scrolls inside its own area |
| Rejected applications said "Waiting" | Only open stages say so |
| Three rows of controls above the list on phones | Import and export moved into one menu |
| Home left a third of a wide screen empty | Two columns from 1280 px |

`node scripts/shots.mjs` takes the images. It also fails on sideways scrolling, browser errors and touch targets under 44 px.
