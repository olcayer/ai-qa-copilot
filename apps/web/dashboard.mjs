import { chromium } from "@playwright/test";

// Use a transient profile so extensions cannot rewrite the page before hydration.
const browser = await chromium.launch({
  channel: process.platform === "win32" ? "msedge" : "chrome",
  headless: false,
  args: ["--disable-extensions"],
});
try {
  const page = await browser.newPage({ viewport: null });
  page.on("close", () => browser.close());
  page.on("console", message => {
    if (message.type() === "error") console.error(message.text());
  });
  await page.goto("http://127.0.0.1:3000/");
  if (process.argv.includes("--check")) {
    await page.locator("article").waitFor();
    console.log("Dashboard loaded");
    await browser.close();
  }
} catch (error) {
  await browser.close();
  throw error;
}
