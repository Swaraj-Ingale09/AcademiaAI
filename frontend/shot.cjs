/* Screenshot the landing page at several scroll depths. */
const puppeteer = require("puppeteer-core");
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const OUT = "C:\\Users\\ASUS ROG\\AppData\\Local\\Temp\\opencode";

(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: "new", args: ["--no-sandbox", "--disable-gpu", "--force-device-scale-factor=1"] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });

  await page.goto("http://localhost:5199/", { waitUntil: "networkidle2", timeout: 30000 });
  await new Promise((r) => setTimeout(r, 3500));
  await page.screenshot({ path: `${OUT}\\land-1-hero.png` });

  const stops = [0.14, 0.3, 0.46, 0.62, 0.8, 0.95];
  for (let i = 0; i < stops.length; i++) {
    await page.evaluate((f) => {
      const max = document.body.scrollHeight - window.innerHeight;
      window.scrollTo({ top: max * f, behavior: "instant" });
    }, stops[i]);
    await new Promise((r) => setTimeout(r, 1800));
    await page.screenshot({ path: `${OUT}\\land-${i + 2}.png` });
  }
  console.log("errors:", JSON.stringify([...new Set(errors)].slice(0, 5)));
  await browser.close();
})();
