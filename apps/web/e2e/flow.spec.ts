import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";

const ROOT = path.resolve(__dirname, "../../..");
const SHOTS = process.env.SENTINEL_SHOTS;

/** The test project from this repository, as a person would upload it. */
function archive(): Buffer {
  return execFileSync("git", ["archive", "--format=zip", "HEAD:fixtures/ts-shop"], { cwd: ROOT });
}

async function check(page: Page, name: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect.soft(violations.map((v) => `${v.id}: ${v.nodes[0].html}`), `${name} is accessible`).toEqual([]);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect.soft(overflow, `${name} fits the screen`).toBeLessThanOrEqual(0);
  if (SHOTS) {
    mkdirSync(SHOTS, { recursive: true });
    await page.screenshot({ path: path.join(SHOTS, `${test.info().project.name}-${name}.png`) });
  }
}

test("landing page", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Audit the code");
  const medium = page.getByRole("button", { name: /^Medium, / });
  await medium.click();
  await expect(medium).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("slider", { name: "Choose a file" }).fill("0");
  await expect(page.getByRole("slider", { name: "Choose a file" })).toHaveAttribute("aria-valuetext", /^apps\//);
  await page.getByRole("button", { name: /Run the scanners/ }).click();
  await expect(page.locator("#process")).toContainText("gitleaks");
  await page.locator("#graph").scrollIntoViewIfNeeded();
  await expect(page.locator(".react-flow__node").first()).toBeVisible();
  await check(page, "landing");
});

test("signed-out visitors are sent to sign in and come back", async ({ page }) => {
  await page.goto("/metrics");
  await expect(page).toHaveURL(/\/login\?next=%2Fmetrics/);
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("main").getByRole("alert")).toBeVisible();
  await check(page, "login");
});

test("from a new account to an exported report", async ({ page }) => {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  const email = `e2e-${test.info().project.name}-${Date.now()}@example.com`;

  await test.step("create an account", async () => {
    await page.goto("/register");
    await page.getByLabel("Name").fill("Test Person");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill("a long password for tests");
    await check(page, "register");
    await page.getByRole("button", { name: "Create account" }).click();
  });

  await test.step("upload and analyse", async () => {
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("tab", { name: "ZIP file" }).click();
    await dialog.getByLabel("Name").fill("ts-shop");
    await dialog.getByLabel("ZIP file").setInputFiles({ name: "shop.zip", mimeType: "application/zip", buffer: archive() });
    await dialog.getByRole("button", { name: "Add and analyse" }).click();
    await expect(page).toHaveURL(/\/repositories\/[0-9a-f-]{36}/);
    await expect(page.getByRole("img", { name: /^Health score \d+ of 100/ })).toBeVisible({ timeout: 60_000 });
    await check(page, "repository");
  });
  const id = new URL(page.url()).pathname.split("/").pop();

  await test.step("dismiss a finding with a reason", async () => {
    await page.goto(`/findings?repo=${id}`);
    await page.getByLabel("Search findings").fill("circular");
    await page.getByLabel("Search findings").press("Enter");
    await page.getByRole("link", { name: /Circular import/ }).first().click();
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Circular import");
    await check(page, "finding");
    await page.getByRole("button", { name: "Change status" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Status").selectOption("false_positive");
    await dialog.getByLabel("Reason").fill("Loaded lazily in production");
    await dialog.getByRole("button", { name: "Save status" }).click();
    await expect(page.getByText("Open to false positive")).toBeVisible();
    await expect(page.getByText("Loaded lazily in production")).toBeVisible();
  });

  await test.step("group and filter findings", async () => {
    await page.goto(`/findings?repo=${id}`);
    await expect(page.getByRole("region", { name: "Findings" })).toBeVisible();
    await check(page, "findings");
    await page.getByLabel("Group by").selectOption("rule");
    await page.getByRole("main").getByRole("listitem").getByRole("button").first().click();
    await expect(page).toHaveURL(/rule=SNT-/);
  });

  await test.step("explore the graph", async () => {
    await page.goto(`/graph?repo=${id}`);
    await page.locator(".react-flow__node").first().click();
    await expect(page.getByRole("heading", { name: "Selected" })).toBeVisible();
    await page.getByRole("button", { name: "Show only its neighbours" }).click();
    await expect(page.getByRole("button", { name: "Show everything" })).toBeVisible();
    await check(page, "graph");
  });

  await test.step("add an architecture rule", async () => {
    await page.goto(`/architecture?repo=${id}`);
    await page.getByRole("button", { name: "Add rule" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Identifier").fill("ui-no-data");
    await dialog.getByLabel("Name").fill("Screens do not read data");
    await dialog.getByLabel("Files in", { exact: true }).fill("src/ui/**");
    await dialog.getByLabel("Files in the target").fill("src/data/**");
    await dialog.getByRole("button", { name: "Save rule" }).click();
    await expect(page.getByText("Screens do not read data")).toBeVisible();
    await check(page, "architecture");
  });

  await test.step("open every other page", async () => {
    for (const [route, heading] of [
      ["overview", "Overview"],
      ["repositories", "Repositories"],
      ["history", "Analysis history"],
      ["security", "Security"],
      ["metrics", "Metrics"],
      ["ai-review", "AI review"],
      ["settings", "Settings"],
    ]) {
      await page.goto(`/${route}?repo=${id}`);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
      await expect(page.getByRole("status")).toHaveCount(0);
      await check(page, route);
    }
  });

  await test.step("export the report", async () => {
    await page.goto(`/repositories/${id}`);
    for (const format of ["PDF", "HTML", "Markdown", "JSON"]) {
      const download = page.waitForEvent("download");
      await page.getByRole("link", { name: format, exact: true }).click();
      expect((await download).suggestedFilename()).toMatch(/^sentinel-ts-shop-/);
      expect(await (await download).failure()).toBeNull();
    }
  });

  await test.step("delete the account", async () => {
    await page.goto("/settings");
    await page.getByRole("button", { name: "Delete account" }).click();
    await page.getByRole("dialog").getByLabel("Email").fill(email);
    await page.getByRole("dialog").getByRole("button", { name: "Delete account" }).click();
    await expect(page).toHaveURL(/\/$/);
    expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);
  });
  expect(problems).toEqual([]);
});
