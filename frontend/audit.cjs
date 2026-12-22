/* Round-2 verification: DESIGN.md L73/L74 lime audit + fixed-element
   assertions + 390 overflow + glow walk. Screenshots are on disk (proven
   by pixel sampling); this script is the "look at it" substitute. */
const { chromium } = require("playwright-core");
const fs = require("fs");

const LIME = "rgb(198, 244, 50)";
const INK = "rgb(16, 20, 18)";
const HAIRLINE_L = "rgb(221, 216, 203)";
const HAIRLINE_D = "rgb(38, 48, 44)";
const RAISED_D = "rgb(29, 37, 34)";

const results = [];
function check(name, ok, detail) {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  [" + detail + "]" : ""}`);
}

(async () => {
  const browser = await chromium.launch({
    executablePath: "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    headless: true,
  });

  async function open(path, theme, width = 1440, height = 900) {
    const ctx = await browser.newContext({ viewport: { width, height } });
    await ctx.addInitScript((t) => localStorage.setItem("theme", t), theme);
    const p = await ctx.newPage();
    const errors = [];
    p.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    p.on("pageerror", (e) => errors.push(e.message));
    await p.goto("http://localhost:3000/" + path, { waitUntil: "networkidle" });
    await p.waitForTimeout(1200);
    return { p, ctx, errors };
  }

  /* Walk: any element whose TEXT COLOR is lime inside a light scope
     (DESIGN.md L73: never body text on light), and any element with a
     lime glow shadow (L70: no glow). Runs in either theme. */
  const WALK = () => {
    const LIME = "rgb(198, 244, 50)";
    const scopeOf = (el) => {
      let n = el;
      while (n && n !== document.documentElement) {
        if (n.classList?.contains("light")) return "light";
        if (n.classList?.contains("dark")) return "dark";
        n = n.parentElement;
      }
      return document.documentElement.classList.contains("light") ? "light" : "dark";
    };
    const limeText = [];
    const glow = [];
    for (const el of document.querySelectorAll("*")) {
      const cs = getComputedStyle(el);
      if (cs.color === LIME && el.textContent?.trim() && el.children.length === 0) {
        const s = scopeOf(el);
        if (s === "light") limeText.push(el.tagName + "." + (el.className || "") + " :: " + el.textContent.trim().slice(0, 40));
      }
      if (cs.boxShadow && cs.boxShadow.includes("198, 244, 50")) {
        glow.push(el.tagName + "." + (el.className || "") + " :: " + cs.boxShadow.slice(0, 60));
      }
    }
    return { limeText, glow };
  };

  /* ── KIT · light theme ─────────────────────────────────── */
  {
    const { p, ctx, errors } = await open("__kit", "light");
    const out = await p.evaluate(() => {
      const light = document.querySelector("div.light");
      const q = (sel) => light.querySelector(sel);
      const byText = (sel, txt) => [...light.querySelectorAll(sel)].find((e) => e.textContent.includes(txt));
      const num = byText("span", "92%");
      const chip = byText("span", "[12]");
      const scan = q(".animate-scan");
      const skel = q(".animate-pulse");
      const arc = [...light.querySelectorAll("svg circle")].find((c) => getComputedStyle(c).stroke.includes("198"));
      const numArc = [...light.querySelectorAll("svg circle")].find((c) => getComputedStyle(c).stroke === "rgb(16, 20, 18)");
      const footer = [...light.querySelectorAll("*")].find(
        (e) => e.children.length === 0 && e.textContent.trim() === "Demo account"
      );
      const wrap = footer ? footer.closest("aside")?.parentElement : null;
      const fb = footer?.getBoundingClientRect();
      const wb = wrap?.getBoundingClientRect();
      return {
        numColor: num && getComputedStyle(num).color,
        numBg: num && getComputedStyle(num).backgroundColor,
        chipBg: chip && getComputedStyle(chip).backgroundColor,
        chipColor: chip && getComputedStyle(chip).color,
        scanBg: scan && getComputedStyle(scan).backgroundColor,
        skelBg: skel && getComputedStyle(skel).backgroundColor,
        limeArcCount: arc ? 1 : 0,
        inkArc: !!numArc,
        footerVisible: !!(fb && wb && fb.bottom <= wb.bottom + 1 && fb.top >= wb.top),
        footerBox: fb && { top: Math.round(fb.top), bottom: Math.round(fb.bottom) },
        wrapBox: wb && { top: Math.round(wb.top), bottom: Math.round(wb.bottom) },
        walk: null,
      };
    });
    const walk = await p.evaluate(WALK);
    check("kit/light: ScoreRing proof number is ink text on lime fill", out.numColor === INK && out.numBg === LIME, `${out.numColor} on ${out.numBg}`);
    check("kit/light: proof ring arc is ink (no invisible lime arc)", out.limeArcCount === 0 && out.inkArc, `limeArc=${out.limeArcCount} inkArc=${out.inkArc}`);
    check("kit/light: citation chip = lime fill + ink text (L74)", out.chipBg === LIME && out.chipColor === INK, `${out.chipColor} on ${out.chipBg}`);
    check("kit/light: scan line is ink on paper (visible, no glow)", out.scanBg === INK, out.scanBg);
    check("kit/light: loading skeletons visible (hairline on white)", out.skelBg === HAIRLINE_L, out.skelBg);
    check("kit/light: sidebar sample footer not clipped", out.footerVisible, JSON.stringify({ footer: out.footerBox, wrap: out.wrapBox }));
    check("kit/light: zero lime text in light scope (L73)", walk.limeText.length === 0, walk.limeText.slice(0, 3).join(" | ") || "none");
    check("kit/light: zero lime glow shadows (L70)", walk.glow.length === 0, walk.glow.slice(0, 3).join(" | ") || "none");
    check("kit/light: no console errors", errors.length === 0, errors.slice(0, 2).join(" | ") || "none");
    // boxes for PNG pixel sampling
    fs.writeFileSync("audit-boxes.json", JSON.stringify(await p.evaluate(() => {
      const light = document.querySelector("div.light");
      const byText = (sel, txt) => [...light.querySelectorAll(sel)].find((e) => e.textContent.includes(txt));
      const box = (el) => { const b = el.getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y + window.scrollY), w: Math.round(b.width), h: Math.round(b.height) }; };
      return {
        lightNum: box(byText("span", "92%")),
        lightChip: box(byText("span", "[12]")),
      };
    }), null, 2));
    await ctx.close();
  }

  /* ── KIT · dark theme ──────────────────────────────────── */
  {
    const { p, ctx, errors } = await open("__kit", "dark");
    const out = await p.evaluate(() => {
      const dark = document.querySelector("div.dark");
      const byText = (sel, txt) => [...dark.querySelectorAll(sel)].find((e) => e.textContent.includes(txt));
      const num = byText("span", "92%");
      const chip = byText("span", "[12]");
      const scan = dark.querySelector(".animate-scan");
      const skel = dark.querySelector(".animate-pulse");
      return {
        numColor: num && getComputedStyle(num).color,
        numBg: num && getComputedStyle(num).backgroundColor,
        chipBg: chip && getComputedStyle(chip).backgroundColor,
        chipColor: chip && getComputedStyle(chip).color,
        scanBg: scan && getComputedStyle(scan).backgroundColor,
        skelBg: skel && getComputedStyle(skel).backgroundColor,
      };
    });
    check("kit/dark: ScoreRing number is lime", out.numColor === LIME, out.numColor);
    check("kit/dark: citation chip = raised + lime text (L59)", out.chipBg === RAISED_D && out.chipColor === LIME, `${out.chipColor} on ${out.chipBg}`);
    check("kit/dark: scan line is lime", out.scanBg === LIME, out.scanBg);
    check("kit/dark: loading skeletons hairline on surface", out.skelBg === HAIRLINE_D, out.skelBg);
    check("kit/dark: no console errors", errors.length === 0, errors.slice(0, 2).join(" | ") || "none");
    await ctx.close();
  }

  /* ── LANDING · both themes ─────────────────────────────── */
  for (const theme of ["light", "dark"]) {
    const { p, ctx, errors } = await open("", theme);
    const out = await p.evaluate(() => {
      const w = [...document.querySelectorAll("h1 span")].find((s) => s.textContent === "Prove");
      const cs = w && getComputedStyle(w);
      return { color: cs?.color, bg: cs?.backgroundColor, font: getComputedStyle(document.querySelector("h1")).fontFamily };
    });
    if (theme === "light") {
      check("landing/light: 'Prove' = ink on lime highlighter (L74)", out.color === INK && out.bg === LIME, `${out.color} on ${out.bg}`);
    } else {
      check("landing/dark: 'Prove' = lime, no fill", out.color === LIME && (out.bg === "rgba(0, 0, 0, 0)" || out.bg === "transparent"), `${out.color} on ${out.bg}`);
    }
    check(`landing/${theme}: h1 uses Instrument Serif`, out.font.includes("Instrument Serif"), out.font.split(",")[0]);
    check(`landing/${theme}: no console errors`, errors.length === 0, errors.slice(0, 2).join(" | ") || "none");
    await ctx.close();
  }

  /* ── 390 px overflow (kit, landing, notfound) ──────────── */
  for (const [path, name] of [["__kit", "kit"], ["", "landing"], ["no-such-page", "notfound"]]) {
    const { p, ctx, errors } = await open(path, "light", 390, 844);
    const over = await p.evaluate(() => ({
      scrollW: document.documentElement.scrollWidth,
      clientW: document.documentElement.clientWidth,
    }));
    check(`${name}/390: no horizontal overflow`, over.scrollW <= over.clientW + 1, `scrollW=${over.scrollW} clientW=${over.clientW}`);
    check(`${name}/390: no console errors`, errors.length === 0, errors.slice(0, 2).join(" | ") || "none");
    await ctx.close();
  }

  await browser.close();
  const fails = results.filter((r) => !r.ok);
  console.log(`\nTOTAL: ${results.length - fails.length}/${results.length} passed`);
  process.exit(fails.length ? 1 : 0);
})();
