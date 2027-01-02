import { expect, type Page, test } from "./helpers";

/** Picks up the focused card and waits for the announcement, as someone who listens to it does. Keys count from then on. */
async function pickUp(page: Page, stage: string) {
  await page.keyboard.press("Space");
  await expect(page.getByText(`is over ${stage}.`)).toBeAttached();
}

test("sign in, add a job already applied to, move it, set a reminder", { tag: "@core" }, async ({ page, isMobile }) => {
  await page.goto("/board");
  await expect(page).toHaveURL(/sign-in\?next=%2Fboard/);
  await page.getByLabel("Email").fill(`${crypto.randomUUID()}@example.com`);
  await page.getByRole("button", { name: "Sign in for testing" }).click();
  await expect(page.getByText("Your board is empty")).toBeVisible();

  await page.getByRole("button", { name: "Add", exact: true }).click();
  const form = page.getByRole("dialog", { name: "Add a job" });
  await expect(form.getByLabel("Job title")).toBeFocused();
  await form.getByText("I already applied").click();
  await form.getByLabel("Job title").fill("Python Developer");
  await form.getByLabel("Company").fill("Acorn & Sons");
  await form.getByRole("button", { name: "Save job" }).click();
  await expect(page.getByText("was added to Applied")).toBeVisible();

  if (isMobile) {
    await page.getByRole("button", { name: "Move Python Developer" }).click();
    await page.getByRole("menuitem", { name: "Interview" }).click();
  } else {
    const handle = page.getByRole("button", { name: "Drag Python Developer" });
    await handle.focus();
    await pickUp(page, "Applied");
    await page.keyboard.press("ArrowRight");
    await expect(page.getByText("is over Screening")).toBeAttached();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByText("is over Interview")).toBeAttached();
    await page.keyboard.press("Space");
  }
  await expect(page.getByText("Python Developer moved to Interview.")).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("The move was undone.")).toBeVisible();
  if (isMobile) await page.getByRole("button", { name: /^Applied/ }).click();

  await page.getByRole("link", { name: "Python Developer" }).click();
  await expect(page).toHaveURL(/applications\//);
  await page.getByLabel("Remind me to").fill("Ask for an update");
  await page.getByLabel("When").fill("2030-01-02T10:00");
  await page.getByRole("button", { name: "Add reminder" }).click();
  await expect(page.getByRole("checkbox", { name: "Ask for an update" })).toBeVisible();
  await page.getByRole("tab", { name: "Timeline" }).click();
  await expect(page.getByText("Moved from Applied to Interview")).toBeVisible();
  await expect(page.getByText("Move undone, back to Applied")).toBeVisible();
});

test("a mouse drag moves a card", async ({ app, page, isMobile }) => {
  test.skip(isMobile, "Phones use the Move to menu instead of dragging");
  await app.add({ stage: "applied" });
  await page.goto("/board");
  const card = (await page.getByRole("heading", { name: "Backend Engineer" }).boundingBox())!;
  // Away from the edge, where the board keeps scrolling for as long as a card is held there.
  const target = (await page.getByRole("heading", { name: /^Interview/ }).boundingBox())!;
  await page.mouse.move(card.x + 20, card.y + 30);
  await page.mouse.down();
  await page.mouse.move(target.x + 20, target.y + 60, { steps: 12 });
  await expect(page.getByText("Backend Engineer is over Interview.")).toBeAttached();
  await page.mouse.up();
  await expect(page.getByText("Backend Engineer moved to Interview.")).toBeVisible();
});

test("a card held at the edge scrolls the board to the stages behind it", async ({ app, page, isMobile }) => {
  test.skip(isMobile, "Phones use the Move to menu instead of dragging");
  await app.add({ stage: "applied" });
  await page.goto("/board");
  const card = (await page.getByRole("heading", { name: "Backend Engineer" }).boundingBox())!;
  await expect(page.getByRole("heading", { name: /^Withdrawn/ })).not.toBeInViewport();
  await page.mouse.move(card.x + 20, card.y + 30);
  await page.mouse.down();
  await page.mouse.move(page.viewportSize()!.width - 30, card.y + 30, { steps: 12 });
  await expect(page.getByText("Backend Engineer is over Withdrawn.")).toBeAttached();
  await page.mouse.up();
  await expect(page.getByText("Backend Engineer moved to Withdrawn.")).toBeVisible();
});

test("after Undo a card is in one column only, even when the other one loads slowly", async ({ app, page, isMobile }) => {
  test.skip(isMobile, "A phone shows one stage at a time");
  await app.add({ stage: "applied" });
  await page.goto("/board");
  await expect(app.column("Screening").getByText("Nothing here yet.")).toBeVisible();
  await page.getByRole("button", { name: "Drag Backend Engineer" }).focus();
  await pickUp(page, "Applied");
  await page.keyboard.press("ArrowRight");
  await expect(page.getByText("is over Screening")).toBeAttached();
  await page.keyboard.press("Space");
  await expect(page.getByText("Backend Engineer moved to Screening.")).toBeVisible();
  await page.route(/\/api\/applications\?stage=screening/, async (route) => {
    await new Promise((later) => setTimeout(later, 3000));
    await route.continue();
  });
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(app.column("Applied").getByRole("link", { name: "Backend Engineer" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Backend Engineer" })).toHaveCount(1, { timeout: 500 });
  await expect(app.column("Screening").getByText("Nothing here yet.")).toBeVisible({ timeout: 500 });
});

test("Ctrl+Z undoes a move while the panel is open", async ({ app, page, isMobile }) => {
  test.skip(isMobile, "Phones have no keyboard shortcuts");
  await app.add({ stage: "applied" });
  await page.goto("/board");
  await page.getByRole("link", { name: "Backend Engineer" }).click();
  const stage = page.getByRole("combobox", { name: "Stage" });
  await stage.selectOption("offer");
  await expect(page.getByText("Backend Engineer moved to Offer.")).toBeVisible();
  await page.keyboard.press("Control+z");
  await expect(page.getByText("The move was undone.")).toBeVisible();
  await expect(stage).toHaveValue("applied");
});

test("leaving Saved asks when you applied", async ({ app, page, isMobile }) => {
  const { application } = await app.add();
  await page.goto(`/applications/${application.id}`);
  await page.getByLabel("Stage").selectOption("applied");
  const ask = page.getByRole("dialog", { name: "When did you apply?" });
  await expect(ask.getByLabel("Applied on")).toHaveValue(/^\d{4}-\d\d-\d\d$/);
  await ask.getByRole("button", { name: "Move to Applied" }).click();
  await expect(page.getByLabel("Stage")).toHaveValue("applied");
  expect(isMobile).toBeDefined();
});

test("a refused move goes back and offers a retry", async ({ app, page }) => {
  await app.add({ stage: "applied" });
  await page.goto("/board");
  await page.route("**/stage", (route) => route.fulfill({ status: 500, json: {} }), { times: 1 });
  if (app.mobile) {
    await page.getByRole("button", { name: "Move Backend Engineer" }).click();
    await page.getByRole("menuitem", { name: "Offer" }).click();
  } else {
    await page.getByRole("button", { name: "Drag Backend Engineer" }).focus();
    await pickUp(page, "Applied");
    await page.keyboard.press("ArrowRight");
    await expect(page.getByText("is over Screening")).toBeAttached();
    await page.keyboard.press("Space");
  }
  await expect(page.getByText("Backend Engineer went back to Applied.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Backend Engineer" })).toBeVisible();
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByText(/Backend Engineer moved to/)).toBeVisible();
});

test("an edit in another tab is compared, never overwritten", async ({ app, page }) => {
  const { application } = await app.add();
  await page.goto(`/applications/${application.id}`);
  await page.getByRole("button", { name: "Edit details" }).click();
  const form = page.getByRole("dialog", { name: "Edit details" });
  await form.getByLabel("Location").fill("Pune");
  await app.request.patch(`/api/applications/${application.id}`, {
    data: { version: application.version, location: "Mumbai" },
    headers: { Origin: "http://localhost:3101" },
  });
  await form.getByRole("button", { name: "Save changes" }).click();
  await expect(form.getByText("Nothing was overwritten")).toBeVisible();
  await expect(form.getByRole("cell", { name: "Mumbai" })).toBeVisible();
  await expect(form.getByRole("cell", { name: "Pune" })).toBeVisible();
  await form.getByRole("button", { name: "Save my changes" }).click();
  await expect(page.getByRole("definition").filter({ hasText: "Pune" })).toBeVisible();
});

test("several applications move together, and Ctrl+Z takes it back", async ({ app, page, isMobile }) => {
  test.skip(isMobile, "Selecting several rows is for larger screens");
  await app.add({ title: "First role" });
  await app.add({ title: "Second role" });
  const { application } = await app.add({ title: "Third role" });
  await page.goto("/table");
  for (const title of ["First", "Second", "Third"]) await page.getByLabel(`Select ${title} role`).check();
  // The third one changes elsewhere, so only two can move.
  await app.request.patch(`/api/applications/${application.id}`, {
    data: { version: application.version, location: "Mumbai" },
    headers: { Origin: "http://localhost:3101" },
  });
  await page.getByRole("button", { name: "Move to" }).click();
  await page.getByRole("menuitem", { name: "Applied" }).click();
  const ask = page.getByRole("dialog", { name: "When did you apply?" });
  await expect(ask.getByText("all 3 jobs")).toBeVisible();
  await ask.getByRole("button", { name: "Move to Applied" }).click();
  await expect(page.getByText("2 moved to Applied.")).toBeVisible();
  await expect(page.getByText(/1 was not moved/)).toBeVisible();
  await expect(page.getByRole("row", { name: /First role/ })).toContainText("Applied");
  await expect(page.getByRole("row", { name: /Third role/ })).toContainText("Saved");
  await page.keyboard.press("Control+z");
  await expect(page.getByText("2 moves were undone.")).toBeVisible();
  await expect(page.getByRole("row", { name: /First role/ })).toContainText("Saved");
});

test("deleting an application can be undone", { tag: "@core" }, async ({ app, page }) => {
  const { application } = await app.add();
  const round = await app.post<{ id: string }>(`/api/applications/${application.id}/interviews`, { kind: "technical" });
  await app.post(`/api/interviews/${round.id}/questions`, { questions: ["What is an index?", "What is a cursor?"] });
  await page.goto(`/applications/${application.id}`);
  await page.getByRole("button", { name: "More actions" }).click();
  await page.getByRole("menuitem", { name: "Delete application" }).click();
  await expect(page.getByText("was deleted with 2 questions.")).toBeVisible();
  await expect(page.getByText("Your board is empty")).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByRole("link", { name: "Backend Engineer" })).toBeVisible();
  const bank = await (await app.request.get("/api/questions")).json();
  expect(bank.items).toHaveLength(2);
});

test("the panel has its own address, and Back closes it", async ({ app, page }) => {
  const { application } = await app.add();
  await page.goto("/board");
  await page.getByRole("link", { name: "Backend Engineer" }).click();
  await expect(page).toHaveURL(new RegExp(application.id));
  await expect(page.getByRole("dialog", { name: "Application" })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page).toHaveURL(/board/);
});

test("1,000 applications stay usable", async ({ app, page }) => {
  const rows = Array.from({ length: 1000 }, (_, n) => `Engineer ${n},Company ${n},applied,2026-01-02`);
  await app.post("/api/import", { text: ["Title,Company,Stage,Applied", ...rows].join("\n"), mapping: { title: 0, company: 1, stage: 2, applied_at: 3 } });
  await page.goto("/board");
  const cards = page.getByRole("main").getByRole("listitem");
  await expect(cards.first()).toBeVisible();
  expect(await cards.count()).toBeLessThanOrEqual(60);
  await cards.last().scrollIntoViewIfNeeded();
  await expect.poll(() => cards.count()).toBeGreaterThan(30);
});

test("long, right-to-left and HTML text is shown safely", async ({ app, page }) => {
  await app.add({ title: "مهندس برمجيات 🚀 ".repeat(20), company: "<img src=x onerror=alert(1)>" });
  await app.add({ title: "W".repeat(400), company: "Saffron Lathe" });
  await page.goto("/board");
  await expect(page.getByText("<img src=x onerror=alert(1)>")).toBeVisible();
  const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(extra).toBeLessThanOrEqual(0);
});
