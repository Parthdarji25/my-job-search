import { type App, expect, test } from "./helpers";

const ORIGIN = "http://localhost:3101";

async function move(app: App, { id, version }: { id: string; version: number }, stage: string) {
  return app.post<{ id: string; version: number }>(`/api/applications/${id}/stage`, { stage, version });
}

test("insights say who answered, how far things got and where the job was found", async ({ app, page, isMobile }) => {
  await app.add({ company: "Only Saved" });
  await app.add({ company: "Quiet One", stage: "applied", source: "LinkedIn" });
  await move(app, (await app.add({ company: "Kind No", stage: "applied", source: "LinkedIn" })).application, "rejected");
  await move(app, (await app.add({ company: "Good Talk", stage: "applied", source: "Referral" })).application, "interview");

  await page.goto("/home");
  if (isMobile) {
    await page.getByRole("link", { name: "More" }).click();
    await page.getByRole("link", { name: "Insights" }).click();
  } else {
    // Shortcuts work from the moment the page is ready.
    await expect(page.getByRole("button", { name: "Add", exact: true })).toBeEnabled();
    await page.keyboard.press("g");
    await page.keyboard.press("i");
  }
  await expect(page.getByText("2 of 3 applications got an answer")).toBeVisible();
  await expect(page.getByText("1 application led to an interview. No offer yet.")).toBeVisible();
  await expect(page.getByRole("img", { name: /Saved: 4, Applied: 3, Screening: 1, Interview: 1, Offer: 0, Accepted: 0$/ })).toBeVisible();
  await page.getByText("Show the numbers").first().click();
  await expect(page.getByRole("row", { name: "Interview 1 33%" })).toBeVisible();

  await page.getByRole("link", { name: "Still waiting" }).click();
  await expect(page).toHaveURL(/\/applied\?stage=applied/);
  await expect(page.getByText("Quiet One").locator("visible=true")).toBeVisible();
  await expect(page.getByText("Kind No")).toHaveCount(0);

  await page.goBack();
  await page.getByRole("link", { name: "Referral" }).locator("visible=true").click();
  await expect(page.getByText("Good Talk").locator("visible=true")).toBeVisible();
  await expect(page.getByText("Quiet One")).toHaveCount(0);
});

test("a weak topic leads to its questions, and the filter stays after a reload", async ({ app, page }) => {
  const { application } = await app.add({ stage: "interview" });
  const rows = await app.post<{ id: string }[]>(`/api/applications/${application.id}/questions`, { questions: ["What is a consumer group?", "What is an index?"] });
  const details = [
    { topic: "Kafka", outcome: "poor" },
    { topic: "SQL", outcome: "good" },
  ];
  for (const [n, data] of details.entries()) await app.request.patch(`/api/questions/${rows[n]!.id}`, { data, headers: { Origin: ORIGIN } });

  await page.goto("/insights");
  const weakest = page.locator("section").filter({ has: page.getByRole("heading", { name: "Your weakest topics" }) });
  await expect(weakest.getByRole("listitem")).toHaveText(["Kafka1 poor"]);
  await weakest.getByRole("link", { name: "Kafka" }).click();
  await expect(page.getByText("What is a consumer group?")).toBeVisible();
  await expect(page.getByText("What is an index?")).toHaveCount(0);
  await page.reload();
  await expect(page.getByLabel("Topic")).toHaveValue("Kafka");
  await expect(page.getByText("What is an index?")).toHaveCount(0);
  await page.getByLabel("Topic").selectOption("SQL");
  await expect(page.getByText("What is an index?")).toBeVisible();
});

test("a new account gets the next step, and the first job brings the first numbers", async ({ app, page }) => {
  expect(app.mobile).toBeDefined();
  await page.goto("/insights");
  await expect(page.getByRole("heading", { name: "No numbers yet" })).toBeVisible();
  await page.getByRole("button", { name: "Add a job" }).click();
  await page.getByText("I already applied").click();
  await page.getByLabel("Job title").fill("First job");
  await page.getByLabel("Company").fill("Acorn");
  await page.getByRole("button", { name: "Save job" }).click();
  await expect(page.getByText("1 application, no answer yet")).toBeVisible();
});
