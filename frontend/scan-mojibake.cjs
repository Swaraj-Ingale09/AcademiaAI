/* Scan source files for double-encoded (mojibake) UTF-8 sequences.
   Markers are the CP1252-misdecoded forms of common typography:
     â€" / â€" etc <- em/en dash, quotes   Â· <- middle dot   Ã— <- times sign   â€™ <- right single quote */
const fs = require("fs");
const path = require("path");

const root = path.join(__dirname, "src");
const exts = new Set([".tsx", ".ts", ".css", ".html", ".js"]);
const MARKERS = ["â€", "Â·", "Â ", "Ã—", "â€™", "â€œ", "â€™", "Ã©", "Â§", "Â¶", "â€¦", "Ã¶", "Ã¤", "Ã©"];
const hits = [];

function walk(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (exts.has(path.extname(e.name))) check(p);
  }
}

function check(file) {
  const t = fs.readFileSync(file, "utf8");
  const found = [];
  for (const mk of MARKERS) {
    let i = t.indexOf(mk);
    while (i !== -1) {
      found.push({ i, mk });
      i = t.indexOf(mk, i + mk.length);
    }
  }
  if (found.length) {
    found.sort((a, b) => a.i - b.i);
    hits.push({
      file: path.relative(root, file),
      count: found.length,
      sample: found.slice(0, 3).map(({ i }) => JSON.stringify(t.slice(Math.max(0, i - 10), i + 16))).join("  "),
    });
  }
}

walk(root);
hits.sort((a, b) => b.count - a.count);
for (const h of hits) console.log(String(h.count).padStart(4), h.file, "\n      ", h.sample);
console.log("TOTAL_FILES=" + hits.length);
