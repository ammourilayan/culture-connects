// Copies the whole site into app/www, then checks that every local file the pages ask for is there.
// The check stops the build, so the app can't ship without its map, fonts or country notes.
const fs = require("fs"), path = require("path");
const root = path.join(__dirname, "..", ".."), www = path.join(__dirname, "..", "www");
fs.rmSync(www, { recursive: true, force: true });
fs.mkdirSync(www, { recursive: true });
const pages = ["index.html", "privacy.html", "terms.html", "facts.html"];
for (const f of [...pages, "manifest.webmanifest", "icons", "vendor", "data"])
  fs.cpSync(path.join(root, f), path.join(www, f), { recursive: true });

const missing = [];
for (const p of pages) {
  const html = fs.readFileSync(path.join(www, p), "utf8");
  for (const m of html.matchAll(/["'](\/(?:vendor|data|icons)\/[\w./-]+|\/[\w-]+\.(?:html|webmanifest))["']/g))
    if (!fs.existsSync(path.join(www, m[1]))) missing.push(p + " needs " + m[1]);
}
const css = fs.readFileSync(path.join(www, "vendor/fonts/fonts.css"), "utf8");
for (const m of css.matchAll(/url\(["']?([^"')]+)["']?\)/g)) {
  const f = m[1].startsWith("/") ? path.join(www, m[1]) : path.join(www, "vendor/fonts", m[1]);
  if (!/^(data|https?):/.test(m[1]) && !fs.existsSync(f)) missing.push("fonts.css needs " + m[1]);
}
if (missing.length) { console.error("Missing files:\n" + missing.join("\n")); process.exit(1); }
console.log("Site copied into the app. All local files found.");
