import { type APIRequestContext, expect, test as base, type Page } from "@playwright/test";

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

// region: fixture
/** A signed-in page for a new user, so every test is independent. */
export const test = base.extend<{ app: App; noCrash: void }>({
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
});
// endregion: fixture
export { expect, type Page, pdf };
