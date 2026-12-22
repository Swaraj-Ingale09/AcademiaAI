/* Probe #3: fully authenticated session with stubbed API — renders real
   Layout + protected pages and reports any runtime crashes. */
const puppeteer = require("puppeteer-core");
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const BASE = "http://localhost:5199";
const ROUTES = ["/dashboard", "/plagiarism", "/ai-detection", "/paraphraser", "/grammar", "/humanizer", "/format-check", "/citations", "/research", "/writing", "/compare", "/scan-history"];

const USER = {
  id: 1, email: "probe@test.edu", username: "probe", university: "Test University",
  role: "student", is_premium: false,
  storage_used: 1048576, storage_used_mb: 1, storage_limit: 104857600, storage_limit_mb: 100,
  scans_this_month: 2, scans_limit: 20, can_scan: true,
};
const STATS = { total_scans: 5, total_rewrites: 3, total_grammar_checks: 4, total_documents: 6, scans_this_month: 2, scans_limit: 20, storage_used_mb: 1, storage_limit_mb: 100, is_premium: false };

(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: "new", args: ["--no-sandbox", "--disable-gpu"] });
  const page = await browser.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push(`[pageerror] ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") problems.push(`[console] ${m.text()}`); });

  await page.setRequestInterception(true);
  const HEALTH = { status: "ok", checks: { database: "ok", redis: "ok", disk: { free_gb: 120.5, total_gb: 500, percent_free: 75.9, status: "ok" } } };
  const METRICS = { total_scans: 42, scans_last_30_days: 17, active_users_30_days: 6, avg_scan_time_ms: 1450.5, error_rate_percent: 0, period: "30_days" };
  page.on("request", (req) => {
    const url = req.url();
    if (url.includes("/api/auth/profile/")) {
      return req.respond({ status: 200, contentType: "application/json", body: JSON.stringify(USER) });
    }
    if (url.includes("/api/health/")) {
      return req.respond({ status: 200, contentType: "application/json", body: JSON.stringify(HEALTH) });
    }
    if (url.includes("/api/metrics/")) {
      return req.respond({ status: 200, contentType: "application/json", body: JSON.stringify(METRICS) });
    }
    if (url.includes("/api/stats") || url.includes("/stats/")) {
      return req.respond({ status: 200, contentType: "application/json", body: JSON.stringify(STATS) });
    }
    if (url.includes("/api/")) {
      return req.respond({ status: 200, contentType: "application/json", body: "[]" });
    }
    req.continue();
  });

  await page.evaluateOnNewDocument(() => {
    localStorage.setItem("tokens", JSON.stringify({ access: "fake-access", refresh: "fake-refresh" }));
  });

  for (const route of ROUTES) {
    problems.length = 0;
    try {
      await page.goto(BASE + route, { waitUntil: "networkidle2", timeout: 25000 });
      await new Promise((r) => setTimeout(r, 3000));
      const txt = await page.evaluate(() => document.body.innerText.slice(0, 900));
      const flagged = /Something went wrong|Page Error|An unexpected error/i.test(txt);
      console.log(`\n=== ${route} === ${flagged ? "ERROR FALLBACK SHOWN" : "ok"}`);
      if (flagged) console.log("BODY:", txt.replace(/\n+/g, " | ").slice(0, 500));
      [...new Set(problems)].filter((p) => !p.includes("401") && !p.includes("429")).forEach((p) => console.log("  " + p.slice(0, 600)));
    } catch (e) { console.log(`\n=== ${route} === NAV FAIL: ${e.message}`); }
  }
  await browser.close();
})();
