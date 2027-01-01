# Design review

This page records how each screen was judged and what was changed. Images are in the folder of each phase, at 375, 768 and 1440 px, light and dark.

Scores go from 1 (poor) to 5 (excellent). Anything under 4 is fixed and photographed again.

### Phase 2, after the fixes
| Screen | Hierarchy | Spacing | Readability | Consistency | States | Mobile | Distinct |
|---|---|---|---|---|---|---|---|
| Board | 5 | 4 | 4 | 5 | 4 | 4 | 4 |
| Add form | 5 | 4 | 5 | 5 | 4 | 5 | 4 |
| Application | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| Questions asked | 4 | 4 | 5 | 4 | 4 | 4 | 4 |
| Applied jobs, all applications | 4 | 4 | 4 | 5 | 4 | 4 | 4 |
| Home | 4 | 4 | 4 | 5 | 4 | 4 | 4 |
| Question bank, practice | 4 | 4 | 5 | 4 | 4 | 4 | 4 |
| Settings, setup, import, more | 4 | 4 | 4 | 4 | 4 | 4 | 4 |

An independent reviewer gave the first version of this table several 3s where the author had given 4s and 5s. The table above is the score after those points were fixed.

### Phase 3, after the fixes
| Screen | Hierarchy | Spacing | Readability | Consistency | States | Mobile | Distinct |
|---|---|---|---|---|---|---|---|
| Start page | 4 | 4 | 5 | 4 | 4 | 4 | 4 |
| Job search without login | 4 | 4 | 4 | 5 | 5 | 4 | 4 |
| Job detail | 4 | 4 | 5 | 4 | 5 | 5 | 4 |
| Matched feed and one match | 4 | 4 | 4 | 4 | 5 | 4 | 4 |
| Nothing found | 4 | 4 | 5 | 4 | 4 | 5 | 4 |
| Filters | 4 | 4 | 4 | 4 | 4 | 5 | 4 |
| Home with the stage rail | 4 | 4 | 4 | 5 | 4 | 4 | 5 |
| Add form with a link | 4 | 4 | 4 | 4 | 4 | 5 | 4 |
| Job sources, privacy, terms | 4 | 4 | 5 | 4 | 4 | 4 | 4 |

An independent reviewer scored the first version. Eight of its screens had at least one 3, mostly for consistency and missing states. The author scored again after the changes below, so these numbers are not independent. The full independent review runs again in Phase 5.

## What the independent review found in Phase 3
| Problem | Change |
|---|---|
| "60% match" stood beside "Skills: 43%" and "Title: 100%", which looked wrong | A small table shows what is compared, how well it fits and how much it counts |
| In dark mode a light veil covered the page behind a dialog | One dark veil for both color schemes |
| The stage counts on Home were a scrolling strip, cut off on phones | The stage rail from the cards, large, with all five steps visible; closed stages are links below it |
| The detail page wrote "INR 42,00,000", the list "₹42L" | One way to write a salary |
| The salary filter did not say per year, and accepted digits only | "Yearly salary from" understands 20L, 1.2 cr and 150k, and repeats what it understood |
| "Nothing found" sat in a narrow column beside an empty page | The message uses the wide space |
| Saving said "saved to your tracker", and offered no way there | "was added to Saved", with Open |
| A link that cannot be read left people without a next step | It asks for the title and company, and offers the field for the job text |
| Loading, error, waking and offline states had no pictures | Every data screen has them at 375 px |

## What the first-time walk found in Phase 3
The task "find a job and save it", as a new person at 375 and 1440 px:

| Problem | Change |
|---|---|
| A new account saw "100% match" although its profile was empty | No score until there are skills or a target role |
| Signing in with Google or GitHub always ended on Home, so the job was lost | Sign-in returns to the job |
| The sign-in page spoke about unsaved typing | It says that you can save the job afterwards |
| The salary field ran under the currency menu on wide screens | Form fields can no longer grow past their column |
| Home told a new person that nothing needs them, and stopped there | It offers "Find jobs" |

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

## What the independent review found in Phase 2
| Problem | Change |
|---|---|
| Home opened an interview on its Overview tab | It opens the round; the application header shows the next round and the job description |
| Moving several rows had no Undo, no applied date, and no refresh when one failed | One date question, one Undo for all, and a message that says how many did not move |
| "Done" on a follow-up could not be undone | Undo puts the old date back |
| A job added from Home did not show in its counts | Home loads again after adding |
| Undo could not be reached by keyboard while a panel was open | Ctrl+Z runs the newest Undo; messages wait while you point at them |
| An empty board and table only described the Add button | They have their own "Add a job" button |
| Home lists pushed the last sections off a phone screen | Each list shows four entries, then "Show all" |
| Question bank actions sat in two places, and the page had two widths | One row of actions, one width |
| Round headings on phones did not look expandable | An arrow, and "0 questions" instead of "0" |

Taking pictures of every loading and error state then found three more:

| Problem | Change |
|---|---|
| The loading board scrolled sideways by 1,077 px on phones | The hidden "Loading" label no longer escapes its box |
| An application that failed to load had no way back on phones | Every state has the back or close button |
| Loading blocks did not look like the lists they stood for | Skeletons use heading and two-line rows |

`node scripts/shots.mjs` takes the images, with `--state=loading`, `error`, `waking` or `offline` for those states. It also fails on sideways scrolling, browser errors and touch targets under 44 px.
