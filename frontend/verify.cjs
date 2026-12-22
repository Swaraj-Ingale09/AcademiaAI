/* Phase 1 visual verification: /__kit in both themes at 1440 + 390,
   plus render checks for landing / a tool page / login. */
const { chromium } = require("playwright-core");

const OUT = "C:\\Users\\ASUS ROG\\AppData\\Local\\Temp\\opencode";
const URL = "http://localhost:3000/";

async function shot(browser, { name, path, theme, width, height = 900, fullPage = false }) {
  const ctx = await browser.newContext({ viewport: { width, height } });
  await ctx.addInitScript((t) => localStorage.setItem("theme", t), theme);
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(`[${name}] console: ` + m.text());
  });
  page.on("pageerror", (e) => errors.push(`[${name}] pageerror: ` + e.message));

  await page.goto(URL + path, { waitUntil: "networkidle" });
  await page.waitForTimeout(2200);
  await page.screenshot({ path: `${OUT}\\${name}.png`, fullPage });
  await ctx.close();
  return errors;
}

(async () => {
  const browser = await chromium.launch({
    executablePath:
      "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    headless: true,
  });

  const all = [];
  all.push(...await shot(browser, { name: "p1-kit-1440-dark", path: "__kit", theme: "dark", width: 1440, fullPage: true }));
  all.push(...await shot(browser, { name: "p1-kit-1440-light", path: "__kit", theme: "light", width: 1440, fullPage: true }));
  all.push(...await shot(browser, { name: "p1-kit-390-dark", path: "__kit", theme: "dark", width: 390, height: 844, fullPage: true }));
  all.push(...await shot(browser, { name: "p1-kit-390-light", path: "__kit", theme: "light", width: 390, height: 844, fullPage: true }));
  all.push(...await shot(browser, { name: "p1-landing-1440", path: "", theme: "dark", width: 1440 }));
  all.push(...await shot(browser, { name: "p1-landing-1440-light", path: "", theme: "light", width: 1440 }));
  all.push(...await shot(browser, { name: "p1-landing-390", path: "", theme: "dark", width: 390, height: 844 }));
  all.push(...await shot(browser, { name: "p1-notfound-1440", path: "no-such-page", theme: "dark", width: 1440 }));
  all.push(...await shot(browser, { name: "p1-notfound-390-light", path: "no-such-page", theme: "light", width: 390, height: 844 }));
  all.push(...await shot(browser, { name: "p1-plagiarism-1440", path: "plagiarism", theme: "dark", width: 1440 }));
  all.push(...await shot(browser, { name: "p1-login-1440-light", path: "login", theme: "light", width: 1440 }));

  console.log("ERRORS:", all.length ? "\n" + all.join("\n") : "none");
  await browser.close();
})();
