# Design

This page defines how JobPilot looks and behaves. Every screen is built from these rules.

```mermaid
flowchart LR
  T[Tokens: color, type, space] --> C[Components] --> S[Screens]
  S --> R[Screenshots and scores] -->|under 4| C
```

The diagram shows the order of work. A weak screen is fixed in the shared part first.

## Idea
A calm logbook. The list of jobs is the interface, so rows and text carry the page, not boxes. One blue marks the single main action and the current selection. Nothing else is blue.

The recurring mark is the **stage rail**: a thin line of small steps that shows how far an application has come. It appears wherever stages mix: table rows, phone lists and the application page. Board columns already name the stage, so cards there show days instead.

## Color
Components use the token names, never raw values. Text on its background meets a contrast of at least 4.5 to 1.

| Token | Light | Dark | Use |
|---|---|---|---|
| `canvas` | `#f6f6f3` | `#141513` | Page |
| `surface` | `#ffffff` | `#1c1d1b` | Lists, panels, fields |
| `raised` | `#ffffff` | `#262825` | Menus and dialogs, with the only shadow |
| `line` | `#dddcd6` | `#353733` | Borders |
| `field-line` | `#85857d` | `#7d8079` | Field borders, 3 to 1 or better |
| `ink` | `#1b1c1a` | `#ecece7` | Main text |
| `muted` | `#5d5e58` | `#a9aba3` | Secondary text |
| `accent` | `#1f4fd8` | `#8fb0ff` | Main action, current selection |
| `on-accent` | `#ffffff` | `#10204d` | Text on the accent |
| `danger` | `#a92b20` | `#ff9d92` | Errors and permanent actions |

Stages use muted colors and always show their name. Color is never the only sign.

## Type
Inter, variable, served from our own site. Numbers in tables line up (tabular figures). Five sizes:

| Name | Size / line | Use |
|---|---|---|
| `title` | 24 / 32 | Page title |
| `heading` | 18 / 26 | Section |
| `body` | 16 / 24 on phones, 15 / 22 on desktop | Text and fields |
| `small` | 14 / 20 | Secondary text, table cells |
| `tiny` | 12 / 16 | Labels on cards |

## Space, shape and motion
- Spacing steps: 4, 8, 12, 16, 24, 32, 48.
- Corners: 6 for controls, 10 for dialogs. Shadows only on things that float.
- Motion: 150 ms, only to explain a change. None when the system asks for reduced motion.
- Touch targets are at least 44 by 44 px on touch screens.

## Words
- Buttons say what happens: "Save application", not "Submit".
- Errors say what happened and what to do next.
- An empty screen offers the next step.
- A missing value reads "Not stated".

## States
Every page has loading (a skeleton with the final shape), empty, error with retry, offline, and "waking the server" for the free host's first minute.

## AI text
AI text must never look like a record. These shared parts take care of it:
- `FromAi`: a line at the left and the note "Written by AI. Check it before you use it." A backup model or simple rules change the note.
- `Wording`: the old and the new line side by side. Removed words are struck through, and new words are bold and underlined. The marks work without color.
- `LeftOut`: sentences that failed the fact check, closed at first, each with its reason.
- `AskAi`: one button that starts a run, shows its progress with Cancel, and says what to do without AI.

A change is saved only by a button that says so, such as "Save 3 changes".

## Not used
Gradients, glass effects, emoji icons, decorative pictures, cards inside cards, rows of identical number tiles.
