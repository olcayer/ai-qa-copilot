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

test("semantic question and labeled fallback", async ({ page }) => {
  const question = "What happens after too many bad guesses?";
  const item = { id: "TC-001", title: "Lock account on fifth failure", revision: 1,
    area: "Login", steps: ["Try five times"], expected: "Account locks" };
  let fallback = false;
  await page.route("**/api/v1/recommendations", route => {
    expect(route.request().postDataJSON()).toMatchObject({ method: "semantic", query: question });
    return route.fulfill({ json: { method: fallback ? "keyword" : "semantic",
      matches: [{ ...item, score: fallback ? 2 : 0.8754 }] } });
  });
  await page.getByLabel("Search method").selectOption("semantic");
  await page.getByLabel(/Synthetic question/).fill(question);
  await page.getByText("Search cases", { exact: true }).click();
  await expect(page.locator("section")).toContainText("Cosine similarity");
  await expect(page.locator("section")).toContainText("0.875");
  fallback = true;
  await page.getByText("Search cases", { exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Showing keyword results");
  await expect(page.locator("section")).toContainText("Keyword score");
});

test("hybrid ranking clears details when nothing qualifies", async ({ page }) => {
  await page.route("**/api/v1/recommendations", route => {
    const { method, query } = route.request().postDataJSON();
    expect(method).toBe("hybrid");
    const item = { id: "TC-001", title: "Lock account", area: "Login", revision: 1,
      steps: ["Try five times"], expected: "Account locks", score: 2 / 61 };
    return route.fulfill({ json: { method, matches: query ? [] : [item] } });
  });
  await page.getByLabel("Search method").selectOption("hybrid");
  const submit = page.getByRole("button", { name: "Search cases" });
  await submit.click();
  await expect(page.locator("section")).toContainText("RRF score");
  await expect(page.locator("section")).toContainText("0.03279");
  await page.getByLabel(/Synthetic question/).fill("Can I book a flight?");
  await submit.click();
  await expect(page.getByRole("status")).toContainText("No matching");
  await expect(page.getByRole("article")).toHaveCount(0);
});
