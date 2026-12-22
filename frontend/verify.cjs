/* One-off visual verification script for the Proving Light rebuild. */
const { chromium } = require("playwright-core");

const OUT = "C:\\Users\\ASUS ROG\\AppData\\Local\\Temp\\opencode";
const URL = "http://localhost:3000/";

(async () => {
  const browser = await chromium.launch({
    executablePath:
      "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    headless: true,
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  const errors = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push("console: " + m.text());
  });
  page.on("pageerror", (e) => errors.push("pageerror: " + e.message));

  // 1. Hero
  await page.goto(URL, { waitUntil: "networkidle" });
  await page.waitForTimeout(3000);
  await page.screenshot({ path: OUT + "\\v-hero.png" });

  // 2. Journey chapters — scroll to fractions of the journey wrapper
  const box = await page.evaluate(() => {
    const el = document.getElementById("journey");
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { top: r.top + window.scrollY, height: el.offsetHeight };
  });
  if (!box) {
    console.log("JOURNEY NOT FOUND");
  } else {
    console.log("journey:", JSON.stringify(box));
    const steps = [0.02, 0.2, 0.4, 0.6, 0.8, 0.97];
    for (let i = 0; i < steps.length; i++) {
      const y = box.top + box.height * steps[i] - (i === 0 ? 0 : 0);
      await page.evaluate((yy) => window.scrollTo(0, yy), y);
      await page.waitForTimeout(1400);
      await page.screenshot({ path: `${OUT}\\v-journey-${i + 1}.png` });
    }
  }

  // 3. Instruments + footer
  await page.evaluate(() => {
    const el = document.getElementById("tools");
    if (el) el.scrollIntoView();
  });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: OUT + "\\v-instruments.png" });

  // 4. A tool page (plagiarism) — app shell
  await page.goto(URL + "plagiarism", { waitUntil: "networkidle" });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + "\\v-tool-plagiarism.png" });

  // 5. Login
  await page.goto(URL + "login", { waitUntil: "networkidle" });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + "\\v-login.png" });

  // 6. Dashboard (may redirect to login)
  await page.goto(URL + "dashboard", { waitUntil: "networkidle" });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: OUT + "\\v-dashboard.png" });

  console.log("ERRORS:", errors.length ? errors.join("\n") : "none");
  await browser.close();
})();
