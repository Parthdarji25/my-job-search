import { type APIRequestContext, expect, test as base, type Page } from "@playwright/test";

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

// region: fixture
/** A signed-in page for a new user, so every test is independent. */
export const test = base.extend<{ app: App; noCrash: void }>({
  // Every test also fails on an uncaught error in the page, such as server and browser text that differ.
  noCrash: [
    async ({ page }, use) => {
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(error.message));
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
export { expect, type Page };
