import { type APIRequestContext, expect, test as base, type Page } from "@playwright/test";

import { ALL, CONTRAST, scan } from "../scripts/barriers.mjs";
import { pdf } from "../scripts/pdf.mjs";

const ORIGIN = "http://localhost:3101";

export class App {
  constructor(
    readonly page: Page,
    readonly request: APIRequestContext,
    readonly mobile: boolean,
  ) {}

  async post<T = Record<string, unknown>>(path: string, data: unknown): Promise<T> {
    const answer = await this.request.post(path, { data, headers: { Origin: ORIGIN } });
    if (!answer.ok()) throw new Error(`${path}: ${answer.status()} ${await answer.text()}`);
    return (await answer.json()) as T;
  }

  add(values: Record<string, unknown> = {}) {
    return this.post<{ application: { id: string; version: number } }>("/api/applications", {
      title: "Backend Engineer",
      company: "Juniper Kettle",
      ...values,
    });
  }

  /** Runs an agent to its end, or until it waits for a decision. Its answers come from e2e/ai-answers. */
  async runAgent(ask: Record<string, unknown>) {
    const { id } = await this.post<{ id: string }>("/api/agents/runs", ask);
    await expect
      .poll(async () => (await (await this.request.get(`/api/agents/runs/${id}`)).json()).status, { timeout: 30_000 })
      .toMatch(/waiting|succeeded/);
    return id;
  }

  openAdd() {
    return this.page.getByRole("button", { name: "Add", exact: true }).click();
  }

  /** Shows a stage on the phone board. The desktop board shows all of them. */
  async showStage(name: string) {
    if (this.mobile) await this.page.getByRole("group", { name: "Stage" }).getByRole("button", { name }).click();
  }

  column(name: string) {
    return this.mobile ? this.page.getByRole("main") : this.page.getByRole("region", { name, exact: false }).filter({ hasNot: this.page.getByRole("region") });
  }
}

/**
 * Seconds that an average person needs for some typing and clicks, by the keystroke-level model: 0.28 s for a key, and
 * 2.85 s for a click with the time to think, to take the mouse and to point.
 */
export const byHand = (typed: string, clicks: number) => typed.length * 0.28 + clicks * 2.85;

const line = (kind: "entry" | "bullet" | "text", text: string) => ({ kind, text });
/** Its lines get the IDs L1 to L6 in this order, and the prepared answers in e2e/ai-answers name them. */
export const RESUME = {
  name: "Backend CV",
  data: {
    contact: { name: "Nila Marrow", email: "nila@example.com" },
    sections: [
      { kind: "summary", title: "Summary", lines: [line("text", "Backend developer with 5 years of Python")] },
      {
        kind: "experience",
        title: "Experience",
        lines: [
          line("entry", "Software Engineer, Lantern Works, Mar 2022 - Present"),
          line("bullet", "Built an order service in Python and FastAPI that takes 4,000 orders a day"),
          line("bullet", "Wrote tests for the payment code, which found 12 bugs before release"),
          line("bullet", "Moved the order tables to PostgreSQL without downtime"),
        ],
      },
      { kind: "skills", title: "Skills", lines: [line("text", "Python, FastAPI, PostgreSQL, Docker")] },
    ],
  },
};
export const DESCRIPTION = "We build APIs in Python and FastAPI. You look after data models in PostgreSQL, and you write tests. Our services run on Kubernetes.";

/** The fictional person of the demo data, with 60 applications. Tests only look at their records. */
export class Demo {
  constructor(private readonly request: APIRequestContext) {}

  private async first(list: string) {
    const found = await (await this.request.get(list)).json();
    return (found.items ?? found)[0];
  }

  /** Fills in the ID of a record that has something to show, as in /applications/{app}. */
  async address(path: string): Promise<string> {
    const ids: Record<string, () => Promise<string>> = {
      app: async () => (await this.first("/api/applications?stage=interview&sort=questions")).id,
      saved: async () => (await this.first("/api/applications?stage=saved")).id,
      job: async () => (await this.first("/api/feed")).id,
      resume: async () => (await this.first("/api/resumes")).id,
      run: async () => (await this.first("/api/proposals?status=pending")).run_id,
    };
    const name = /\{(\w+)\}/.exec(path)?.[1];
    return name ? path.replace(`{${name}}`, await ids[name]!()) : path;
  }
}

// region: fixture
/** A signed-in page for a new user, so every test is independent. */
export const test = base.extend<{ app: App; demo: Demo; noCrash: void }>({
  // Every test also fails on an uncaught error in the page, such as server and browser text that differ,
  // and on a crash that the page caught and reported.
  noCrash: [
    async ({ page }, use) => {
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(error.message));
      page.on("request", (request) => request.url().endsWith("/api/errors") && errors.push(request.postData() ?? ""));
      await use();
      expect(errors).toEqual([]);
    },
    { auto: true },
  ],
  app: async ({ page, context, isMobile }, use) => {
    const app = new App(page, context.request, isMobile);
    await app.post("/api/auth/test", { email: `${crypto.randomUUID()}@example.com` });
    await use(app);
  },
  demo: async ({ page, context, isMobile }, use) => {
    await new App(page, context.request, isMobile).post("/api/auth/test", { email: "demo@example.com" });
    await use(new Demo(context.request));
  },
});
// endregion: fixture

// region: barriers
/** What gets in the way of people on this page, or in one part of it. In dark colors only the contrast can differ. */
export async function barriers(page: Page, part?: string): Promise<string[]> {
  const found: string[] = [];
  for (const [colorScheme, rules] of [["light", ALL], ["dark", CONTRAST]] as const) {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    for (const { id, help, where } of await scan(page, rules, part)) found.push(`${help} (${id}, ${colorScheme}): ${where}`);
  }
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "no-preference" });
  return found;
}
// endregion: barriers

export { expect, type Page, pdf };
