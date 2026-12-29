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

test("coverage separates evidence from drafts and requires approval", async ({ page }) => {
  const draft = { classification: "evidence_supported", reasons: [], duplicates: [], evidence: [], id: "demo", kind: "boundary", risk: "high", scenario: "Concurrent failures",
    steps: ["Submit twice"], expected: "Lock once", recommendation: "Check the counter", sources: ["TC-001"] };
  let writes = 0;
  await page.route("**/api/v1/requirements/*/coverage", route => route.fulfill({
    json: route.request().method() === "GET" ? { approved: [] } : {
      method: "hybrid", status: "ready", drafts: [draft],
      existing: [{ id: "TC-001", title: "Stored lockout evidence", steps: ["Fail"], expected: "Lock" }]
    }
  }));
  await page.route("**/api/v1/recommendations/*/accept", route => {
    expect(route.request().postDataJSON()).toEqual({ approved: true, requirement_id: "REQ-001" });
    expect(route.request().headers()["x-qa-review"]).toBe("1");
    writes++;
    return route.fulfill({ json: { approved: true, id: "demo" } });
  });
  await page.getByRole("button", { name: "Analyse coverage" }).click();
  await expect(page.getByText(/Stored lockout evidence/)).toBeVisible();
  await expect(page.getByText(/Evidence-supported draft/)).toBeVisible();
  await expect(page.getByText(/Related cases/)).toContainText("TC-001");
  expect(writes).toBe(0);
  await page.getByRole("button", { name: "Approve and save boundary test" }).click();
  await expect(page.getByText(/Human-approved AI cases/)).toBeVisible();
  expect(writes).toBe(1);
  await page.getByLabel("Requirement").selectOption("REQ-009");
  await expect(page.getByText(/Concurrent failures/)).toHaveCount(0);
});

test("coverage handles missing evidence and unavailable EURI", async ({ page }) => {
  let status = "insufficient_context";
  await page.route("**/api/v1/requirements/*/coverage", route => route.fulfill({
    json: { method: "keyword", status, existing: [], drafts: [] }
  }));
  const analyse = page.getByRole("button", { name: "Analyse coverage" });
  await analyse.click();
  await expect(page.getByText(/Insufficient evidence/)).toBeVisible();
  status = "provider_unavailable";
  await analyse.click();
  await expect(page.getByText(/EURI could not generate/)).toBeVisible();
  await expect(page.getByText(/Approve and save/)).toHaveCount(0);
});

test("unresolved suggestions expose evidence and cannot be approved", async ({ page }) => {
  let drafts = ["requires_clarification", "unsupported_or_contradictory", "potential_duplicate"].map(
    (classification, i) => ({
      id: String(i), classification, reasons: ["Unverified numeric value"], duplicates: i === 2 ? ["TC-005"] : [],
      evidence: [{ id: "TC-005", steps: ["Advance the clock"], expected: "Access is restored" }],
      scenario: "Check timing", kind: "boundary", steps: ["Wait"], expected: "Check access",
      recommendation: "Clarify timing", risk: "medium", sources: ["TC-005"]
    }));
  await page.route("**/api/v1/requirements/*/coverage", route => route.fulfill({
    json: { method: "hybrid", existing: [], status: drafts.length ? "ready" : "no_gaps", drafts }
  }));
  const analyse = page.getByRole("button", { name: "Analyse coverage" });
  await analyse.click();
  await expect(page.getByText("Approval blocked")).toHaveCount(3);
  await expect(page.getByText(/Potential duplicate/)).toBeVisible();
  await expect(page.getByText(/Requires clarification/)).toBeVisible();
  await expect(page.getByText(/Unsupported or contradictory/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Approve and save/ })).toHaveCount(0);
  await page.getByText("Check cited evidence").first().click();
  await expect(page.getByText(/Advance the clock/).first()).toBeVisible();
  drafts = [];
  await analyse.click();
  await expect(page.getByText(/No additional scenarios/)).toBeVisible();
});

test("local WebSocket requires consent and stops cleanly", async ({ page }) => {
  const start = page.getByRole("button", { name: "Start session" });
  await expect(start).toBeDisabled();
  await page.getByLabel(/I consent/).check();
  await start.click();
  await expect(page.getByText(/Connected.*6 calls left/)).toBeVisible();
  await page.getByRole("button", { name: "Stop session" }).click();
  await expect(start).toBeDisabled();
});

test("screen and microphone denial never send media", async ({ page }) => {
  const sent: string[] = [];
  await page.routeWebSocket("**/live/ws", ws => {
    ws.onMessage(message => {
      sent.push(String(message));
      if (message === "start") ws.send(JSON.stringify({ type: "started", enabled: true, voice: true, remaining: 6, seconds: 300 }));
    });
  });
  await page.evaluate(() => {
    const deny = async () => { throw new DOMException("Denied", "NotAllowedError"); };
    navigator.mediaDevices.getDisplayMedia = deny;
    navigator.mediaDevices.getUserMedia = deny;
  });
  await page.getByLabel(/I consent/).check();
  await page.getByText("Start session").click();
  await page.getByText("Share demo tab").click();
  await expect(page.getByText(/Screen sharing denied/)).toBeVisible();
  await page.getByText(/Record question/).click();
  await expect(page.getByText(/Microphone denied/)).toBeVisible();
  await expect(page.getByText(/Confirm image/)).toBeDisabled();
  expect(sent).toEqual(["start"]);
});

test("only a confirmed demo state is sent and disconnect stops capture", async ({ page }) => {
  const messages: string[] = [];
  let disconnect = () => {};
  await page.routeWebSocket("**/live/ws", ws => {
    disconnect = () => { void ws.close({code: 4001}); };
    ws.onMessage(message => {
      messages.push(String(message));
      if (message === "start") ws.send(JSON.stringify({ type: "started", enabled: true, remaining: 6, seconds: 300 }));
      else if (messages.length === 2) ws.send(JSON.stringify({type: "guidance", result: {
        attempts: 4, status: "Active", classification: "Expected behaviour",
        reason: "REQ-001 expects Active after 4 failed attempts.", next: "Check valid credentials."
      }}));
      else ws.send(JSON.stringify({type: "error", code: "provider_unavailable"}));
    });
  });
  await page.evaluate(() => {
    let first = true;
    navigator.mediaDevices.getDisplayMedia = async () => {
      const canvas = document.createElement("canvas");
      const stream = canvas.captureStream();
      const track = stream.getVideoTracks()[0];
      const surface = first ? "monitor" : "browser";
      first = false;
      track.getSettings = () => ({displaySurface: surface});
      Object.assign(track, {getCaptureHandle: () => ({origin: location.origin, handle: "qa-login:four"})});
      Object.assign(window, {testTrack: track});
      return stream;
    };
  });
  await page.getByLabel(/I consent/).check();
  await page.getByText("Start session").click();
  await page.getByText("Share demo tab").click();
  await expect(page.getByText(/Only the QA Lab/)).toBeVisible();
  await page.getByText("Share demo tab").click();
  const button = page.getByText(/Confirm image/);
  await expect(button).toBeEnabled();
  expect(messages).toEqual(["start"]);
  await button.click();
  await expect(page.getByText("Expected behaviour")).toBeVisible();
  await expect(page.getByText(/Potential defect/)).toHaveCount(0);
  await button.click();
  await expect(page.getByText(/EURI could not answer/)).toBeVisible();
  expect(JSON.parse(messages[1])).toEqual({type:"analyse", state:"four", question:"next", confirm:true});
  disconnect();
  await expect(page.getByText("Session expired.")).toBeVisible();
  expect(await page.evaluate(() => (window as Window & { testTrack?: MediaStreamTrack }).testTrack?.readyState)).toBe("ended");
});

test("dedicated demo renders the simulated lockout defect", async ({page}) => {
  await page.goto("/demo");
  await page.getByText("Simulate defect").click();
  await expect(page.getByRole("img", { name: /Synthetic login screen/ })).toHaveAttribute("src", "/api/v1/live/demo/defect");
  await expect.poll(() => page.getByRole("img", { name: /Synthetic login screen/ }).evaluate(img => (img as HTMLImageElement).naturalWidth)).toBe(800);
});
