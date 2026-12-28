import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => {
    if (message.type() === "error" && /hydrat/i.test(message.text())) errors.push(message.text());
  });
  await page.goto("/");
  await expect(page.getByRole("article")).toContainText("Expected result");
  expect(errors).toEqual([]);
});

test("ranked results and case details", async ({ page }) => {
  const matches = page.locator("section button");
  const scores = await matches.locator(":scope > span:last-child").allTextContents();
  expect(scores.length).toBe(5);
  expect(scores.map(Number)).toEqual(scores.map(Number).sort((a,b) => b-a));
  await page.getByRole("button", { name: /TC-002/ }).click();
  await expect(page.getByRole("article")).toContainText("The dashboard opens");
  await expect(page.getByRole("listitem")).toHaveCount(2);
});

test("select requirement and narrow by keyword", async ({ page }) => {
  await page.getByLabel("Requirement").selectOption("REQ-007");
  await page.getByLabel(/Keywords/).fill("aliases");
  await page.getByRole("button", { name: "Search cases" }).click();
  await expect(page.getByRole("article")).toContainText("TC-026");
  await expect(page.locator("section button")).toHaveCount(1);
});

test("unrelated requirement clears stale details", async ({ page }) => {
  await page.getByLabel("Requirement").selectOption("REQ-009");
  await page.getByRole("button", { name: "Search cases" }).click();
  await expect(page.getByRole("status")).toContainText("No matching");
  await expect(page.getByRole("article")).toHaveCount(0);
});
