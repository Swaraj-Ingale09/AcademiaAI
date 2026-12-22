/* Check the rendered text for mojibake sequences. */
const puppeteer = require("puppeteer-core");
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";

(async () => {
  const browser = await puppeteer.launch({ executablePath: EDGE, headless: "new", args: ["--no-sandbox", "--disable-gpu"] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  await page.goto("http://localhost:5199/", { waitUntil: "networkidle2", timeout: 30000 });
  await new Promise((r) => setTimeout(r, 2500));
  const res = await page.evaluate(() => {
    const t = document.body.innerText;
    const bad = ["Â", "Ã", "â€", "Ã—"];
    const found = bad.filter((b) => t.includes(b));
    const i = t.indexOf("41 claims");
    return { found, sample: i >= 0 ? t.slice(i - 20, i + 30) : "(no '41 claims' yet)", len: t.length };
  });
  console.log(JSON.stringify(res, null, 2));
  await browser.close();
})();
