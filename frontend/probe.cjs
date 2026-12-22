/* Runtime error probe: loads key routes in headless Edge and reports
   console errors, page errors, and error-boundary fallbacks. */
const puppeteer = require("puppeteer-core");

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const BASE = "http://localhost:5199";
const ROUTES = ["/", "/login", "/register", "/forgot-password", "/dashboard", "/plagiarism", "/scan-history"];

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE,
    headless: "new",
    args: ["--no-sandbox", "--disable-gpu"],
  });
  const page = await browser.newPage();
  const problems = [];

  page.on("pageerror", (e) => problems.push(`[pageerror] ${e.message}`));
  page.on("console", (msg) => {
    if (msg.type() === "error") problems.push(`[console] ${msg.text()}`);
  });

  for (const route of ROUTES) {
    problems.length = 0;
    try {
      await page.goto(BASE + route, { waitUntil: "networkidle2", timeout: 20000 });
      await new Promise((r) => setTimeout(r, 2500));
      const bodyText = await page.evaluate(() => document.body.innerText.slice(0, 600));
      const flagged = /Something went wrong|Page Error|An unexpected error/i.test(bodyText);
      console.log(`\n=== ${route} === ${flagged ? "ERROR FALLBACK SHOWN" : "ok"}`);
      if (flagged) console.log("BODY:", bodyText.replace(/\n+/g, " | ").slice(0, 300));
      const uniq = [...new Set(problems)];
      uniq.forEach((p) => console.log("  " + p.slice(0, 400)));
    } catch (e) {
      console.log(`\n=== ${route} === NAV FAIL: ${e.message}`);
    }
  }
  await browser.close();
})();
