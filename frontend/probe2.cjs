/* Probe #2: authenticated-ish session — fake tokens in localStorage so
   protected routes render Layout + pages instead of redirecting. */
const puppeteer = require("puppeteer-core");
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const BASE = "http://localhost:5199";
const ROUTES = ["/dashboard", "/plagiarism", "/ai-detection", "/paraphraser", "/grammar", "/humanizer", "/format-check", "/citations", "/research", "/writing", "/compare", "/scan-history"];

(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: "new", args: ["--no-sandbox", "--disable-gpu"] });
  const page = await browser.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push(`[pageerror] ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") problems.push(`[console] ${m.text()}`); });

  await page.evaluateOnNewDocument(() => {
    localStorage.setItem("tokens", JSON.stringify({ access: "fake-access", refresh: "fake-refresh" }));
  });

  for (const route of ROUTES) {
    problems.length = 0;
    try {
      await page.goto(BASE + route, { waitUntil: "networkidle2", timeout: 20000 });
      await new Promise((r) => setTimeout(r, 2500));
      const txt = await page.evaluate(() => document.body.innerText.slice(0, 800));
      const flagged = /Something went wrong|Page Error|An unexpected error/i.test(txt);
      console.log(`\n=== ${route} === ${flagged ? "ERROR FALLBACK SHOWN" : "ok"}`);
      if (flagged) console.log("BODY:", txt.replace(/\n+/g, " | ").slice(0, 400));
      [...new Set(problems)].forEach((p) => console.log("  " + p.slice(0, 500)));
    } catch (e) { console.log(`\n=== ${route} === NAV FAIL: ${e.message}`); }
  }
  await browser.close();
})();
