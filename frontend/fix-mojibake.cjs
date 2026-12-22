/* Repair double-encoded UTF-8 (mojibake) in source files.
 *
 * These files were written through a CP1252 round-trip: correct UTF-8 bytes
 * were decoded as CP1252, producing chars like "Â·" or "â€"", then saved as
 * UTF-8 again. The repair reverses exactly that: cp1252-encode the suspect
 * run back to bytes, then decode those bytes as UTF-8.
 *
 * Safety:
 *  - only matches runs that START with Â/Ã/â (never present in correct text)
 *  - only replaces when the cp1252->utf8 decode is fully valid (no U+FFFD)
 *  - correct characters elsewhere in the file are untouched
 *
 * Usage: node fix-mojibake.cjs [--dry]
 */
const fs = require("fs");
const path = require("path");

const DRY = process.argv.includes("--dry");
const root = path.join(__dirname, "src");
const exts = new Set([".tsx", ".ts", ".css", ".html", ".js"]);

// CP1252 0x80-0x9F (the bytes latin1 leaves as C1 controls)
const CP1252_HIGH = {
  0x80: 0x20ac, 0x82: 0x201a, 0x83: 0x0192, 0x84: 0x201e, 0x85: 0x2026,
  0x86: 0x2020, 0x87: 0x2021, 0x88: 0x02c6, 0x89: 0x2030, 0x8a: 0x0160,
  0x8b: 0x2039, 0x8c: 0x0152, 0x8e: 0x017d, 0x91: 0x2018, 0x92: 0x2019,
  0x93: 0x201c, 0x94: 0x201d, 0x95: 0x2022, 0x96: 0x2013, 0x97: 0x2014,
  0x98: 0x02dc, 0x99: 0x2122, 0x9a: 0x0161, 0x9b: 0x203a, 0x9c: 0x0153,
  0x9e: 0x017e, 0x9f: 0x0178,
};
const REVERSE_HIGH = Object.fromEntries(Object.entries(CP1252_HIGH).map(([k, v]) => [v, Number(k)]));

function cp1252Encode(str) {
  const bytes = [];
  for (const ch of str) {
    const c = ch.codePointAt(0);
    if (c <= 0x7f) bytes.push(c);
    else if (c >= 0xa0 && c <= 0xff) bytes.push(c);
    else if (REVERSE_HIGH[c] !== undefined) bytes.push(REVERSE_HIGH[c]);
    // C1 controls: the mangler used a non-standard table that decoded the
    // undefined CP1252 bytes (0x8D/0x8F/0x90/0x9D) as raw C1 chars.
    else if (c >= 0x80 && c <= 0x9f) bytes.push(c);
    else return null; // not representable -> this run is not our mojibake
  }
  return Buffer.from(bytes);
}

function isValidUtf8(buf) {
  const s = buf.toString("utf8");
  return !s.includes("\ufffd") && Buffer.from(s, "utf8").equals(buf);
}

// Suspect run: Â/Ã/â followed by chars that CP1252 can represent.
const SUSPECT = /[\u00c2\u00c3\u00e2][\u0080-\u009f\u00a0-\u00ff\u2010-\u2015\u2018-\u201f\u2020-\u2022\u2026\u2030-\u203a\u20ac\u2122\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc]*/g;

function repair(text) {
  let fixed = 0;
  const out = text.replace(SUSPECT, (run) => {
    if (run.length === 1) return run; // lone Â/Ã/â: leave it alone
    const bytes = cp1252Encode(run);
    if (!bytes || !isValidUtf8(bytes)) return run;
    const decoded = bytes.toString("utf8");
    // require the decode to actually be printable text, not binary noise
    if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(decoded)) return run;
    fixed++;
    return decoded;
  });
  return { out, fixed };
}

function walk(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (exts.has(path.extname(e.name))) check(p);
  }
}

let totalFiles = 0, totalFixed = 0;
function check(file) {
  const text = fs.readFileSync(file, "utf8");
  const { out, fixed } = repair(text);
  if (!fixed) return;
  totalFiles++;
  totalFixed += fixed;
  const rel = path.relative(root, file);
  console.log(`${String(fixed).padStart(3)}  ${rel}`);
  if (!DRY) fs.writeFileSync(file, out, "utf8");
}

walk(root);
console.log(`\n${DRY ? "[DRY] " : ""}FILES=${totalFiles} REPLACEMENTS=${totalFixed}`);
