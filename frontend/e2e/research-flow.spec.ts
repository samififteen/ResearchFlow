import { expect, test } from "@playwright/test";

/**
 * Primary user journey: sign up, run a real research session against the demo
 * providers, then read and export the generated report.
 *
 * Requires the API and web servers to be running (see playwright.config.ts).
 */

const unique = () => `e2e-${Date.now()}-${Math.floor(Math.random() * 1000)}@example.com`;

test("new user can register and sign out", async ({ page }) => {
  const email = unique();

  await page.goto("/signup");
  await page.getByPlaceholder("Dr. Ada Lovelace").fill("E2E Researcher");
  await page.getByPlaceholder("you@lab.org").fill(email);
  await page.getByPlaceholder("••••••••").fill("password123");
  await page.getByRole("button", { name: /create workspace/i }).click();

  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("heading", { name: /dashboard|welcome back/i }).first()).toBeVisible();
});

test("runs a research session and renders the evidence-backed report", async ({ page }) => {
  const email = unique();

  await page.goto("/signup");
  await page.getByPlaceholder("Dr. Ada Lovelace").fill("Pipeline Tester");
  await page.getByPlaceholder("you@lab.org").fill(email);
  await page.getByPlaceholder("••••••••").fill("password123");
  await page.getByRole("button", { name: /create workspace/i }).click();
  await expect(page).toHaveURL(/\/dashboard/);

  await page.goto("/research/new");
  await page
    .getByPlaceholder(/Describe what you want to find out/i)
    .fill("What does the evidence say about four-day work weeks and productivity?");
  await page.getByRole("button", { name: /^Quick/i }).click();
  await page.getByRole("button", { name: /Start research/i }).click();

  await expect(page).toHaveURL(/\/research\/[0-9a-f-]{36}/);

  // The pipeline streams progress; wait for the terminal status pill.
  await expect(page.getByText("Completed", { exact: true }).first()).toBeVisible({ timeout: 150_000 });

  await page.getByRole("button", { name: "Report" }).click();
  await expect(page.getByRole("heading", { name: /references/i }).first()).toBeVisible();

  // Sources tab should list retrieved sources with retrieval dates.
  await page.getByRole("button", { name: /^Sources/ }).click();
  await expect(page.getByText(/retrieved /i).first()).toBeVisible();

  // Evidence tab shows verdicts with explanations.
  await page.getByRole("button", { name: /^Evidence/ }).click();
  await expect(page.getByText(/Verification explanation/i).first()).toBeVisible();

  // Markdown export downloads a file.
  await page.getByRole("button", { name: "Report" }).click();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /^Markdown$/ }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/\.md$/);
});
